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
- Recorded as an assessment run (`result: remaining`); addressing `F-01`–`F-05` belongs to a dedicated CLI redesign cycle to avoid breaking existing Lugos shim/CLI callers without explicit compatibility checks.
