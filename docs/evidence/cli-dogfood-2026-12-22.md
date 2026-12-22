# `#9` Phase 4 `P1` CLI Dogfood Evidence — `ux-recast` CLI

**Date:** 2026-12-22  
**Plan:** [docs/plans/all-apps-support.md](../plans/all-apps-support.md) (`P1` dogfood of `ux-recast`'s own CLI)  
**Surface:** `cli` (`ux_context.target`: `piped happy path (COLUMNS=80, NO_COLOR=1, isatty=false)`; `ux_context.stress`: `invalid input and recovery (unknown command, invalid task schema, conflicting flags)`)  
**Run ID:** `4901da949cc0` (`task_sha256`: `a8cffa2fb448dcc97bf01603b6f00cba90476b5ae734931ccb25c28f0e7ca15b`)  
**Schema workarounds required:** `0`

---

## Summary

Executed a complete browserless CLI walkthrough assessment (`control` → `ux-recast capture cli` → `review --mode walkthrough` → isolated `packet prompt` → fresh-context zero-tool evaluator → `findings` → `packet consume` → `finish --result remaining`) against `ux-recast`'s own CLI (`python -m ux_recast.cli`).

- **Walkthrough packet isolation verified:** `required_capabilities: []` (H1), `input_modalities: ["text"]`, no `visual_inputs`, no `source`/`assumptions` metadata, no workspace file paths in the prompt (`17,274` chars well under the `65,536`-byte expanded cap).
- **Capture defect caught and fixed during dogfood:** The initial `validate-ok` capture printed a JSON-escaped Windows file path (`C:\\Users\\...\\good-task.json`), exposing that `cli_capture._normalize_workspace` normalized raw and POSIX prefixes but not JSON-escaped backslash strings. Fixed in `src/ux_recast/evidence/cli_capture.py` and covered by `test_cli_capture_normalizes_json_escaped_workspace_paths`.
- **Rubric `VERSION=2` trigger check:** Passed with zero web misapplication. The fresh evaluator (`fresh-subagent (flash, zero tools)`) evaluated `COLUMNS=80`, `isatty`, `stdout`/`stderr` separation, exit codes, and error recovery cleanly using `VERSION=2` + `ux_context`, without applying web widths or citing `web-form-design.md`. `rubric.md` and `autowork-reviewer.md` stay byte-frozen at `VERSION=2`.

## Captured steps (5)

| Step | Command | Exit code | Control bytes (`stdout`/`stderr`) | Observed streams |
| --- | --- | --- | --- | --- |
| `help` | `python -m ux_recast.cli --help` | `0` | `false` / `false` | Empty `stdout`; 39-line docstring written to `stderr` |
| `validate-ok` | `python -m ux_recast.cli validate task <WORKSPACE>\good-task.json` | `0` | `false` / `false` | `{"valid": true, ...}` on `stdout`; empty `stderr` |
| `validate-bad` | `python -m ux_recast.cli validate task <WORKSPACE>\bad-task.json` | `2` | `false` / `false` | `{"valid": false, "field": "task.goal", "error": "task.goal: missing"}` on `stdout`; empty `stderr` |
| `unknown-verb` | `python -m ux_recast.cli bogus-verb` | `2` | `false` / `false` | Empty `stdout`; verbatim 39-line help dump on `stderr` with no mention of `bogus-verb` |
| `measure-conflict` | `python -m ux_recast.cli document measure --url ... --driver command ...` | `2` | `false` / `false` | `{"invoke": false, "error": "--url and --driver command/--adapter-argv are mutually exclusive"}` on `stdout`; empty `stderr` |

## Fresh-context walkthrough findings (`5` actionable, `0` deferred)

Recorded through `local_agent.record` (`accepted: true`), verified current via `packet consume` (`applicable: true`, `findings: "current"`), and closed `remaining` as an assessment baseline for a future CLI ergonomics pass:

| ID | Step | Category | Severity | Summary |
| --- | --- | --- | --- | --- |
| `F-01` | `unknown-verb` | `observed failure` | High | Unrecognized verb exits `2` and dumps the full 39-line help text to `stderr` without naming `bogus-verb` or explaining why the command failed. |
| `F-02` | `help` | `observed failure` | Medium | `--help` exits `0` yet routes all help text to `stderr` with empty `stdout`, breaking piped usage (`ux-recast --help \| grep validate`). |
| `F-03` | `help` | `heuristic concern` | Medium | Top-level `--help` prints 25 ungrouped commands with lines up to `264` characters wide under `COLUMNS=80` and exposes internal jargon (`Lugos scripts`, `shim`, `D-07`). |
| `F-04` | `measure-conflict` | `observed failure` | Medium | Conflicting flags write `{"invoke": false, "error": ...}` to `stdout` (empty `stderr`), introducing an unexplained `invoke` key and diverging from `unknown-verb` and `validate-bad`. |
| `F-05` | `validate-bad` | `heuristic concern` | Low | Validation failure names only the first missing field (`task.goal: missing`) without expected type/format hints or remaining missing fields. |

## Limitations

- Automated fresh-evaluator inspection, not a test with human participants.
- Interactive TTY (`isatty=true`) behavior was not exercised (the `ux-recast` CLI has no interactive prompts or ANSI color paths).

---

## Repair pass and fresh-context verification (`F-01`–`F-05` addressed)

**Verification Run ID:** `569354496112` (`task_sha256`: `09e67aff32b38589c6ee389c4022a6581097bc8199cd1346c238993c238d9a5e`)  
**Result:** `verified` (`0` actionable findings on fresh-context recheck)

All five findings were addressed in `src/ux_recast/cli.py` and pinned by `tests/test_cli_ergonomics.py`, while preserving existing Lugos compatibility (`tests/lugos_compat/`) and JSON refusal callers (`tests/records/test_lessons.py`):

| ID | Disposition | After-repair captured behavior (`cap_after/transcript.json`) |
| --- | --- | --- |
| `F-01` | `addressed` | `ux-recast bogus-verb` exits `2`, leaves `stdout` empty, and writes `ux-recast: unknown command 'bogus-verb'`, available commands, and `--help` guidance to `stderr`. |
| `F-02` | `addressed` | `ux-recast --help` exits `0`, writes help to `stdout`, and leaves `stderr` empty (`ux-recast --help \| grep validate` now works cleanly). |
| `F-03` | `addressed` | Top-level help is grouped into five plain categories wrapped to `<= 80` columns with internal jargon (`Lugos scripts`, `shim`, `D-07`) removed. |
| `F-04` | `addressed` | Conflicting `document measure` / `document trace` flags write a plain usage error to `stderr` (exit `2`, empty `stdout`, no `invoke` key). |
| `F-05` | `addressed` | `validate` preserves `valid`/`field`/`error` while adding `missing` (all missing required fields with expected types) and `hint`, plus clean `stderr` errors on malformed JSON. |

- **Before/after `comparison@3` + `compare --moments`:** Validated `ux-recast/comparison@3` (`conditions.surface: "cli"`) and rendered self-contained strict-CSP HTML (`17,964` chars, zero JS) pairing all before/after CLI text panels with `exit_code`, `isatty`, and control-byte metadata.
- **Fresh-context recheck:** Re-captured the identical 5-step sequence with `ux-recast capture cli`, built a fresh isolated text-only walkthrough packet (`required_capabilities: []`, `input_modalities: ["text"]`, `16,009` chars), and evaluated it with a fresh zero-tool subagent (`fresh-subagent (flash, zero tools)`), which returned `findings: []` (`accepted: true`, `packet consume`: `current`, `control finish --result verified`).
