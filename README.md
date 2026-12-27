# ux-recast

Design review, refinement, and reusable design knowledge for coding agents.

This is the repository seed for the concept-to-plan handoff. The working name selected in the conversation is `ux-recast`.

## Explore an interaction

When people have to remember two states or mentally reconstruct a change, use [Explore Interactions](skills/explore-interactions/SKILL.md) on one task. It works by itself or during stage 2 of an `improve-ux` redesign. Give the agent the skill path or put the complete `skills/explore-interactions` folder in a project's skill directory. No external service is required.

> Use $explore-interactions to help a dispatcher spot the first missed connection after a delay. Compare against a clear timetable. Show how we could tell whether a new control helps.

Try the [three worked experiments](docs/evidence/interaction-experiments.md) to build an offline comparison from archived screenshots, compare a scheduling preview with a table or search design guidance by task failure.

## UI toolkit

Open the offline gallery to compare 30 pairs of working web examples, including linked queue filtering, guided specimen inspection, tree navigation and responsive board ordering. The canvas and preview pairs each include a second exercise. Four worked guides and two cautions cover writing, casing, recognition, borders, pointers and glass effects. The [scenario catalog](skills/explore-interactions/references/scenarios.json) lists the original examples and the 32 source skills that informed earlier entries.

```sh
ux-recast toolkit gallery --view scenarios --out toolkit.html
ux-recast toolkit suggest "inspect dependencies" --gallery toolkit.html
ux-recast toolkit search "people keep tapping Export twice" --view scenarios
ux-recast toolkit show button-to-progress --view scenarios
ux-recast toolkit export button-to-progress --view scenarios --out export-pair
ux-recast toolkit verify --in export-pair
```

Open `toolkit.html` locally or use a suggestion’s direct links to the exact exercise. Suggestions include a simpler baseline, what the change could improve, when to skip it and an observable check. Autowork comparison is opt-in. Start with Plain, try Step and switch to Enhanced at the same point. The examples simulate operations on synthetic data. Commands without `--view scenarios` still offer the original ten patterns and single-file export. See [using and extending the toolkit](docs/ui-toolkit.md).

## Portable skills and cross-project checks

- **Install both skills without a checkout:** Run `ux-recast skills sync --scope user` (or `--scope project` at a Git repo root) to copy self-contained `improve-ux` and `explore-interactions` skills into Codex, Antigravity and Claude Code, `ux-recast doctor --json` to verify files and check for shadowing, and `ux-recast skills tool <coverage|reference> -- ...` to run the bundled helpers from any working directory. See [skills-sync.md](docs/plans/skills-sync.md).
- **Cross-project behavioral checks:** Validate closed `check@1` definitions with `ux-recast validate check FILE`, match active checks by role with `ux-recast lessons match --roles list,item,detail,return`, and run two-project trial/qualification with `ux-recast lessons trial` and `ux-recast lessons qualify` (backed by `ux_recast.evidence.focus_probe` and `evidence_archive.record_check`). See [cross-project-checks.md](docs/plans/cross-project-checks.md) and the [Dias Phase A focus spike](docs/evidence/dias-phase-a-focus-spike-2026-12-17.md).

## Multi-surface coverage (`#9`)

`ux-recast` core stays Python 3.11+ standard-library only ([D-02](docs/decisions/0002-python-3-11-standard-library-core-optional-extra.md)) and supports tasks across `web`, `desktop`, `mobile`, `tui`, `cli`, and `custom` surfaces via `task.json` `ux_context`, `ux-recast/comparison@3`, workspace-hashed `transcripts`, stdlib `ux-recast capture cli`, `source-literal` + `--driver command` (`measurement@2`) with hardened `trace.sensitivity`, and archived 3-trial raw replay for non-web `#6` focus checks. See [all-apps-support.md](docs/plans/all-apps-support.md) and [surfaces.md](skills/improve-ux/references/surfaces.md).

Current verified coverage (statuses: `verified-pilot`, `verified-fixture`, `contract-only`, `not-applicable`):

| Surface | Method / walkthrough | Capture | Compare (`--moments`) | Docs trace (`source-literal` / `measure`) | `#6` focus checks | Tap-to-target |
| --- | --- | --- | --- | --- | --- | --- |
| `web` | `verified-pilot` | `verified-pilot` | `verified-pilot` | `verified-pilot` | `verified-fixture` | `verified-fixture` |
| `cli` | `verified-pilot` ([P1](docs/evidence/cli-dogfood-2026-12-22.md)) | `verified-pilot` (`capture cli`) | `verified-pilot` ([P1](docs/evidence/cli-dogfood-2026-12-22.md)) | `not-applicable` | `not-applicable` | `not-applicable` |
| `tui` | `verified-pilot` ([P3](docs/evidence/tui-pilot-2026-12-22.md)) | `verified-pilot` ([P3](docs/evidence/tui-pilot-2026-12-22.md) `tmux`) | `verified-pilot` ([P3](docs/evidence/tui-pilot-2026-12-22.md) `cursor`/`marks`) | `verified-fixture` (`cells`/`cols`/`rows`) | `verified-fixture` (3-trial replay) | `not-applicable` |
| `desktop` | `verified-pilot` ([P2 Teallach](docs/evidence/teallach-pilot-2026-12-22.md), [P2b native](docs/evidence/desktop-native-capture-pilot-2026-12-22.md)) | `verified-pilot` ([P2b](docs/evidence/desktop-native-capture-pilot-2026-12-22.md) `remotedesk` + UIA) | `verified-pilot` ([P2](docs/evidence/teallach-pilot-2026-12-22.md), [P2b](docs/evidence/desktop-native-capture-pilot-2026-12-22.md)) | `verified-pilot` ([P2 Teallach](docs/evidence/teallach-pilot-2026-12-22.md)) | `contract-only` | `not-applicable` |
| `mobile` | `contract-only` (deferred v1 per H2) | `contract-only` (recipes) | `contract-only` | `verified-fixture` (`pt`/`dp`/`sp`) | `contract-only` | `not-applicable` |
| `custom` | `contract-only` | `contract-only` | `contract-only` | `contract-only` | `contract-only` | `not-applicable` |

Remaining gaps before claiming universal pilot coverage: `desktop` `#6` focus observer checks (`contract-only`), `custom` surface pilot (`contract-only`), and any future **mobile** simulator/device pilot (explicitly deferred to `contract-only` for v1 per H2).

## Next round (proposed)

- **Visual art direction with image models (`#8`):** Roundtable-revised proposal for companion skill `explore-visuals` (Stages 3A–3C): 5-frame pre-selection funnel with unanchored creative directions, frozen signature-moves translation table, two-pass blind usability + paired-crop fidelity evaluation, out-of-repo raw render storage, and a controlled Image-first vs Code-first Phase A pilot on Renewed before any CLI/skill additions. See [explore-visuals.md](docs/plans/explore-visuals.md).

## Start here

1. Read [AGENTS.md](AGENTS.md).
2. Read [the complete concept record](docs/CONCEPT.md), including the optional style-guide and component-specification addition.
3. Give the planning agent [KICKOFF.md](KICKOFF.md).
4. Use the [reference register](docs/REFERENCES.md) to locate the projects discussed in the concept.
5. The planning pass of 2026-11-02 produced [the initial implementation plan](docs/plans/initial-implementation-plan.md), [concept traceability](docs/plans/concept-traceability.md), [the reuse and license map](docs/plans/reuse-and-license-map.md), and [implementation slices](docs/plans/implementation-slices.md). Implementation is not yet authorized.
6. To improve or redesign a project's UX with the package, follow [the improve-UX playbook](docs/playbook-improve-ux.md) (the redesign-first method, [D-21](docs/decisions/0021-redesign-first-method-adopted.md)); [`skills/improve-ux`](skills/improve-ux/SKILL.md) packages it as an agent skill and `templates/` holds the brief, flows and comparison templates.

The concept preserves the earlier recommendations and naming discussions in full. Earlier proposed names remain in that historical record; `ux-recast` is the current working name. The concept is not an implementation plan.

## Seed contents

| File | Purpose |
| --- | --- |
| `AGENTS.md` | Instructions for preserving the concept and conducting the initial planning work. |
| `docs/CONCEPT.md` | Unabridged user requests and substantive assistant proposals from the conversation, followed by the new optional documentation capability. |
| `KICKOFF.md` | Complete prompt for the agent that will inspect the existing functionality and build a plan. |
| `docs/REFERENCES.md` | Source links and their roles as already discussed. |
| `docs/playbook-improve-ux.md`, `docs/plans/redesign-first.md` | The redesign-first method and its working commands (D-21). |
| `skills/improve-ux/SKILL.md`, `templates/` | The method as an agent skill; brief, flows and comparison templates. |
| `docs/references/dimensional-drawing-assessment.md` | Inspection evidence for the newly supplied drawing repository. |
| `docs/references/dimensional-drawing-reference.png` | The user's visual reference supplied with the style-guide request. |

## Repository initialization

Extract this directory as the new repository root. The planning agent should use the current name and existing GitHub authorization when creating or connecting a remote. The conversation previously proposed the personal `mdn87` account; no remote URL is asserted by this seed.

ux-recast is licensed under [Apache-2.0](LICENSE); see [NOTICE](NOTICE). The references retain their own licenses. This seed does not vendor their source code or install their skills.
