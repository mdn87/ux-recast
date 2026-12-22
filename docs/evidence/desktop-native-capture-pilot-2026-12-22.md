# `#9` Phase 4 `P2b` Native Desktop Capture Pilot Evidence — Windows 11 Calculator (`remotedesk` + UIA)

**Date:** 2026-12-22  
**Plan:** [docs/plans/all-apps-support.md](../plans/all-apps-support.md) (complementing [P2 Teallach](teallach-pilot-2026-12-22.md) with a pure non-webview native desktop capture via `remotedesk` + Windows UI Automation)  
**Target application:** Windows 11 Calculator (`CalculatorApp`, native WinUI 3 desktop application, zero browser/webview)  
**Surface:** `desktop` (`ux_context.target`: `460x640 native Windows 11 window, dark theme, 100% scale`; `ux_context.stress`: `320x500 minimum compact window, dark theme, divide-by-zero error recovery`)  
**Run ID:** `bf46b62100bc` (`task_sha256`: `9bfbf99f1a39c78f5bb445aff017a494704e90dfe54b9b6c4f5e3decc78bf75b`)  
**Schema workarounds required:** `0`

---

## Summary

Executed a complete browserless `#9` native desktop capture and walkthrough cycle using the external `remotedesk` + UIA recipe documented in [surfaces.md](../../skills/improve-ux/references/surfaces.md), with zero Playwright or browser code paths:

1. **External native desktop capture (`remotedesk` + Windows UI Automation → `ux-recast/transcript@1`, `kind: "a11y-tree"`):**
   - Positioned Windows 11 Calculator cleanly at `460x640` (target) and drove `12 + 34 =` via UIA `InvokePattern` (no mouse/keyboard hijacking), capturing a cropped `460x640` JPEG via `lugos.vision` (`remotedesk` `/capture`) alongside all 51 UIA controls (`3` disabled).
   - Resized to compact minimum `320x500` client (`336x509` frame, stress) and drove `12 ÷ 0 =`, capturing a cropped `336x509` JPEG via `remotedesk` alongside all 51 UIA controls (`16` disabled — operators and memory buttons disabled while `CE`, `C`, Backspace, digits, and `=` remained active), then closed Calculator cleanly.
   - Packaged both UIA trees as `ux-recast/transcript@1` (`kind: "a11y-tree"`).
2. **Structural walkthrough isolation & H1 verified:**
   - `review --mode walkthrough` emitted `required_capabilities: ["image_input"]`, `input_modalities: ["text", "image"]`, `visual_inputs` (2 JPEGs), and hashed `evidence.json`, both JPEGs, and `a11y-transcript.json` into `packet["sources"]` (`16,135`-char handoff prompt).
   - Planted sentinels in `task.source`, `task.assumptions`, and the transcript file path did not appear in `handoff-p2b.txt`.
   - Mutating `a11y-transcript.json` after recording findings caused `packet consume` to report `applicable: false, findings: "stale"`.
3. **Combined `image` + `text` `comparison@3` + `--moments`:**
   - Validated `ux-recast/comparison@3` (`conditions.surface: "desktop"`) and rendered self-contained strict-CSP HTML (`86,441` chars, zero JS) displaying both the embedded `remotedesk` JPEG and the Windows UIA `<pre>` accessibility tree plus `meta` (`window`, `driver: "remotedesk+UIA"`, `uia_nodes`, `disabled_controls`) in the same panel.
4. **Fresh-context multimodal evaluation & rubric `VERSION=2` check:**
   - Evaluated by a fresh isolated multimodal subagent (`fresh-subagent (flash, visual+uia)`) given only `handoff-p2b.txt`, `findings.template.json`, and the two cropped `remotedesk` JPEGs.
   - Confirmed all 51 UIA control names and enabled/disabled states matched the rendered pixels across both window sizes with zero truncation or overlap (`findings: []`, `accepted: true`, `packet consume`: `current`, `control finish --result remaining` due to uncaptured OS DPI scaling).
   - Rubric `VERSION=2` trigger did not fire; `rubric.md` and `autowork-reviewer.md` stay byte-frozen at `VERSION=2`.

---

## Limitations

- Automated inspection only (not human participant testing).
- Workstation global OS DPI scale (`150%`/`200%`) and Windows High-Contrast theme were not toggled globally during this read-only capture pilot.
- Post-error dismissal (pressing `C`/`CE`/digit after `"Cannot divide by zero"`) was not captured in a third step.
