# What UX Recast can reuse today

Inspected 2026-12-17 at UX Recast `12f11e0`. This is the baseline for the proposed [cross-project checks](../plans/cross-project-checks.md) and [skill installation](../plans/skills-sync.md). The inspection used repository files, archived evidence and agent documentation. It did not run a new browser journey or install a skill.

## A verified outcome can still be unsuitable for sharing

The [contact form run](fixture-cycle-002/README.md) gives us a useful negative test for admission.

| Record | Observation | Consequence |
| --- | --- | --- |
| [Outcome](fixture-cycle-002/ux-recast/decisions.jsonl) `44a31b5f6ff3` | The driver recorded `verified` and seven passing tests after the repair. The outcome has no comparison ID. | A reader can find a candidate. It cannot infer a decision by proximity in time. |
| [Comparison](fixture-cycle-002/ux-recast/comparisons.jsonl) `3a558aa1c2bf` | The fixture driver chose `accept` and explains that the fixture has no product owner. | Treat this as a demonstration of the recording process. |
| [Lesson](fixture-cycle-002/ux-recast/lessons/project/L-d8a44a04.md) `L-d8a44a04` | The candidate links the outcome, screenshots and diff, prescribes a remedy and has no second supporter. [Promotion was refused](fixture-cycle-002/ux-recast/lessons/log.jsonl). | Keep that record intact. A portable test could ask whether unrelated entries survive a rejected submission. It cannot borrow the form's layout or prescribe where errors go. |

I compared the SHA-256 of each of the 14 files in the [exported manifest](fixture-cycle-002/ux-recast/evidence/9da027be4b4b/manifest.json) with its recorded digest, using both working files and committed bytes. Ten matched in each case. The four exceptions were `packet.json`, `receipt.json`, `cited/evidence/repair.diff` and `cited/evidence/after-tests.txt`. The [export notes](fixture-cycle-002/README.md) explain the sanitization and the earlier check in the original clone. This is expected. Keep the export as a test of refusal and verify support against the originating archive.

[Decision logging](../../src/ux_recast/records/decisions.py) requires a kind and summary. [Lesson support](../../src/ux_recast/records/lessons.py) checks that the cited outcome exists and derives the Git identity. Promotion uses the identities recorded in the lesson, permits a logged explicit instruction, and writes the full Markdown to the shared directory. None of those operations tests a new project's interface.

## A real return path in Dias

At Dias `24fca66`, `e2e/mimo-ux-remediation.spec.ts` exercises Trails → Board → Trails. It checks the active view, a visible heading and absence of layout writes. `e2e/trails.spec.ts` exercises search. In `Trails.tsx` search highlights matches, while the handoff filter changes the list. The rendered rows expose a stable objective key and the selected button exposes its pressed state.

These are enough to propose a test with a real filter, two similar rows and an insertion while the board is open. The existing assertions do not establish which row has keyboard focus on return. There was no `.ux-recast/decisions.jsonl` at the Dias project root during inspection. This is a possible pilot with no recorded support for the proposed check. Keep the selectors, synthetic data and any product decision in Dias.

I checked the [two synthetic traces](../plans/cross-project-checks.md) independently by comparing the focused key with the opened key and then comparing their list positions. The identity check produced pass then fail as required. The old-position check reversed the answers. Always passing and always failing also missed the required pair. This verifies the example's logic only. The project-specific focus observation remains untested.

## What an installed skill would need

The [package configuration](../../pyproject.toml) includes rubric, schema, record and documentation resources. Its package-data list omits both skill trees. The [wheel test](../../tests/test_package_data.py) probes a separate installation, but its expected list includes neither skill and omits the comparison viewer template.

- [Improve UX](../../skills/improve-ux/SKILL.md) assumes checkout paths for the playbook, reference register, three templates and [Explore Interactions](../../skills/explore-interactions/SKILL.md). The playbook itself links to a worked example and a design plan.
- Explore Interactions has seven files including metadata, two reference pages, two Python helpers and an HTML asset. The [coverage helper](../../skills/explore-interactions/scripts/coverage_sketch.py) opens the asset relative to its own file. A single packaged instruction file would leave that example broken.
- Existing workspace forwarders use a repository-relative skill link and a same-name Claude command. Use synthetic copies of both patterns as collision tests. Their presence is no evidence of ownership by a future installer.
