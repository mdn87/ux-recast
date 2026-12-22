# Surfaces, Operating Conditions, and Capture Recipes

`ux-recast` classifies every task by the **surface the person experiences**, never by the test driver. Declare `ux_context` in `task.json` during Stage 1 (`surface`, distinct `target` and `stress` strings, optional `extra`, and `note` when `surface == "custom"`), then carry both conditions through Stages 2–5, including the Stage 4 repair and recheck gate.

Electron, Tauri, and IDE-webview shells are `desktop` (even when a web driver inspects their content). Split a journey that materially changes interaction class (for example, a CLI that opens a browser) into two flows and carry the handoff state explicitly across them.

## Surface matrix

| Surface | Target condition | Stress condition | Conditional `extra` | `#8` (`explore-visuals`) | Web-only tools (`impeccable`, CSS registries) |
| --- | --- | --- | --- | --- | --- |
| `web` | Target desktop width (e.g., `1440x900`) | `375 px` narrow mobile viewport | — | Eligible | Applicable |
| `desktop` | Default target window | Minimum/compact window at `150%` (or `200%`) DPI scale | High-contrast / dark theme | Eligible | `skipped: surface` (unless inner webview explicitly audited) |
| `mobile` | Target device default | Compact phone, largest Dynamic Type or font scale, soft keyboard open | Screen reader; external keyboard | Eligible | `skipped: surface` |
| `tui` | `120x36`, color | `80x24` with `NO_COLOR=1`, including an explicit **resize step** between sizes | — | Optional grid-layout exploration only | `skipped: surface` |
| `cli` | Piped happy path (`COLUMNS=80`, `NO_COLOR=1`, observed `isatty` recorded) | Invalid input and recovery (malformed mid-stream input for pipe-only tools; cancel/retry for prompt-only tools) | `tty`: **required** when the tool has prompts, color, spinners, or `isatty` branches; record in `limitations` if absent | Skip | `skipped: surface` |
| `custom` | Declared non-blank condition | Declared distinct stress condition | Declared; non-blank `note` required | Project-defined | `skipped: surface` |

---

## `web`

- **Capture recipe:** Playwright (`fixtures/contact-request/test_flow.py` pattern) or browser-native screenshots + per-step observations in `evidence.json`. Use `ux-recast document measure --url ...` when measuring rendered CSS dimensions.
- **Sharp checks:**
  1. Primary task completes at `375 px` without horizontal overflow or hidden primary actions.
  2. Interactive targets meet `>= 44 px` touch size and clear visible `:focus-visible` outlines.
  3. Keyboard traversal reaches every control in logical order without focus traps.
  4. Text contrast `>= 4.5:1` (`>= 3:1` for UI controls/large text); reduced motion respected.
  5. Errors identify the specific field, preserve entered work, and allow recovery without re-entry.

## `desktop`

- **Capture recipe:** Use the app's native test runner or OS screenshot capture (`remotedesk` / `lugos.vision` on Lugos hosts, Windows UI Automation / WinAppDriver / FlaUI / `pywinauto`, macOS `screencapture` + Accessibility Inspector / XCUITest, Linux AT-SPI, or Playwright/CDP for Electron/Tauri). Save up to 5 screenshots (`.png`/`.jpg`/`.webp`) and/or curated accessibility-tree transcripts (`transcript@1`, `kind: "a11y-tree"`) inside the workspace and reference them in `evidence.json`. For `document measure`/`trace`, supply an explicit `--driver command --adapter-argv FILE`.
- **Sharp checks:**
  1. Minimum window size at `150%` or `200%` DPI scale keeps controls unclipped and readable without dead scrollbars.
  2. Full keyboard workflow works (Tab order, Escape/Enter defaults, OS-idiomatic shortcuts, visible native focus ring).
  3. Window resize, focus loss/return, and modal dialogs preserve unfinished input and return focus cleanly.
  4. System theme (light/dark/high-contrast) maintains legible contrast on labels, borders, and selection states.
  5. Long-running operations show explicit progress, allow cancellation, and distinguish submitted from completed.

## `mobile`

- **Capture recipe:** Simulator, emulator, or real device captures (`xcrun simctl io booted screenshot` / XCUITest on iOS; `adb exec-out screencap` + `uiautomator dump` / Espresso on Android; Maestro / Expo / Flutter integration tests). Record actual device class, OS version, Dynamic Type / font scale, and keyboard state in `conditions.environments`.
- **Sharp checks:**
  1. Touch targets meet platform minimums (`>= 44 pt` iOS, `>= 48 dp` Android) with spacing that prevents mis-taps.
  2. Opening the soft keyboard never obscures the active input, error message, or primary submit action.
  3. Largest Dynamic Type / font scale wraps real domain strings without truncating critical labels or overlapping controls.
  4. Safe areas (notches, home indicator, status bar) and back/gesture navigation preserve state and support cancel/return.
  5. VoiceOver / TalkBack semantics expose clear labels, roles, and state changes.

## `tui`

- **Capture recipe:** Export ordered `ux-recast/transcript@1` (`kind: "tui-screen"`) frames around every key press and resize event using the app's framework harness (for example Textual `Pilot` screen snapshots, `tmux capture-pane`, or a pure-function virtual grid harness like `fixtures/tui-queue/`). Include `lines`, `cols`, `rows`, `color`, and structured `cursor` / `marks` (`focus` vs `selection`). Attach up to 5 workspace-local transcript files in `evidence.json["transcripts"]` (plus optional screenshots only when color styling itself is under review).
- **Sharp checks:**
  1. At `80x24`, primary content, current mode, and key hints remain visible without garbled wrapping or silent truncation.
  2. Under `NO_COLOR=1`, keyboard focus and active selection stay unmistakable via non-color markers (cursor, prefix glyph, reverse/highlight mark, borders).
  3. Resizing between `120x36` and `80x24` mid-flow preserves the user's selected/focused item and unfinished state.
  4. Navigation keys, back/cancel, and help (`?` / `F1` / footer hints) are discoverable from the visible screen alone.
  5. Returning from a detail view to a changing list restores real keyboard focus to the opened item (verify via `#6` raw-trial replay).

## `cli`

- **Capture recipe:** Run the built-in stdlib pipe runner:
  ```bash
  ux-recast capture cli --steps ux/<task>/steps.json --out ux/<task>/before --workspace .
  ```
  Reference up to 5 curated per-step `.txt` transcripts (within the `65,536`-byte expanded cap) under `evidence.json["transcripts"]`. When the CLI has interactive prompts, color, spinners, or `isatty` branches, also capture the conditional `tty` extra with an external PTY harness (`script`, `tmux`, `pexpect`, or platform test runner); if absent, list it explicitly in `comparison.limitations`.
- **Sharp checks:**
  1. Failure paths exit non-zero, write errors to `stderr` (never `stdout`), and provide an actionable recovery hint instead of a raw traceback.
  2. Piped output (`isatty=false`, `NO_COLOR=1`) stays machine-clean: no leaked `\r` spinners, ANSI escape codes, or interactive prompts that hang waiting on closed `stdin`.
  3. `--help` and subcommand grammar are organized around the person's task with copy-pastable examples rather than internal flags.
  4. Invalid or incomplete input preserves safe state, explains what was wrong, and names the next command to run.
  5. Long or destructive commands show clear confirmation/dry-run paths and report what was produced and where.

## `custom`

- **Capture recipe:** Declare the host environment and constraints in `ux_context.note` plus distinct `target` and `stress` conditions (for example, an IDE side panel at narrow vs wide dock width, or a CAD add-in palette at `150%` DPI). Capture via the host's native API, `remotedesk` / `lugos.vision`, or curated transcripts in `evidence.json`.
- **Sharp checks:**
  1. Define 3–6 observable surface checks in `brief.md` and `task.json.acceptance` before Stage 2.
  2. Verify both declared `target` and `stress` conditions before and after changes.
  3. Confirm host conventions (theme, shortcuts, focus handoff between host viewport and panel) are respected.
