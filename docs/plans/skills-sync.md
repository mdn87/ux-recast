# 7. Install both UX Recast skills without a checkout

**Proposal for review · 2026-12-17.** Give a project access to `improve-ux` and `explore-interactions` from one installed release. The package contains the method. Small agent files called stubs identify the skills and ask the installed command for the exact version they expect. The user's project stays the working directory.

The [baseline](../evidence/portable-workflow-baseline.md) lists today's missing resources. These commands are proposed. Start the pilot with a reviewed wheel in a clean environment. The short `pipx install ux-recast` form assumes a published release and is outside this design change.

```sh
pipx install /path/to/ux_recast-VERSION-py3-none-any.whl
ux-recast skills sync --dry-run
ux-recast skills sync
ux-recast doctor --json
```

From a fresh repository root, the first sync creates four small `SKILL.md` files and one ownership record. A repeat with the same package leaves files and timestamps untouched. For access across local projects, choose `--scope user` explicitly. Sync needs no login, background process, agent configuration edit or global hook.

## Three agents, two directories

| Local client | Project destination under the repository root | User destination under home |
| --- | --- | --- |
| [Codex](https://learn.chatgpt.com/docs/build-skills) | `.agents/skills/<name>/SKILL.md` | `.agents/skills/<name>/SKILL.md` |
| [Antigravity](https://antigravity.google/docs/skills/) | Same physical file as Codex | Same cross-tool location, subject to higher-priority Antigravity skills |
| [Claude Code](https://code.claude.com/docs/en/skills) | `.claude/skills/<name>/SKILL.md` | `.claude/skills/<name>/SKILL.md` |

These paths come from the linked vendor documentation. They still need native discovery tests. Treat the shared target as one write and report both consumers. Never promise per-agent isolation in that directory. Check known same-name alternatives such as `.agent/skills`, `.claude/commands/<name>.md` and user overrides. Flag possible shadowing when effective discovery cannot be established. Leave existing forwarders and personal files alone.

## The release owns the full method

Keep the [two source skills](../../skills) as the only editable versions. Build a resource tree under `ux_recast/skill_data/` from an explicit allowlist in the build step. Include the inputs and build logic in the source distribution. Build from both the source distribution and checkout to detect missing assets. Read installed files through `importlib.resources`. No link back to a clone, mutable package directory or network is required.

| Include | How to prove it works away from the source tree |
| --- | --- |
| Both instructions, Explore Interactions metadata, examples and tools pages | Resolve the sibling skill and both reference pages from the installed release. Keep names, descriptions, optional use and review limits consistent with source. |
| [Playbook](../playbook-improve-ux.md), [redesign references](../REFERENCES.md#redesign-method-references), [brief](../../templates/brief.md), [flows](../../templates/flows.md) and [comparison template](../../templates/comparison.example.json) | Read the brief and flow instructions and load the comparison example. Render required internal links as installed resource requests. Label optional source history and worked examples as online references. |
| [Coverage script](../../skills/explore-interactions/scripts/coverage_sketch.py), [HTML asset](../../skills/explore-interactions/assets/coverage.html) and [reference reader](../../skills/explore-interactions/scripts/design_reference.py) | Run a tiny offline coverage case to a new file and read a local input. Use the existing viewer template in `ux_recast.records` for `compare`. |
| Resource manifest | Record schema, package version, each logical path and its byte count and SHA-256. Reject missing, duplicate, case-colliding or escaping entries. Exclude project records, caches, provider data, credentials and third-party toolchains. |

The pin is `VERSION@sha256:HEX`. Use the installed distribution version and the full SHA-256 of the canonical resource manifest, including the stub format revision. Use sorted keys, sorted paths, UTF-8, compact JSON and no trailing newline. Hash the exact packaged bytes. Normalize first-party text to LF at build time for reproducible Windows and Unix releases. The manifest excludes its own digest. The pin detects drift, including different content under the same version. Install from a trusted artifact independently of this check.

### How a stub works

Generate a short, static file like this for each skill. Substitute the release pin and the canonical discovery description at build or sync time. No shell interpolation, local executable paths or automatic tool grants.

```markdown
---
name: explore-interactions
description: <discovery description from this release>
---

Keep the target project as the working directory. Read and follow the output of
`ux-recast skills read explore-interactions --pin VERSION@sha256:HEX`.
If the command is missing or the pin differs, report that exact problem and stop
loading this skill. Keep the user's task and arguments intact.
```

- `skills read NAME --pin PIN` checks the installed version and resource integrity before printing instructions. Support exact resource IDs such as `explore-interactions/references/examples.md` and `templates/flows.md`. Reject unknown IDs, path traversal and mismatches before returning content.
- Generate an installed edition of the instructions at build time. Replace checkout-only installation advice, relative reads and `python scripts/...` examples with pinned command forms. Substitute the actual pin at read time to avoid a circular hash. Test every rewritten link and fail the build on a new unresolved dependency. Preserve the original sources for checkout users.
- `skills tool coverage --pin PIN -- cases.json --out study.html` and `skills tool reference --pin PIN -- ...` expose only the two bundled helpers through the installed interpreter. Keep the asset beside the coverage helper, run with the caller's working directory and preserve existing local input, no-overwrite and explicit live-fetch rules. Never accept an arbitrary executable or run these helpers during discovery.

## Sync and recovery

1. Default to the current Git project root. From a nested location require an explicit `--project PATH` naming the intended root. Treat `--scope user` as a separate target subject to the host's permissions. Never write parent workspaces, install a package, edit trust settings, register hooks, enable UX review or import [project lessons](cross-project-checks.md).
2. Plan all paths together. `--dry-run` reports the scope, pin and each `create`, `unchanged`, `update` or `conflict` with a reason. It writes nothing. Keep a deterministic `.ux-recast/skills.lock.json` under the chosen root with format version, pin and relative paths and hashes of managed files. No usernames, timestamps or absolute paths. Use LF text, tolerate Git's CRLF checkout translation for generated Markdown only.
3. Only create absent targets or update previously managed, unchanged files. Derive destinations from the two supported skill names and scope, never from paths supplied by a lock file. Verify the record, generated format and file hashes. A handwritten file at a target, unexpected content in its folder, a corrupt record, a changed managed file or a same-name legacy command is a conflict. Abort the entire plan without adopting or overwriting anything. Leave unrelated skills alone. A prior checkout forwarder stays usable until its owner chooses a migration. Do not follow links, junctions or path aliases out of scope.
4. A changed pin requires explicit `skills sync --update` after the chosen package is installed. Stage changes beside their destinations, lock the operation, recheck paths and bytes before replacing, and commit the ownership record last. A concurrent edit stops the write. Keep enough prior state for recovery. Restore only files still matching the interrupted operation. If recovery cannot safely complete, report the exact paths and retain the recovery record.
5. To roll back a release, restore the previous trusted wheel and resync with `--update`. Do not silently change the runtime to match a project. Different project pins on one machine require matching isolated runtimes. A project can version the four stubs and lock together. Its teammates still need the corresponding package.

## What doctor can establish

`ux-recast doctor` uses the same scope and target resolution, reads only and works offline. Its JSON report includes `scope`, `installed_version`, `bundle_digest`, `checks` and `clients`. Each check carries a stable code, status, relative target and suggested correction. Never include file contents, private paths or environment dumps.

| Observation | Report and next action |
| --- | --- |
| Resources complete, pin matches, both skills resolve and generated files are intact | Report `files_ok` per destination and `discovery: unverified` per client until independently exercised. |
| Wrong version, missing asset, missing stub or changed file | Report `pin_mismatch`, `bundle_invalid`, `missing` or `modified`. Identify which release or file needs attention. |
| Duplicate name, unreadable target or interrupted sync | Report `shadow_risk`, `unreadable` or `recovery_needed`. No automatic repair. |
| A client or optional browser tool is absent | Report the untested capability separately. No prerequisite for reading a skill. If the CLI itself is unavailable, the calling agent must report that directly. |

For both verbs, exit 0 means the requested file checks or plan succeeded, 1 means actionable drift or conflict, and 2 means invalid invocation or an incomplete inspection. A clean report alone cannot establish that a running client picked the intended skill.

## Delivery and verification

1. **Package first.** Extend [the installed-wheel probe](../../tests/test_package_data.py) for every required resource and installed command. Assert the existing comparison viewer is usable. Require a successful build and install in the release check. A skipped build supplies no proof. Use a clean working directory, no source checkout on the import path, no editable install and no connection to local design data.
2. **Exercise sync and doctor together.** On Windows, macOS and Linux use fresh repositories and isolated user roots. Cover paths with spaces and Unicode, repeat sync, a moved repository, missing asset, stale pin, modified stub, legacy shortcut, user override, path escape, interrupted write, update and rollback. Assert unchanged bytes outside the plan, no project data in the wheel and no writes by doctor.
3. **Prove native use.** Start on Windows and macOS with a fresh repository and no UX Recast checkout. Repeat on Linux. In each available local client invoke both names from a fresh session. Have it retrieve the shipped flow template, follow the sibling link and produce an offline coverage result in the target project. Change the installed version and verify the old pin stops loading. Record OS, client version, pin, resolved resource hashes, observed outputs and any unavailable combinations separately. A copied file or simulated client cannot close this test.

Ship the first bundle independently of any promoted checks. This keeps the install usable while the two-project experiment is still gathering evidence.
