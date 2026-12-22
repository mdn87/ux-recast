# ux-recast

Design review, refinement, and reusable design knowledge for coding agents.

This is the repository seed for the concept-to-plan handoff. The working name selected in the conversation is `ux-recast`.

## Explore an interaction

When people have to remember two states or mentally reconstruct a change, use [Explore Interactions](skills/explore-interactions/SKILL.md) on one task. It works by itself or during stage 2 of an `improve-ux` redesign. Give the agent the skill path or put the complete `skills/explore-interactions` folder in a project's skill directory. No external service is required.

> Use $explore-interactions to help a dispatcher spot the first missed connection after a delay. Compare against a clear timetable. Show how we could tell whether a new control helps.

Try the [three worked experiments](docs/evidence/interaction-experiments.md) to build an offline comparison from archived screenshots, compare a scheduling preview with a table or search design guidance by task failure.

## Portable skills and cross-project checks

- **Install both skills without a checkout:** Run `ux-recast skills sync --scope user` (or `--scope project` at a Git repo root) to copy self-contained `improve-ux` and `explore-interactions` skills into Codex, Antigravity and Claude Code, `ux-recast doctor --json` to verify files and check for shadowing, and `ux-recast skills tool <coverage|reference> -- ...` to run the bundled helpers from any working directory. See [skills-sync.md](docs/plans/skills-sync.md).
- **Cross-project behavioral checks:** Validate closed `check@1` definitions with `ux-recast validate check FILE`, match active checks by role with `ux-recast lessons match --roles list,item,detail,return`, and run two-project trial/qualification with `ux-recast lessons trial` and `ux-recast lessons qualify` (backed by `ux_recast.evidence.focus_probe` and `evidence_archive.record_check`). See [cross-project-checks.md](docs/plans/cross-project-checks.md) and the [Dias Phase A focus spike](docs/evidence/dias-phase-a-focus-spike-2026-12-17.md).

## Next round (proposed)

- **Visual art direction with image models (`#8`):** Roundtable-revised proposal for companion skill `explore-visuals` (Stages 3A–3C): 5-frame pre-selection funnel with unanchored creative directions, frozen signature-moves translation table, two-pass blind usability + paired-crop fidelity evaluation, out-of-repo raw render storage, and a controlled Image-first vs Code-first Phase A pilot on Renewed before any CLI/skill additions. See [explore-visuals.md](docs/plans/explore-visuals.md).
- **Universal app support (`#9`):** Roundtable-settled plan to extend `ux-recast` across `web`, `desktop`, `mobile`, `tui`, `cli`, and `custom` surfaces while keeping core stdlib-only: `ux_context` on tasks, `comparison@3`, workspace-hashed `transcripts`, stdlib `ux-recast capture cli`, structural walkthrough isolation, `source-literal` + hardened `trace.sensitivity` + explicit `--driver command` measurers, replay-verified non-web `#6` focus checks, a Phase 0 compatibility gate, and an honest `surface × capability` matrix. See [all-apps-support.md](docs/plans/all-apps-support.md) and the [roundtable record](docs/evidence/all-apps-roundtable-2026-12-22.md).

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
