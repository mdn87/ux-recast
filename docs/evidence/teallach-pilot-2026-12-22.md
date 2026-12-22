# `#9` Phase 4 `P2` Desktop/Appliance Pilot Evidence — Teallach (`kitchen-timer`)

**Date:** 2026-12-22  
**Plan:** [docs/plans/all-apps-support.md](../plans/all-apps-support.md) (`P2` desktop/appliance pilot selected by operator decision H2)  
**Target application:** Teallach (`teallach` at commit `98264d8`, Elo EPS15S3 15-inch 4:3 kitchen-counter touchscreen appliance HUD, `1024x768`, scale `1`, touch-only — kept strictly read-only during this pilot)  
**Surface:** `desktop` (`ux_context.target`: `1024x768 Elo EPS15S3 touch panel, Linen light theme, normal text (scale 1)`; `ux_context.stress`: `1024x768 Elo EPS15S3 touch panel, extra-large text + Slate dark theme (scale 1)`; `ux_context.extra`: `["night hours dimmed screen", "service disconnected / reconnecting"]`)  
**Run ID:** `433d39e99dc0` (`task_sha256`: `dc9975e7daae3e6131a3e0feee02107e25e9887dfa6e6d4b939d2bf6ecbcb74f`)  
**Schema workarounds required:** `0`

---

## Summary

Executed a complete, read-only `#9` multi-surface cycle against Teallach's real `kitchen-timer` artifacts (reusing captured `before/` and round-6b `after/` PNGs, round-6 observed step transcript, and verbatim `web/src/styles/tokens.css` / `web/src/timers/timers.css` geometry constants):

1. **Legacy backward compatibility on live Teallach checkout:** All 7 existing Teallach `ux/*/task.json` contracts (legacy, without `ux_context`) and all 7 existing `ux/*/comparison.json` (`ux-recast/comparison@1`) records validated `valid: true` unchanged under `#9`.
2. **Eliminated the pre-`#9` web-viewport workaround:** Previously, Teallach had to explain in prose inside `assumptions` and `comparison@1` `conditions.viewports` why no `375 px` viewport was captured (`"the text sizes stand in for a second viewport; no 375 px capture"`). With `#9`, `ux_context` and `comparison@3` (`conditions.surface: "desktop"`, `conditions.environments`) express the Elo `1024x768` normal vs extra-large + Slate conditions directly with zero workarounds.
3. **Structural walkthrough isolation & H1 verified:**
   - The pilot copied Teallach's real `task.json` verbatim (including `source` and `assumptions` containing internal roundtable slugs, commit SHAs `1953047`/`4d3f8d1`, and review ID `V-20261220-efed41a9`) and added `ux_context`.
   - `review --mode walkthrough` emitted `required_capabilities: ["image_input"]` (H1: `repository_read` dropped while `image_input` stayed attached for the 5 screenshots), `input_modalities: ["text", "image"]`, `visual_inputs` (5 screenshots), and `sources` hashing `evidence.json`, all 5 PNGs, and `step-transcript.txt` (`31,188`-char handoff prompt, well under the `65,536`-byte expanded cap).
   - Zero internal metadata from `task.source`, `task.assumptions`, or workspace transcript paths leaked into `packet.json` or `handoff.txt`.
   - Modifying `step-transcript.txt` after recording findings caused `packet consume` to report `applicable: false, findings: "stale"` immediately.
   - Running a non-walkthrough `review --detect-target` on `surface: "desktop"` recorded `"skipped: surface (desktop) is not web"` instead of running the web-only Impeccable detector.
4. **Comparison (`comparison@3` + `--moments`):** Validated `ux-recast/comparison@3` and rendered a self-contained zero-JS strict-CSP `comparison-final.html` pairing before/after PNGs with `#9` `meta` fields (`panel: "1024x768"`, `theme`, `text_size`, `scale: 1`).
5. **Documentation trace (`source-literal` + `--driver command` `measurement@2` + hardened `trace.sensitivity`):**
   - Pinned 5 real Teallach literals (`--band-h: 148px`, `--edge-inset: 33px`, `--dock-height: 72px`, `--target-primary: 67px` in `web/src/styles/tokens.css`, and `column-gap: 11px` in `web/src/timers/timers.css`) using `source-literal`, plus 2 `rendered` `driver: "command"` entries (`timer_band.height = 148 px` with formula `S1`, `timer_band.width = 958 px` with formula `1024 - 2 * S2`).
   - `document measure --driver command` emitted valid `ux-recast/measurement@2` (`surface: "desktop"`, `geometry: "1024x768px"`, `scale: 1.0`, `adapter_argv_sha256`).
   - `document prepare` + `document render` + `document trace --driver command --sensitivity 40 --seed 7` passed with `checked: 7`, `deltas: []`, and **`sensitivity: 40/40 caught`** across all 7 mutation classes (`formula: 2/2`, `geometry: 2/2`, `line: 3/3`, `literal: 4/4`, `neighbor-numeric: 18/18`, `unit-swap: 6/6`, `value: 5/5`, `invalid_reasons: []`).
   - Verified across all 31 logged adapter calls that zero expected values or tolerances were ever transmitted to the measurer.
6. **Rubric `VERSION=2` trigger check:** Passed (trigger did not fire). The fresh multimodal evaluator understood the `1024x768` touch appliance conditions cleanly from `ux_context` and `device_input`, did not demand a `375 px` mobile web width, and did not misapply `web-form-design.md`. It noted that the contextual rubric mentions keyboard focus visibility/order while `device_input` declares a touchscreen-only panel, and correctly refrained from fabricating keyboard defects. `rubric.md` and `autowork-reviewer.md` stay byte-frozen at `VERSION=2`.

---

## Fresh-context multimodal walkthrough findings (`5` actionable, `4` deferred notes)

Inspected by a fresh isolated evaluator (`fresh-subagent (flash, visual-only)`) given only `handoff.txt`, `findings.template.json`, and 5 round-6b PNGs (`01-target-home-one-timer.png`, `02-stress-home-xlarge-two-timers.png`, `03-target-weather-four-timers.png`, `04-target-alarm-two-finished.png`, `05-extra-service-disconnected.png`), recorded via `ux-recast findings` (`accepted: true`), verified current via `packet consume` (`applicable: true`, `findings: "current"`), and closed `remaining` (Teallach kept strictly read-only):

| ID | Step / Screenshot | Category | Severity | Summary |
| --- | --- | --- | --- | --- |
| `F1` | Step 5 (`05-extra-service-disconnected.png`) | `observed failure` | High | Floating dark `'Timer NOT started. Use the oven timer.'` banner overlaps and clips the `'From Matt'` card (`'Notes from Matt cannot be checked right no[w.]'`). |
| `F2` | Step 5 (`05-extra-service-disconnected.png` vs `01`) | `heuristic concern` | High | Disabled `Start` and `Repeat 18 min` buttons keep high-contrast dark ink instead of muted grey like inactive `−1 hour`, and the strip shows no offline warning before a failed tap. |
| `F3` | Transcript Step 21 | `observed failure` | High | Tapping `Repeat` during an active Undo replaces `Cancel timer` with `'Bring back the cancelled one'` without naming the cancelled timer or showing countdown seconds. |
| `F4` | Step 3 (`03-target-weather-four-timers.png`) | `observed failure` | Medium | Third band slot `'and 1 more'` sits tightly under `'16:59'` with minimal bottom clearance and no visual signifier showing how to inspect the hidden fourth timer. |
| `F5` | Steps 1–3 (`01`, `02`, `03`) | `heuristic concern` | Medium | Multi-timer band cards match the static single-timer readout box with no tap signifier, and `'18 min timer'` sits tightly against the left/top border in `01`. |

---

## Limitations and honest coverage scope

- **Reuse of kiosk harness captures:** This pilot validated `#9`'s `desktop` walkthrough isolation, `ux_context`, `transcripts`, `comparison@3` / `--moments`, and `source-literal` + `--driver command` (`measurement@2`) on real Teallach artifacts. Because Teallach's HUD is web-backed and captured by its existing Node/Edge kiosk harness, native non-webview OS capture (`remotedesk` / UIA / AX) and non-web desktop `#6` focus observers remain `contract-only` in `README.md`.
- **Visual coverage gap flagged by evaluator (`D1`):** Within the 5-screenshot cap, `02-stress-home-xlarge-two-timers.png` showed extra-large text in Linen while Slate dark theme was covered only in the text transcript; future Teallach passes should pair an extra-large Slate screenshot directly.
- **Automated inspection only:** Not a usability study with older adults at 3 metres on physical Elo EPS15S3 hardware; chime audio and touch responsiveness remain bench checks.
- **Teallach untouched:** `git status` in `teallach` remained clean throughout; `F1`–`F5` are captured here for optional follow-up inside Teallach.
