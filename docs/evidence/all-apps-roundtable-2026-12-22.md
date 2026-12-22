# All-apps support plan roundtable, 2026-12-22

Times are UTC. Technique: `debate-panel` (sealed independent openings, peer rebuttals, and Chair synthesis), driven by the Lugos roundtable CLI over the session document `lugos/.roundtable/sessions/ux-recast-all-apps-20261222.md`. Subject: the initial draft of [all-apps-support.md](../plans/all-apps-support.md) plus verbatim codebase facts captured into the session topic.

## Participants and routes

| Participant | Role | Route | Opening | Rebuttal | Synthesis |
| --- | --- | --- | --- | --- | --- |
| `neon` | `debater` | `agy:neon` (`gemini-4-neon-high`, Autowork packet adapter) | moved (seq 1, 148 s, rc 0) | moved (seq 6, 195 s, rc 0) | — |
| `opus` | `debater` | `agy:opus` (`claude-opus-5-5-high`, Autowork packet adapter) | moved (seq 2, 132 s, rc 0) | moved (seq 4, 80 s, rc 0) | — |
| `astra` | `debater` | `codex` (Codex CLI, headless quiet runner) | moved (seq 3, 137 s, rc 0) | moved (seq 5, 106 s, rc 0) | — |
| `chair` | `chair` | `agy:opus` (`claude-opus-5-5-high`, Autowork packet adapter) | — | — | moved (seq 7, 232 s, rc 0) |

**Dispatch note:** An initial dispatch attempt using `autowork:claude-opus-5-6` and `autowork:codex-astra` hit local pre-release `quota_hold` stops (`claude-opus-5-6` lacked direct target configuration on this host, and `codex-astra` was refused in the sealed `opening` phase because its direct route carries read-only tools) while `agy:neon` completed its opening move cleanly. The session was resumed without re-initialization using `opus=agy:opus`, `astra=codex`, `neon=agy:neon`, and `chair=agy:opus`, converging cleanly (`status: converged`, `stalled: []`, zero retries needed).

## Unanimous agreements across all three families

1. **Six surface names (`web`, `desktop`, `mobile`, `tui`, `cli`, `custom`)**, modeling what the person experiences rather than the capture driver (Electron/Tauri are `desktop`; `custom` requires a `note` plus declared `target`/`stress` conditions).
2. **Freeze `comparison@1` and `@2`; add `comparison@3`** replacing `conditions.viewports` with `conditions.surface` and `conditions.environments` (`target`, `stress`, optional `extra`), avoiding silent loosening of `@2` Improvement Loop rules.
3. **`evidence.json["transcripts"]` as workspace-local UTF-8 file references** (max 5), hashed into `packet["sources"]` for staleness detection and inlined into the prompt text under one `65,536`-byte cap enforced on both raw `evidence.json` and expanded serialized UTF-8 evidence (zero change to the `schema_version: 1` delegate envelope).
4. **Rubric stays byte-frozen at `VERSION=2`** (D-15), with a cited-evidence trigger for any future `VERSION=3` bump.
5. **Stdlib-only core boundary (D-02, D-10/D-23):** No PTY, UIA, AX, AT-SPI, `simctl`, or `adb` code in core; `remotedesk` stays a documented recipe only.
6. **Command measurer security:** `document measure` and `document trace` take explicit `--driver command --adapter-argv FILE` on every invocation, pin `adapter_argv_sha256` in sheets, never read commands from artifacts, and withhold expected values and tolerances from adapters.
7. **`tap_to_target.py` stays web-only** (deferred until a pilot requires non-web point-to-locator targeting).
8. **Comparison viewer stays CSP-locked with zero ANSI parser**, keeping legacy panels byte-identical while distinguishing empty output from missing evidence.
9. **No per-language spelling table in `docs/variables.py`**, and drop `mm`, `in`, `ch` from `UNITS`.
10. **Fix the `trace.sensitivity` scoring loophole** (clean baseline, unchanged control, attributed catch on expected `code`/delta kind or field-specific refusal, `caught == seeded > 0`, plus `neighbor-numeric`, unit-swap, and geometry mutation classes).
11. **Keep `check@1` closed and prevent self-certifying `#6` observers:** Non-web check results stay `advisory` unless archived raw trials from the same observer build replay against harness-owned truth in `records/checks.py` across 3 independent trials. Reject `tkinter` as a CI gate.
12. **Phase 0 golden compatibility gate first**, plus an honest `surface × capability` matrix in `README.md` keeping `mobile` `contract-only` until a real pilot runs.

## Chair rulings on disputed points

| Disputed topic | Ruling | Basis |
| --- | --- | --- |
| Task fields: `ux_context` vs top-level `surface`/`environments` | Single closed optional `ux_context` (`surface`, `target`, `stress`, optional `extra`, conditional `note`) | Astra + Opus over Neon: `task.schema.json` allows `additionalProperties`, so top-level keys risk colliding with archived tasks; adopted Neon's named `extra` list. |
| `source-literal` matching: full line vs substring with boundaries | Full stripped pinned line with one anchored `{}` numeric slot and unit in template (or explicit `unit_basis`) | Astra + Opus over Neon: eliminates sibling-match loopholes (`16` vs `160`); stripping leading/trailing whitespace handles harmless indentation while reporting trailing-comment drift honestly. |
| `cols`/`rows` units and `Ncols` geometry | Add integer-only `cells`, `cols`, `rows` to `UNITS` and `Ncols` to `VIEWPORT`; keep scale out of viewport strings | Astra + Neon over Opus on `cols`/`rows`; Opus + Astra on keeping scale in `measurement@2` rather than viewport strings. |
| Control bytes in `capture cli` | Capture stdout/stderr losslessly with `has_control_bytes` flag and render control bytes as visible escapes (`\x1b`, `\r`) | Neon R2 + Astra over Opus opening: rejecting control bytes breaks capture of broken "before" CLIs that leak spinners/ANSI into pipes. |
| Required CLI condition pair | Piped happy path (`COLUMNS=80`, `NO_COLOR=1`, actual `isatty` recorded) + invalid-input/recovery; `tty` as required conditional `extra` via external adapter (or logged gap) | Opus + Neon (Windows stdlib lacks `pty`) combined with Astra's honesty rule on TTY coverage. |
| Conflict between `focus_lost` and `on_body` | Yield `inconclusive` (not `ValueError`) | Astra + Opus over Neon opening (2–1). |
| TUI focus display in `viewer.py` | Structured `cursor` + `marks` rendered as `<mark data-kind=...>` inside escaped `<pre>` (no ANSI SGR parser) | Opus B2 + Astra: preserves reverse-video focus signal without embedding an ANSI parser in a CSP-locked HTML file. |

## Remaining human tradeoffs surfaced

1. **H1:** Confirm dropping `repository_read` on new `ux_context` walkthrough packets (verification of live Lugos Autowork dispatch; Autowork's `dispatch_contract.py` already defaults `required_capabilities=()`), versus keeping `repository_read` with `isolation: "degraded"`.
2. **H2:** Select the Phase 4 desktop and TUI pilot applications (alongside dogfooding `ux-recast`'s CLI), and confirm shipping v1 with `mobile` marked `contract-only` versus funding a mobile simulator/device pilot upfront.

## Limits of this review

- `opus`, `neon`, and `chair` ran as tool-free Autowork packet participants reasoning from the captured draft and verbatim codebase facts; `astra` ran via Codex CLI from a scratch directory and confirmed key contracts directly (`contracts/__init__.py`, `records/comparisons.py`, `records/viewer.py`).
- No production code was written or executed during this planning roundtable.
