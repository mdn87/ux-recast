# 7. Install both UX Recast skills without a checkout

**Proposal for review · revised 2026-12-17.** Give any project or user workspace access to `improve-ux` and `explore-interactions` from one installed release. The package ships the complete method. `ux-recast skills sync` writes self-contained skill files directly into each local client's skill folder so agents can load them without shelling out on every turn or breaking across routine upgrades. The user's project stays the working directory.

The [baseline](../evidence/portable-workflow-baseline.md) lists today's missing resources. These commands are proposed. Start the pilot with a reviewed wheel in a clean environment. The short `pipx install ux-recast` form assumes a published release and is outside this design change.

```sh
pipx install /path/to/ux_recast-VERSION-py3-none-any.whl
ux-recast skills sync --scope user --dry-run
ux-recast skills sync --scope user
ux-recast doctor --scope user --json
```

Use `--scope user` when you want both skills available across all local repositories (including multi-project folders without a shared root `.git`). Use `--scope project` (the default inside a Git repository) when a team wants to check the managed skill files and lock record into a specific repository. A repeat sync with the same package leaves files and timestamps untouched. Sync needs no login, background process, agent configuration edit or global hook.

## Three agents, two managed targets, explicit shadow checks

| Local client | Project destination under repo root | User destination under home | Higher-priority / alternate roots `doctor` must check for shadowing |
| --- | --- | --- | --- |
| [Codex](https://learn.chatgpt.com/docs/build-skills) | `.agents/skills/<name>/` | `~/.agents/skills/<name>/` | `~/.codex/skills/<name>/` |
| [Antigravity](https://antigravity.google/docs/skills/) | Same physical directory as Codex | Same cross-tool directory as Codex | `~/.gemini/config/skills/<name>/` (higher priority than `~/.agents/skills/`), `.agent/skills/<name>/`, `_agents/skills/<name>/`, `_agent/skills/<name>/` |
| [Claude Code](https://code.claude.com/docs/en/skills) | `.claude/skills/<name>/` | `~/.claude/skills/<name>/` | `.claude/commands/<name>.md`, `~/.claude/commands/<name>.md` |

These paths come from the linked vendor documentation and local inspection on Windows (where `~/.gemini/config/skills/` and `~/.codex/skills/` both hold active global skills). They still need native discovery tests per client. Treat the shared `.agents/skills/<name>/` target as one physical write and report both Codex and Antigravity as consumers. Never promise per-agent isolation in that directory. Flag any same-name skill or command in the alternate roots above as `shadow_risk`, naming which client prioritizes which path. Leave existing forwarders and personal files alone.

## The release owns the full method without a build-time rewrite compiler

Keep the [two source skills](../../skills) as the only editable versions. Package an explicit allowlisted tree under `ux_recast/skill_data/` and verify in CI that both a clean wheel install and an editable install resolve the exact same manifest through `importlib.resources`. No link back to a clone, mutable package directory or network is required.

Avoid a fragile build-time Markdown link-rewriting compiler. Instead, lay out each packaged skill folder so its instructions use ordinary relative links that work identically from a source checkout and from a synced skill directory, while Python helpers are invoked through the installed CLI (`ux-recast skills tool ...`) rather than `python scripts/...`.

| Include in `ux_recast/skill_data/` | How to prove it works away from the source tree |
| --- | --- |
| `explore-interactions/`: `SKILL.md`, `agents/openai.yaml`, `references/examples.md`, `references/tools.md` | Load `SKILL.md` directly with no shell call, resolve both relative reference pages from the synced folder, and keep names, descriptions, optional use and review limits identical to source. |
| `improve-ux/`: `SKILL.md`, plus bundled `references/playbook-improve-ux.md`, `references/redesign-references.md`, `templates/brief.md`, `templates/flows.md`, `templates/comparison.example.json` | Load `SKILL.md` directly with no shell call, follow its relative links to the playbook, references and three templates inside the synced folder, and label optional repository history links as online references. |
| Helper code (`coverage_sketch.py`, `assets/coverage.html`, `design_reference.py`) | Expose only the two bundled helpers via `ux-recast skills tool coverage -- ...` and `ux-recast skills tool reference -- ...` using the installed interpreter and the caller's working directory. Keep `assets/coverage.html` beside the helper and preserve local-input, no-overwrite and explicit `--live` rules. Use the existing viewer template in `ux_recast.records` for `compare`. |
| Resource manifest (`manifest.json`) | Record schema, package version, tool-CLI format major (`tool_format: 1`), and each logical path's byte count and SHA-256 (LF-normalized for first-party text). Reject missing, duplicate, case-colliding or escaping entries. Exclude project records, caches, provider data, credentials and third-party toolchains. |

The bundle digest is the full SHA-256 of the canonical `manifest.json` (sorted keys, sorted paths, UTF-8, compact JSON, no trailing newline, excluding its own digest). A static pytest check verifies that every relative Markdown link inside `ux_recast/skill_data/` resolves to a packaged file, failing CI on any unresolved dependency.

### Self-contained skill files instead of CLI-shell-out stubs

Writing full self-contained Markdown files (~15–25 KB total across both skills) directly into `.agents/skills/<name>/` and `.claude/skills/<name>/` solves two real operational problems:

1. **Zero shell dependency to read a skill.** Read-only subagents, shell-restricted environments and restricted-PATH shells (such as Codex's `inherit = "core"` policy) can read the complete instructions and references directly without calling `ux-recast skills read`.
2. **Routine upgrades do not brick every repository.** Each managed `SKILL.md` starts with YAML frontmatter followed by a single inert provenance comment:

```markdown
<!-- ux-recast-managed: skill=explore-interactions version=0.1.0.dev4 tool_format=1 bundle=sha256:HEX -->
```

Upgrading `ux-recast` from `0.1.0.dev4` to `0.1.0.dev5` (same `tool_format`) leaves synced skills usable immediately:

- `ux-recast doctor` reports minor/patch `version_drift` as an advisory notice (exit 0 by default, or exit 1 under `--strict`) so you can run `ux-recast skills sync --update` on your own schedule.
- Only an incompatible `tool_format` change (breaking CLI flags on `ux-recast skills tool ...`) produces a blocking `incompatible_tool` error (exit 1) until resynced.
- Teams that want CI to enforce exact release equality across checked-in project skills pass `ux-recast doctor --strict` (checking exact `VERSION@sha256:HEX` against `.ux-recast/skills.lock.json`) rather than making agents refuse to load a skill after a patch upgrade.

`ux-recast skills tool coverage` and `ux-recast skills tool reference` remain the only executable entry points and never run during skill discovery or accept arbitrary executables.

## Sync, migration and recovery

1. **Scope resolution.** `--scope project` defaults to the current Git project root (from a nested folder, require `--project PATH` naming the intended root; refuse if no Git root exists and suggest `--scope user`). `--scope user` targets `$HOME` explicitly. Never write parent non-Git workspaces automatically, install a package, edit trust settings, register hooks, enable UX review or import [project lessons](cross-project-checks.md).
2. **Deterministic planning and lock record.** `--dry-run` plans every destination together and reports scope, version, bundle digest and each `create`, `unchanged`, `update` or `conflict` with a reason; it writes nothing. Maintain `.ux-recast/skills.lock.json` under the project root (or `~/.config/ux-recast/skills.lock.json` for `--scope user`) with format version, package version, `tool_format`, bundle digest and relative paths and hashes of every managed file. No usernames, timestamps or absolute paths. Normalize generated Markdown to LF and tolerate Git CRLF checkout translation when verifying managed text hashes.
3. **Conflict and legacy-forwarder handling.** Only create absent targets or update previously managed, unchanged files. Derive destinations solely from the two supported skill names and scope, never from lockfile paths. A handwritten file at a target, unexpected extra file in a managed skill folder, a corrupt lock record, a locally edited managed file or a same-name legacy command/forwarder (such as `MyDocs/.agents/skills/explore-interactions/SKILL.md` or `MyDocs/.claude/commands/explore-interactions.md`) is a conflict. Default `skills sync` aborts the entire plan without overwriting or adopting anything and leaves unrelated skills untouched. Provide an explicit, documented migration step: remove prior checkout forwarders manually (or pass `--adopt-conflicts` only if intentionally replacing verified unmanaged files—omitted from v1 so v1 stays strictly non-destructive). Never follow symlinks, junctions or path aliases out of scope.
4. **Atomic update and rollback.** A new package version updates previously managed, unchanged files only on `skills sync --update`. Stage new files beside their destinations, hold a lock file, recheck paths and byte hashes before replacing, and write the lock record last. Abort on concurrent modification. Keep enough prior state to roll back an interrupted write, restoring only files matching the interrupted operation; if recovery cannot complete safely, report the exact paths and retain the recovery record. To roll back a release, reinstall the previous trusted wheel and run `skills sync --update`.

## What doctor can establish

`ux-recast doctor` uses the same scope and target resolution, is read-only and works offline. Its JSON report includes `scope`, `installed_version`, `tool_format`, `bundle_digest`, `checks` and `clients`. Each check carries a stable code, severity (`ok`, `advisory`, `error`), relative or `~`-prefixed target and suggested action. Never include file contents, secrets or environment dumps.

| Observation | Report and next action |
| --- | --- |
| Packaged resources intact, synced files match lock and installed `tool_format` matches | `files_ok` per destination; `discovery: unverified` per client until natively exercised. |
| Installed package is newer/older than synced files, same `tool_format` | `version_drift` (`advisory`; escalates to `error` under `--strict`). Skills remain usable; suggest `skills sync --update`. |
| Incompatible `tool_format`, missing packaged asset, missing synced file or local edit | `incompatible_tool`, `bundle_invalid`, `missing` or `modified` (`error`). Name the exact release or file. |
| Same-name skill/command in `~/.gemini/config/skills`, `~/.codex/skills`, `.claude/commands`, `.agent/skills` or user override | `shadow_risk` (`advisory` or `error` under `--strict`), naming the shadowed client and higher-priority path. No automatic deletion. |
| Unreadable target, interrupted sync or absent optional client/browser tool | `unreadable` / `recovery_needed` (`error`); absent client or Playwright reported separately as `untested`. |

Exit codes: `0` means checks/plan succeeded (including advisory `version_drift` without `--strict`), `1` means actionable conflict, error or `--strict` drift, and `2` means invalid invocation or incomplete inspection. A clean report verifies files on disk only; it cannot prove a running client loaded the skill.

## Delivery and verification

1. **Package and wheel proof first.** Extend [the installed-wheel probe](../../tests/test_package_data.py) to assert `ux_recast/records/templates/comparison.html` (missing today) and every allowlisted file in `ux_recast/skill_data/`, plus `ux-recast skills tool coverage` and `ux-recast skills tool reference`. Add a pytest link-integrity test covering all relative links in `skill_data/`. Require a real wheel build and clean-venv install in CI (no skipped build, no checkout on `sys.path`).
2. **Exercise sync and doctor across platforms.** On Windows, macOS and Linux test fresh repositories and isolated user roots (`HOME` / `USERPROFILE` overrides), covering spaces and Unicode paths, repeat sync, moved repository, patch upgrade (`version_drift` keeps working), `tool_format` bump (`incompatible_tool`), modified file, legacy forwarder conflict, `~/.gemini/config/skills` and `~/.codex/skills` shadowing, symlink escape, interrupted write recovery, `--update` and rollback. Assert zero writes outside the plan, zero project data in the wheel and zero writes by `doctor`.
3. **Prove native client discovery.** On Windows and macOS (and Linux where available), install only the built wheel with no `ux-recast` checkout, run `skills sync` and invoke both `improve-ux` and `explore-interactions` in fresh Codex, Claude Code and Antigravity sessions (including a read-only/shell-free check that the full `SKILL.md` and `references/` are readable directly). Run `skills tool coverage` from the target repo to confirm an offline study renders. Record OS, client versions, package version, bundle digest, observed outputs and any unavailable clients separately.

Ship #7 independently of any promoted checks so every repository gets both skills cleanly before the two-project pilot begins.
