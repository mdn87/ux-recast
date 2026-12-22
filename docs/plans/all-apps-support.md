# 9. Universal App Support (`all-apps`): Extending `ux-recast` Beyond Web Apps

**Proposal for next improvement round · revised 2026-12-22 after 3-family Autowork debate panel** (Claude Opus, Codex, Gemini Neon; Chair synthesis; see [all-apps-roundtable-2026-12-22.md](../evidence/all-apps-roundtable-2026-12-22.md)). Extend `ux-recast` so its redesign method, fresh-context walkthroughs, evidence capture, comparison viewer, documentation specifications, and behavioral checks work cleanly across **all interactive application surfaces**—not only browser-rendered web apps—while preserving the stdlib-only core ([D-02](../decisions/0002-python-3-11-standard-library-core-optional-extra.md)), cross-OS determinism ([D-10](../decisions/0010-ux-recast-ci-on-github-hosted-linux-windows-manu.md), [D-23](../decisions/0023-macos-covered-in-phase-3.md)), rubric stability ([D-15](../decisions/0015-rubric-and-reviewer-prompt-bytes-are-frozen-thro.md)), and existing Lugos parity.

No implementation code starts before operator sign-off on the two remaining human tradeoffs (Section 7) and completion of the Phase 0 compatibility gate.

---

## 0. What changed from the initial draft, and why

| # | Initial draft | Roundtable-settled specification | Why |
| --- | --- | --- | --- |
| 1 | `custom` surface free-form | `custom` kept, requiring a non-blank `note` plus declared distinct `target` and `stress` conditions | Prevents `custom` from becoming a loophole to skip stress testing |
| 2 | Optional top-level `surface` and `conditions` on `task.json` | Single closed optional namespaced key `ux_context` | `task.schema.json` sets `additionalProperties: true`, so archived tasks may already use top-level `surface` or `conditions` with different shapes |
| 3 | Add `surfaces` alternative inside `comparison@1`/`@2` | `@1` and `@2` frozen; introduce **`comparison@3`** replacing `conditions.viewports` with `conditions.surface` and `conditions.environments` | `@2` already carries Improvement Loop rules and `records/comparisons.append` accepts only `@2`; redefining `@2` silently loosens archived records |
| 4 | `transcripts` as files or inside `observations` | Up to 5 workspace-local UTF-8 file references under `evidence.json["transcripts"]`, hashed into `packet["sources"]` and inlined into the prompt under one `65,536`-byte cap on both raw and expanded evidence | Preserves staleness detection on edited files without changing the `schema_version: 1` envelope, adding a second budget, or silently clipping stderr tails |
| 5 | CLI condition pair: interactive TTY + piped | Required pair: piped happy path (`COLUMNS=80`, `NO_COLOR=1`, actual `isatty` recorded) + invalid-input/recovery; `tty` is a required conditional `extra` via external adapter when the tool has TTY behavior | Python stdlib has no PTY on Windows (D-10); piped capture cannot honestly claim TTY coverage |
| 6 | Optional built-in desktop/mobile/TUI capture helpers | Only built-in new capture is stdlib `ux-recast capture cli` (pipe runner); PTY, TUI, desktop, and mobile are contracts + recipes only | Preserves D-02 stdlib core and avoids fragile OS-specific automation drivers |
| 7 | `document trace` accepts any measurer (potentially re-running a recorded command) | Explicit `--driver command --adapter-argv FILE` on every invocation; `adapter_argv_sha256` pinned in sheet (`stale_adapter` on mismatch); expected values and tolerances withheld from adapter | Prevents an arbitrary-code-execution sink from untrusted sheets/packets and stops buggy adapters from echoing passing values |
| 8 | Generalize `locator_kind` in `tap_to_target` | Deferred; `tap_to_target.py` stays web-only | No Phase 1–4 acceptance gate consumes non-web point-to-locator targeting |
| 9 | Viewer gains `text`, `meta`, `scroll_unit` | Same, plus visible control escapes (`\x1b`, `\r`, `\x07`), empty string shown as `(empty output)` distinct from missing evidence, and structured TUI `cursor`/`marks` rendered as `<mark>`—zero ANSI parser/regex | Preserves TUI reverse-video focus signal without embedding a terminal emulator inside a CSP-locked HTML artifact |
| 10 | `UNITS` adds `pt`, `dp`, `dip`, `sp`, `cells`, `cols`, `rows`, `ch`, `mm`, `in` | `UNITS` adds `pt`, `dp`, `dip`, `sp`, `cells`, `cols`, `rows` (`cells`, `cols`, `rows` integer-only); `ch`, `mm`, `in` dropped | No fixture or pilot needs `ch`, `mm`, or `in` |
| 11 | `literal_holds` extended with native token spelling table | `source-literal` matches the stripped full pinned line against a template with one anchored `{}` numeric slot; unit written in template or given by explicit `unit_basis`; zero language/spelling tables | Substring matching lets `16` match `160`, and spelling tables weaken mutation detection |
| 12 | Require 100% `trace.sensitivity` on native literals | Fix `trace.sensitivity` scoring itself (for both CSS and native): clean fully measured baseline, unchanged control pass, attributed catch (`code` + delta kind or field-specific refusal), `caught == seeded > 0`, plus `neighbor-numeric`, unit-swap, and geometry classes | Current `trace.sensitivity` counts any `ContractError` or same-code delta as a catch and allows zero seeds to pass |
| 13 | Generic focus-observer interface + optional `tkinter` CI fixture | `check@1` stays closed; non-web results capped at `advisory` unless archived raw trials from the same observer build replay against harness-owned truth across 3 trials; `tkinter` rejected as a CI gate | Prevents self-certifying broken observers and keeps CI deterministic and headless across Windows/Linux/macOS |
| 14 | Fresh walkthrough isolation enforced by prompt text | New walkthrough packets (`ux_context` tasks) serialize a user-visible task projection only, omit `repository_read` (see H1), and pass CI sentinel-leak tests | Current `build_packet` serializes the full task and requests `repository_read` |
| 15 | 4 phases | Add **Phase 0 compatibility gate** before Phases 1–4, publish a `surface × capability` matrix in `README.md`, and keep `mobile` `contract-only` until a real pilot runs | Makes the "works on all apps" claim empirically honest |
| 16 | Possibly bump rubric to v3 | Keep `rubric.md` and `autowork-reviewer.md` byte-frozen at `VERSION=2`, with a cited-evidence v3 trigger | Preserves D-15 parity unless a real non-web review demonstrates misapplication |

---

## 1. Motivation and Current-State Audit

`ux-recast` was originally built around web interfaces (Dias mobile web, `fixtures/contact-request`, `email-automation`, Renewed Works). A codebase audit on 2026-12-22 confirmed that **the core workflow engine is already surface-agnostic, while the skills, evidence probes, comparison viewer, and documentation validators are hardwired to web browsers, CSS, and the DOM.**

### What already works across surfaces

| Component | Current location | Status |
| --- | --- | --- |
| Bounded cycle gate, session modes, input hashing, phase budgets | `src/ux_recast/cycle/control.py`, `budget.py` | Surface-agnostic |
| Packet lifecycle, dispatch locking, staleness detection | `src/ux_recast/providers/lugos_autowork.py`, `local_agent.py` | Mostly agnostic (`findings.template.json` hints at CSS selectors; `evidence.json` only knows `observations`/`screenshots`/`coverage`/`plan`) |
| Task contract (`task.schema.json`) | `src/ux_recast/schemas/task.schema.json` | Surface-agnostic (`device_input` is free-form text) |
| Fresh-evaluator walkthrough assignment | `src/ux_recast/rubric/walkthrough.md` | Surface-agnostic (zero browser/HTML/CSS mentions) |
| Core rubric (`rubric.md`) & reviewer prompt (`autowork-reviewer.md`) | `src/ux_recast/rubric/` | ~95% agnostic (`rubric.md` says "browser/app behavior", cites `web-form-design.md` once; `autowork-reviewer.md` says "supplied widths"; both byte-pinned at `VERSION=2` in `tests/test_rubric_bytes.py`) |
| Decisions, lessons, evidence archive, portable skill sync | `src/ux_recast/records/{decisions,lessons,evidence_archive}.py`, `skills.py` | Surface-agnostic |

### Observed web-only lock-ins

| # | Area | Exact file(s) | Web-only assumption |
| --- | --- | --- | --- |
| 1 | Redesign skill & playbook | `skills/improve-ux/SKILL.md:33`, `docs/playbook-improve-ux.md:45-50,98-107`, synced copies in `src/ux_recast/skill_data/` | Hardcodes "Capture the real task at `375 px` and the target width", "`fixtures/contact-request/test_flow.py` is the Playwright pattern", "walk the repaired page", and web-only `impeccable detect --detect-target` (file or HTTP URL). |
| 2 | Interaction & visual exploration | `skills/explore-interactions/SKILL.md:38`, `references/tools.md`, `docs/plans/explore-visuals.md` | Assumes narrow viewport + desktop web; `design_reference.py` registries (`magicui`, `21st`, `tweakcn`) are React/Tailwind/CSS-only; `#8` assumes `375 px` + desktop web, `css-native` realization, and DOM-checkable failure conditions. |
| 3 | Rendered measurement | `src/ux_recast/evidence/measure.py`, `cli.py:198-207`, `docs/trace.py:166-187` | 100% Playwright (`--url`, CSS selectors, `getBoundingClientRect`, `getComputedStyle`, `document.fonts`, `engine` restricted to `chromium|webkit|firefox`, CSS pixels). |
| 4 | Point-to-element targeting | `src/ux_recast/evidence/tap_to_target.py` | 100% Playwright (`document.elementFromPoint`, `ShadowRoot`, CSS selector + `data-*`). |
| 5 | Behavioral focus probe (`#6`) | `src/ux_recast/evidence/focus_probe.py`, `docs/plans/cross-project-checks.md` | Pure-Python evaluator uses `on_body`; live probe (`probe_page`) and decoy challenge (`run_dom_observer_challenge`) are Playwright/DOM/ARIA-only. |
| 6 | Antipattern pre-pass | `src/ux_recast/evidence/impeccable_detect.py` | Web CSS/HTML/URL scanner (`impeccable detect`) without explicit surface scoping. |
| 7 | Comparison contract & viewer | `src/ux_recast/schemas/comparison.schema.json:32-62`, `contracts/__init__.py:259-263`, `records/viewer.py:39-53` | Schema requires non-empty `conditions.viewports`; `viewer.py` rejects moment keys outside `{"absent", "image", "note", "focus", "scroll"}` and unconditionally renders `Scroll · <n> px`. |
| 8 | Documentation variables & sheets | `src/ux_recast/docs/variables.py:28-40,89-90,178-200`, `docs/packet.py:108-123`, `docs/sheet.py` | `SOURCES` hardcodes `"css-literal"`; `UNITS` lacks native units; `viewport` demands `WIDTHxHEIGHT in CSS px, or 'any'`; `css_tokens()` matches only CSS spellings. |
| 9 | Templates & fixtures | `src/ux_recast/providers/local_agent.py:56`, `records/templates/DESIGN.md`, `templates/comparison.example.json`, `fixtures/contact-request/` | CSS selector hint in findings template; web viewport example; only an HTML/Playwright fixture exists. |

---

## 2. Settled Architectural Decisions (Q1–Q6)

### Q1. Surface taxonomy and method adaptation

- **Surface value:** `surface` is one of `{"web", "desktop", "mobile", "tui", "cli", "custom"}`.
- **Ergonomics, not driver:** `surface` classifies the interaction the person experiences, never the capture driver. Electron, Tauri, and IDE-webview shells are `desktop` (even when a web driver inspects their inner webview). An IDE extension panel is `desktop` with a host note, or `custom`. There is no hybrid enum value and no separate `modality` enum; modality guidance lives in each row of `references/surfaces.md`.
- **Multi-surface journeys:** A flow that materially changes interaction class partway through (for example, a CLI that opens a browser for auth) is split into two flows with the handoff state carried explicitly across them.
- **Paired operating conditions (`target` + `stress`):** Stage 1 freezes `target` and `stress` (plus conditional `extra` when applicable). Stages 2 through 5 carry both conditions, including the Stage 4 repair/recheck gate:

| `surface` | `target` | `stress` | Conditional `extra` |
| --- | --- | --- | --- |
| `web` | Target desktop width | `375 px` narrow mobile | — |
| `desktop` | Default target window | Minimum/compact window at `150%` (or `200%`) DPI scale | High-contrast / dark theme |
| `mobile` | Target device default | Compact phone, largest Dynamic Type or font scale, soft keyboard open | Screen reader; external keyboard |
| `tui` | `120x36`, color | `80x24` with `NO_COLOR=1`, including an explicit **resize step** between the two sizes | — |
| `cli` | Piped happy path (`COLUMNS=80`, `NO_COLOR=1`, observed `isatty` recorded) | Invalid input and recovery (malformed mid-stream input for pipe-only tools; cancel/retry for prompt-only tools) | `tty`: **required** when the tool has interactive prompts, color, spinners, or `isatty` branches; captured by an external adapter (recorded in `limitations` if absent) |
| `custom` | Declared non-blank string | Declared non-blank string, distinct from `target` | Declared; non-blank `note` required |

- **Skill updates:**
  - Rename Stage 3 to **Interface design** in the skill text.
  - Grow `skills/improve-ux/SKILL.md` by at most ~12 lines: declare `ux_context` in Stage 1, then open the matching row in `references/surfaces.md`.
  - Each row in `references/surfaces.md` states: (1) the condition pair, (2) capture recipe(s), (3) 3–6 sharp surface checks (for example: `44 px` / `44 pt` / `48 dp` touch targets; TUI key hints visible at `80` cols and non-color focus indicator; CLI non-zero exit on failure, errors on `stderr`, clean `stdout` when piped, actionable recovery hint), (4) `#8 explore-visuals` disposition, and (5) whether Impeccable / design-reference registries apply.
  - Make `references/surfaces.md` reachable from both `improve-ux` and `explore-interactions`, package it into `src/ux_recast/skill_data/` with a regenerated `tool_format = 1` SHA-256 manifest, and verify it through `ux-recast skills sync` and `ux-recast doctor`.
- **Web-only tools and `#8 explore-visuals`:**
  - `#8` remains paused on UTP visual-comparison work. When it resumes: `web`, `desktop`, and `mobile` are eligible; `tui` gets optional grid-layout exploration only; `cli` is skipped.
  - `impeccable_detect.py` and the `design_reference.py` registries (`magicui`, `21st`, `tweakcn`) are explicitly scoped to `web`; non-web tasks record `skipped: surface`.

### Q2. Built-in vs adapter boundary

**Rule:** A capability ships built into `ux-recast` only if it is **Python 3.11+ stdlib, deterministic, and identical across Windows, Linux, and macOS** (D-02, D-10, D-23). Everything else is a versioned JSON contract plus a recipe in `references/surfaces.md`.

- **Stage 4 capture:**
  - Built in: `ux-recast capture cli`, a stdlib pipe runner (Section 3.4).
  - Recipes only (no core code or required extras): PTY/TUI capture (Textual `Pilot` snapshots, `tmux capture-pane`, `script`), desktop capture (UIA/AX inspectors, native screenshots, `remotedesk` / `lugos.vision`), and mobile capture (`simctl`, `adb`, Maestro, XCUITest/Espresso). `remotedesk` is never a Python code path in `ux-recast`, so standalone `ux-recast` never depends on Lugos.
- **`document measure` and `document trace`:**
  - Existing `--url` Playwright driver is unchanged.
  - New `--driver command --adapter-argv FILE`, mutually exclusive with `--url` (Section 3.7).
  - `--from-file` static measurement import is permitted for `document prepare` only; `document trace` always requires a live executable measurer for rendered entries.
- **`tap_to_target`:** Stays web-only and unchanged in this proposal. Non-web point-to-locator targeting may be piloted as ad-hoc data in observations; defer any public `tap-target@2` schema until a real pilot requires it.
- **No OS automation in core or extras:** No UIA, AX, AT-SPI, `simctl`, `adb`, `pyte`, `winpty`, or ConPTY dependencies under this proposal.

### Q3. Contracts, evidence packets, viewer, and rubric

- Exact contract, packet, and viewer boundaries are specified in Sections 3.1–3.6.
- **Rubric (`D-15`):** Keep `rubric.md`, `autowork-reviewer.md`, and `walkthrough.md` byte-frozen at `VERSION=2` through all phases (`tests/test_rubric_bytes.py` unchanged).
- **Falsifiable trigger for a future `VERSION=3`:** Bump only if a cited fixture or Phase 4 pilot run shows a fresh reviewer ignoring or misapplying a supplied environment despite `ux_context` being present (for example, applying "supplied widths" to a CLI or citing `web-form-design.md` for a non-form native UI).

### Q4. CLI and TUI as first-class UX subjects

- Walkthrough evidence contains only what a person actually sees: runner transcripts, `--help` output, screen frames, screenshots, and observations.
- Every step records the triggering action (`argv`, keys, or resize), the resulting output, and the visible next options so the evaluator walks an ordered sequence rather than isolated snapshots.
- Because two static screen sizes cannot prove that resizing preserves selection/focus, the TUI stress condition includes an explicit resize step.
- Walkthrough isolation is structural (Section 3.6) and verified with CI sentinel tests.
- `compare --moments` pairs panels by step and condition and renders text/TUI panels alongside image panels in the same grid.

### Q5. Documentation specifications and `#6` behavioral checks

Exact rules are specified in Sections 3.7 and 3.8.

### Q6. Phased rollout and honest coverage claims

Exact phases, offline CI fixtures, acceptance gates, and the `README.md` `surface × capability` matrix are specified in Section 4.

---

## 3. Exact Contracts, Schemas, and Boundaries

### 3.1 `task.json` (`ux_context`)

Add one optional closed object `ux_context` (`additionalProperties: false` inside `ux_context`):

```json
{
  "ux_context": {
    "surface": "web | desktop | mobile | tui | cli | custom",
    "target": "<non-blank string>",
    "stress": "<non-blank string, distinct from target>",
    "extra": ["<optional list of distinct non-blank strings>"],
    "note": "<non-blank string; required iff surface == 'custom'>"
  }
}
```

- Validated when present in `schemas/task.schema.json`, `contracts.validate_task`, and `cycle/control.check_task`.
- When absent, the task is legacy; validators do not infer `web` and never mutate the file.
- New tasks authored via `improve-ux` require `ux_context`. All existing required `task.json` fields remain unchanged.

### 3.2 `comparison@3`

- Readers and writers for `ux-recast/comparison@1` and `ux-recast/comparison@2` are **frozen**.
- **`ux-recast/comparison@3`** inherits every `@2` Improvement Loop rule (`kind`, `baseline`, `candidate`, frozen `criteria`, cited `evidence`, `limitations`, `effort`, 6-value `decision`) with one change: `conditions.viewports` is replaced by:
  - `conditions.surface`: same enum as `ux_context.surface`.
  - `conditions.environments`: `{ "target": str, "stress": str, "extra"?: list[str] }` under the same non-blank, distinctness rules as `ux_context`.
- `conditions.content`, `revision_before`, and `revision_after` are unchanged.
- Writers emit `@2` whenever `viewports` are used and `@3` otherwise.
- An older `@2`-only reader given a `@3` record fails with an unsupported-version error, never a misleading missing-`viewports` error.
- `records/comparisons.append` accepts `@2` and `@3`. `records/viewer.render` branches on schema version rather than indexing `conditions["viewports"]` directly.
- Any applicable condition not exercised (for example, the `cli` `tty` conditional extra) must be recorded in `limitations`.
- Schema, validator, `append`, templates (adding a `@3` CLI example), and `viewer.render` land together in one coherent batch.

### 3.3 `evidence.json` and packet assembly (`providers/lugos_autowork.py`)

- Allowed top-level keys in `evidence.json`: `{"observations", "screenshots", "transcripts", "coverage", "plan"}`.
- `transcripts` is an optional list of **at most 5** entries of `{"label": str, "path": str}`:
  - Each `path` must resolve strictly inside the workspace to a regular file (reject `..` traversal and symlinks escaping the workspace).
  - Allowed extensions: `.txt`, `.log`, `.json`, `.jsonl` (source-code extensions such as `.py`, `.ts`, `.rs`, `.swift`, `.kt`, `.diff` are rejected).
  - File bytes must decode strictly as UTF-8; invalid UTF-8 rejects the file.
  - Exact raw bytes are SHA-256 hashed into `packet["sources"]`, archived by `evidence_archive`, and rechecked on `packet consume` so editing a transcript invalidates findings as `stale`.
- Transcripts alone satisfy `build_packet`'s observations-or-plan gate.
- `build_packet` inlines transcript contents into the existing prompt string as labeled, untrusted evidence blocks; workspace file paths never appear in the prompt.
- **Single `65,536`-byte cap:** Enforced on raw `evidence.json` **and** again on the serialized, expanded UTF-8 evidence payload (including JSON escaping and any detector output). Overflow fails closed with `"supply a smaller explicit excerpt"`—no second budget, no silent clipping, no rasterization.
- **Delegate envelope compatibility:** `schema_version: 1` and `role: "explorer"` remain unchanged. When `screenshots` is empty, omit `visual_inputs` and set `input_modalities: ["text"]`. Legacy evidence produces a byte-identical `packet.json`.
- Update `local_agent.py`'s `findings.template.json` `element` hint to: `"<element reference: selector, accessibility/automation id, widget path, step id, stream, or command/flag; optional>"`.

### 3.4 Built-in CLI pipe capture (`ux-recast capture cli`)

The only new built-in capture driver in `ux-recast` core (100% Python stdlib, cross-OS):

- **CLI:** `ux-recast capture cli --steps steps.json --out DIR`.
- **Input (`ux-recast/cli-steps@1`):** `steps[]`, each with `id`, `argv` (list of strings; never a shell string), optional `stdin`, optional `env` (`dict[str, str]`), optional `cwd` (workspace-contained, defaulting to a fresh isolated temp directory), and optional `timeout_s` (max `120`).
- **Output:** `DIR/transcript.json` (`ux-recast/transcript@1`, `kind: "cli"`) plus one human-readable `DIR/<id>.txt` per step. Each step records `argv`, `env` overrides, `stdin`, separate lossless `stdout` and `stderr` (UTF-8 with replacement), per-stream `has_control_bytes` flag, `exit_code`, `duration_ms`, `timed_out`, and observed `isatty` flags for `stdin`/`stdout`/`stderr` (always `false`).
- **Safety and fidelity rules:**
  - `1 MiB` hard cap per stream; overflow fails the step explicitly (no silent truncation).
  - Workspace-root prefixes in captured output are normalized to `<WORKSPACE>`.
  - Raw tracebacks and leaked control bytes (`\r` spinners, `\x1b` escapes) are **preserved**, never dropped or rejected, because a traceback or leaked terminal sequence in piped output is a real UX defect.
  - The runner never claims `COLUMNS` creates an interactive TTY.
- **External `transcript@1` kinds (emitted by recipes/fixtures):**
  - `kind: "tui-screen"`: `{step, action, cols, rows, color: "none"|"16"|"256"|"truecolor", lines: list[str], cursor?: [row, col], marks?: [{row, col_start, col_end, kind: "focus"|"selection"}]}`.
  - `kind: "a11y-tree"`: `{step?, text: str}`.

### 3.5 Comparison viewer (`records/viewer.py`, `compare --moments`)

- Allowed panel keys: legacy `{"absent", "image", "note", "focus", "scroll"}` plus additive `{"text", "meta", "scroll_unit", "cursor", "marks"}`.
- **`text`:** Up to `16 KiB`, HTML-escaped inside `<pre>`. Control characters render as visible escapes (`\x1b`, `\r`, `\x07`). An empty string `""` renders as `(empty output)`, explicitly distinct from `Not measured` (missing evidence).
- **`meta`:** Flat `dict[str, str | int | bool]` of at most 12 keys (for example `exit_code`, `isatty`, `terminal`, `window`, `scale`).
- **`scroll_unit`:** Defaults to `"px"`; allows `"lines"` or `"rows"`.
- **`cursor` and `marks`:** Rendered as `<mark data-kind="...">` spans inside the escaped `<pre>`. Zero ANSI SGR parsing and zero ANSI regexes in `viewer.py`.
- **Backward compatibility & security:**
  - Panels using only legacy keys render **byte-identical HTML**, including the `Focus · ... / Scroll · ... px` footer.
  - Panels using any new key omit absent footer fields instead of printing `Not measured`.
  - When both `image` and `text` are present, render the image followed by the `<pre>` block.
  - Strict CSP (`default-src 'none'; img-src data:; style-src 'unsafe-inline'`) and zero JavaScript remain unchanged.

### 3.6 Structural walkthrough isolation

- For new walkthrough packets (`mode == "walkthrough"` on tasks carrying `ux_context`), `build_packet` serializes only a **user-visible task projection**: `flow`, `goal`, `starting_conditions`, `expected_outcome`, `device_input`, `ux_context`, and `acceptance`—excluding `source`, `assumptions`, rationale, and any extra task keys.
- New walkthrough packets omit `repository_read` from `required_capabilities` (subject to **H1** in Section 7). If a host runtime forces repository tools anyway, the packet records `isolation: "degraded"` and `comparison.limitations` must state it.
- Legacy review packets remain byte-identical.
- **Sentinel CI test:** Plant unique sentinel strings in fixture source code, task `source`/rationale, extra task keys, and uncurated logs; assert none appear in `packet.json`, `packet prompt`, or `comparison.html`.

### 3.7 Documentation specs (`docs/variables.py`, `trace.py`, `sheet.py`, `packet.py`)

- **Vocabulary (`variables.py`):**
  - Add `"source-literal"` to `SOURCES`, `READ_SOURCES`, `TRACE_FIELDS`, validation, and `sheet.py` source rendering. Keep `"css-literal"` and `css_tokens()` unchanged forever.
  - Add `pt`, `dp`, `dip`, `sp`, `cells`, `cols`, `rows` to `UNITS`. Values with unit `cells`, `cols`, or `rows` must be integers.
- **Viewport grammar:**
  - `VIEWPORT` becomes `^(?:any|\d{2,5}x\d{2,5}(?:px|pt|dp|dip|cells)?|\d{2,4}cols)$`.
  - Bare `WxH` retains its CSS-px meaning so legacy sheets stay byte-stable. Scale never appears inside viewport strings (it lives on `measurement@2` and rendered entries).
  - Updated error message: `any, WIDTHxHEIGHT[px|pt|dp|dip|cells] (bare = CSS px), or Ncols`.
- **Rendered entries:**
  - Web entries remain unchanged (`engine` and `device_pixel_ratio` mandatory).
  - Non-web entries carry `driver: "command"` and optional positive `scale`, without requiring `engine` or `device_pixel_ratio`.
- **`source-literal` matching (zero language/spelling tables):**
  - Fields: `file`, `revision`, `line`, `template` (plus optional `unit_basis`).
  - `template` must contain exactly one `{}` slot with non-empty, non-whitespace context on both sides, and characters immediately adjacent to `{}` must not be a digit, `.`, or `-`.
  - **Full-line match:** The stripped pinned line (`git show <revision>:<file>` line `<line>`) must equal the stripped filled template, with the slot parsed as a single numeric token `-?\d+(?:\.\d+)?` compared to the recorded value as an exact decimal.
  - **Unit check:** The text immediately after `{}` (optionally after `.`) must begin with the entry's unit name; otherwise the entry must declare a non-blank `unit_basis` (for example, `"SwiftUI .padding() argument is in pt"`).
  - **Duplicate-anchor drift:** If the pinned line drifts and the template matches more than one line, report `unresolved`, never a pass.
- **Pluggable command measurer (`trace.py` & `cli.py`):**
  - `document measure` and `document trace` accept `--driver command --adapter-argv FILE` (JSON list of argv strings, mutually exclusive with `--url`, no shell, `60 s` default timeout, `1 MiB` stdout cap, fail closed on nonzero exit or malformed JSON).
  - The request payload sent to the adapter carries part/property IDs, `state`, and `conditions` only—**expected values and tolerances are never sent**.
  - Sheets record `adapter_argv_sha256` (never the executable command itself). `document trace` refuses with `stale_adapter` if the supplied argv file hashes differently. Commands are never read from sheets, evidence, or packets.
- **`ux-recast/measurement@2`:**
  - Extends `measurement@1` with required `surface`, `driver: {name, version}`, actual `revision`, `state`, `geometry`, `measured_at`, and optional positive `scale`.
  - Values are uniquely keyed by `part.property` with finite numbers and explicit units. Identity and conditions must match before tolerances are evaluated. `measurement@1` remains readable forever as implicit-px Playwright output.
- **`trace.sensitivity` hardening (applies to both CSS and native paths, including `cli.py:264`):**
  - Require a clean, fully measured baseline and a clean unmutated control run.
  - Keep original conditions fixed during mutation comparisons (mutating recorded geometry must not retarget the observer).
  - Exercise all applicable mutation classes: existing `value`, `line`, `literal`, `formula` plus new **`neighbor-numeric`** (`±1`, `×10`, prepended digit, appended digit), **unit swap**, and **geometry**.
  - Count a catch **only** on the seed's expected `code` and delta `kind`, or a field-specific validation refusal caused by that mutation. Adapter crash, `NaN`, missing readings, stale conditions, and unrelated `ContractError`s invalidate the run instead of counting as catches.
  - Pass requires `caught == seeded > 0`, with per-class counts reported.

### 3.8 Cross-project behavioral checks (`#6`: `check@1`, `focus_probe.py`, `records/checks.py`)

- `schemas/check.schema.json` (`check@1`) stays strictly closed and unchanged. Existing web Playwright decoy challenges stay unchanged.
- `evaluate_focus_return` accepts `on_body` or `focus_lost` (boolean); disagreement between the two, or unknown focus, yields `inconclusive`. `cli` is `not_applicable`.
- **Non-web observer qualification rule:** Non-web check results are capped at `advisory` and excluded from cross-project qualification unless the archived evidence includes raw trials from the **same observer build** (identified by digest), executed under a trusted harness independently driving three trials:
  1. Visual selection and real keyboard focus swapped onto opposite items;
  2. Focus lost (neither item holds keyboard focus);
  3. Identity vs old index after inserting a matching item above the opened item.
- `records/checks.py` replays archived raw trials against harness-owned truth in **both** branches of `_validate_support_outcome` (supporting pass and prior-failure outcome). Adapter-reported `qualified` or `verified` flags are ignored.
- Qualification is per toolkit and observer build (a TUI or Tk decoy never qualifies a Windows UIA or mobile observer).
- `fixtures/tui-queue/` provides the deterministic headless CI reference harness (1 honest observer + 3 broken observers). A `tkinter` decoy may be documented as an optional recipe/extra, never a CI gate.

---

## 4. Phased Rollout and Falsifiable Acceptance Gates

All CI jobs run on **Windows, Linux, and macOS** (D-10, D-23).

### Phase 0 — Compatibility gate (before any feature code)

- **G1:** Fixed legacy evidence corpus (including `fixtures/contact-request`) produces byte-identical `packet.json`.
- **G2:** Legacy `--moments` HTML output is byte-identical.
- **G3:** Every archived task, `comparison@1`/`@2`, `measurement@1`, and component sheet validates unchanged.
- **G4:** `tests/test_rubric_bytes.py` (`VERSION=2`) SHA-256 pins remain unchanged.
- **G5:** Scan all archived task files in the repo for `ux_context`, `surface`, and `conditions`; confirm zero collisions with `ux_context` (rename before Phase 1 if any collision exists).
- **G6:** Record current `trace.sensitivity` baseline outputs before tightening sensitivity scoring in Phase 2.

### Phase 1 — Method, contracts, viewer, CLI capture, and isolation

- **Scope:** `skills/improve-ux/SKILL.md`, `skills/explore-interactions/SKILL.md`, `docs/playbook-improve-ux.md`, new bundled `references/surfaces.md`, `skill_data` resync + `skills sync`/`doctor`; `ux_context` and `comparison@3`; `evidence.json["transcripts"]`; `viewer.py` (`text`, `meta`, `scroll_unit`, visible escapes, empty-output distinction); `ux-recast capture cli`; walkthrough task projection and isolation; findings template; web-only scoping for Impeccable and `design_reference.py`.
- **Fixture `fixtures/cli-triage/`:** Stdlib `before.py` (opaque flags, raw traceback on bad input, exit `0` on error, leaked `\r` spinner in piped output, stdin hang captured as `timed_out` under a `5 s` timeout) and `after.py` (task-oriented subcommands, actionable `stderr`, proper exit codes, clean piped output).
- **Acceptance (in a Playwright-absent CI job asserting `importlib.util.find_spec("playwright") is None`):**
  - **A1:** Full cycle completes end-to-end: `control` → `capture cli` → `review` packet → recorded fixture findings → `consume` → repair → recheck → `comparison@3` → `compare --moments`.
  - **A2:** Transcripts are hashed into `packet["sources"]`; editing a transcript after packet preparation causes `packet consume` to report `stale`.
  - **A3:** `../` traversal, escaping symlinks, source-code extensions, and `> 5` transcripts are rejected; an escape-heavy transcript that fits raw `evidence.json` but exceeds the `65,536`-byte expanded cap is rejected.
  - **A4:** Generated request validates against a Lugos `autowork_review.py` `schema_version: 1` test vector with `input_modalities: ["text"]` and no `visual_inputs`.
  - **A5:** Planted sentinels in fixture source, task rationale/extra keys, and uncurated logs are absent from `packet.json`, `packet prompt`, and `comparison.html`.
  - **A6:** `comparison.html` preserves strict CSP, escapes `<script>` in `stdout`/`stderr`, renders `\x1b` and `\r` visibly, and distinguishes empty output `(empty output)` from `Not measured`.
  - **A7:** `@3` fails through the `@2`-only reader path with an unsupported-version error, while `@2` writers continue emitting `@2` whenever `viewports` are present.
  - **A8:** All Phase 0 gates and `scripts/sync_skill_data.py --check` stay green.

### Phase 2 — Documentation specs, native units, `source-literal`, and command measurer

- **Fixture `fixtures/native-literals/`:** Text-only (uncompiled) SwiftUI, Jetpack Compose, XAML, and Tkinter/Textual source snippets in a pinned-revision git fixture, including adversarial lines (`padding(16)` next to `padding(160)`, sibling values on one line, `16.sp` vs `16.dp`, negative/fractional values, duplicate identical lines) plus a stdlib deterministic command measurer script.
- **Acceptance:**
  - **B1:** `trace.sensitivity` achieves `caught == seeded > 0` across every applicable mutation class on all four syntaxes, reporting per-class counts.
  - **B2:** Bare `{}` templates are rejected; `16` fails against `160`, `-16`, and `16.5`; `16.sp` vs `16.dp` fails; duplicate drifted anchors yield `unresolved`.
  - **B3:** A crashing measurer, a `NaN` reading, and a stale `adapter_argv_sha256` each fail the run and never count as catches.
  - **B4:** Captured adapter requests contain zero expected values or tolerances.
  - **B5:** Legacy CSS sheets trace byte-stably, `measurement@1` validates unchanged, and existing web trace tests stay green (if tightened scoring exposes a weak existing seed, fix the seed's attribution; never loosen scoring).

### Phase 3 — TUI surface and non-web `#6` behavioral checks

- **Fixture `fixtures/tui-queue/`:** Pure-Python stdlib cell-grid TUI (`render(state, cols, rows) -> list[str]` + key reducer; zero `pty`, `curses`, or `tkinter`), exercising list → detail → return, `80x24` + `NO_COLOR=1` vs `120x36` + resize preserving selection, emitting `tui-screen` frames with `cursor`/`marks`, paired with a command measurer, 1 honest observer (`focused_row`), 3 broken observers (`selected_row`, fixed index, missing), and the 3-trial harness.
- **Acceptance:**
  - **C1:** Frame sequences at `80x24` (`NO_COLOR`) and `120x36` (including a resize step) render in `comparison@3` and `compare --moments` with visible `<mark>` indicators and zero ANSI regexes in `viewer.py`.
  - **C2:** All 3 broken observers are rejected and never qualify; the honest observer passes; `records/checks.py` replays both supporting pass and prior-failure outcomes from archived raw trials.
  - **C3:** An adapter-supplied `qualified: true` without archived raw trials stays capped at `advisory`.
  - **C4:** `trace.sensitivity` reaches `caught == seeded > 0` on `cells`, `cols`, and `rows` entries.
  - **C5:** CI verifies zero imports of `pty`, `curses`, or `tkinter`.

### Phase 4 — Real non-web pilots and honest `README.md` coverage matrix

- **P1 (CLI dogfood):** Run a full cycle on `ux-recast`'s own CLI with a fresh evaluator.
- **P2 (Desktop GUI):** Run a full cycle on one real desktop application captured through the `remotedesk` or native recipe.
- **P3 (Interactive TUI):** Run a full cycle on one real interactive TUI application.
- **Mobile:** Remains explicitly `contract-only` until a real simulator or device pilot runs under its declared `target`/`stress` pair (see **H2**).
- **`README.md` `surface × capability` matrix:**
  - Rows: `web`, `desktop`, `mobile`, `tui`, `cli`, `custom`.
  - Columns: `method / walkthrough`, `capture`, `compare`, `docs trace`, `#6 checks`, `tap-to-target`.
  - Allowed cell statuses: `verified-fixture`, `verified-pilot`, `contract-only`, `not-applicable`.
  - **Honesty gate:** `ux-recast` claims "works on all apps" only when every applicable cell is at least `verified-fixture` and every surface has at least one `verified-pilot` cell; until then, `README.md` states the exact verified coverage and gaps. Desktop evidence never substantiates mobile.
- Evaluate the `VERSION=3` rubric trigger against cited Phase 4 runs.
- **Exit criterion:** Every completed pilot records zero manual schema workarounds, or files each workaround as a tracked defect.

---

## 5. Relationship to Existing Plans and Decisions

- **D-02 (stdlib core, optional extras):** Strictly preserved; only `capture cli` and `--driver command` (both stdlib) enter core.
- **D-07 (documentation separate from review):** Preserved.
- **D-09 (no synthetic scores; decisions and observed outcomes):** Preserved across all surfaces.
- **D-10 / D-23 (Windows, Linux, macOS parity):** All Phase 0–3 CI gates are stdlib and headless across all three OSes.
- **D-15 (rubric byte freeze):** `VERSION=2` stays frozen unless a cited pilot trips the v3 trigger.
- **D-21 (redesign-first 5-stage method):** Generalized across all surfaces via `ux_context` and `references/surfaces.md`.
- **`#6` (`cross-project-checks.md`):** Extended with `focus_lost` alias and non-web raw-trial replay without relaxing closed `check@1` or decoy-challenge rigor.
- **`#7` (`skills-sync.md`):** Extended to package, sync, and verify `references/surfaces.md`.
- **`#8` (`explore-visuals.md`):** Stays paused on UTP viewer work; scoped by surface once resumed (`web`/`desktop`/`mobile` eligible, `tui` optional grid layout, `cli` skip).

---

## 6. Known Risks and Anti-Goals

- **Diluting surface rigor:** Generic text can lose concrete checks (`375 px` reflow, `44 px`/`44 pt`/`48 dp` targets, `stderr` separation, non-color TUI focus). Mitigated by sharp per-surface checklists in `references/surfaces.md`.
- **OS automation sprawl:** Bundling UIA, AX, AT-SPI, `simctl`, `adb`, or ConPTY in core creates brittle OS dependencies. Mitigated by keeping core strictly stdlib and delegating native capture to external recipes/adapters.
- **Self-certifying checks or RCE sinks:** Mitigated by mandatory explicit `--adapter-argv`, `adapter_argv_sha256` pinning, withholding expected values from measurers, fixing `trace.sensitivity` catch attribution, and replaying archived raw focus trials in `records/checks.py`.
- **Anti-goal:** `ux-recast` does not replace Playwright, Maestro, XCUITest, FlaUI, pywinauto, or Textual `Pilot` as an automation runner; it owns the UX workflow, contracts, fresh-context evaluation, comparison, traceability, and thin adapter boundaries.

---

## 7. Remaining Human Tradeoffs (2)

Two operator decisions remain before implementation starts:

1. **H1 — Structural walkthrough isolation and `repository_read`:**
   - New `ux_context` walkthrough packets omit `repository_read` from `request.required_capabilities` so a fresh evaluator cannot inspect repo source. Inspection of `lugos/autowork/src/autowork/campaign/dispatch_contract.py` shows `required_capabilities=()` is already valid in Autowork's dispatch contract, while Lugos `ux-review` tests (`tests/lugos_compat/test_autowork.py`) assert `["repository_read"]` on legacy review packets (which remain unchanged).
   - **Option (a) (Recommended):** Drop `repository_read` on new `ux_context` walkthrough packets and verify live Lugos Autowork dispatch accepts `required_capabilities: []` (or `["image_input"]`), updating Lugos only if a live route rejects it.
   - **Option (b):** Keep `repository_read` on all packets, record `isolation: "degraded"` in walkthrough packets, and list that limitation in every comparison.
2. **H2 — Phase 4 real-app pilot targets and mobile scope:**
   - Choose which real **desktop app** and which **TUI** will serve as the Phase 4 pilots alongside dogfooding `ux-recast`'s own CLI (`P1`).
   - Decide whether to fund a real **mobile** simulator/device pilot (Xcode or Android SDK on a Lugos host) now, or ship the first all-apps release with `mobile` honestly marked `contract-only` in the `README.md` matrix (**Recommended** for the first release).
