# Three interaction experiments

These are design trials. Browser checks verify behavior. They leave the question of what people understand or prefer open.

## Can a reviewer compare a recovery path without running either build?

From the repository root with UX Recast installed, use new output paths for each command.

```sh
ux-recast compare docs/evidence/fixture-cycle-002/comparison.json --moments docs/evidence/contact-recovery.moments.json --out comparison.html
python skills/explore-interactions/scripts/coverage_sketch.py fixtures/shift-coverage/cases.json --out coverage.html
```

Open `comparison.html` offline. The [archived support form](fixture-cycle-002/comparison.json) cleared every field after an invalid email. The repair kept the two valid entries. The baseline test stopped at the failed assertion, so the later confirmation has no baseline measurement. Re-entering the valid fields, in contrast, was a step the repair eliminated.

The viewer reads comparison versions 1 and 2. It shows the recorded decision, observations, judgements, checks and limitations. It works without pictures. [The optional moments file](contact-recovery.moments.json) pairs evidence by what the person is trying to do. No step IDs, selector replay or matching screen counts are needed. Each row has a label and at least one of `before` and `after`. Each side can include a note, focus target, vertical scroll offset in CSS pixels and a local PNG or JPEG image. Keep each image under 8 MiB and inside the moments directory or a subdirectory. Only include material safe for the report audience. An `absent` explanation stands alone. Leave a missing observation out.

**Keep the viewer.** It puts the lost work and its repair side by side. Supply screenshot paths relative to the moments file. The report still needs a reviewer to judge ease of use. The archived decision was made by a fixture driver. The viewer never records a new decision.

## Is an interactive preview worth keeping?

Open `coverage.html`. The [two synthetic rosters](../../fixtures/shift-coverage/cases.json) extend a prior scheduling exercise. They are practice examples. At 11:30 Mina's break would leave Alex and Cleo covering three positions. Dev starts at noon. At 11:00 those same two people meet the requirement. The table gives every outcome in one place. The preview shows who remains as the time changes. The preview reads its results from the rendered table to avoid different arithmetic.

**Keep the table as the default explanation until tested.** For a second case, ask someone which break works for Eli and how they know. At 9:30 two people remain, at 10:00 one remains, and the requirement at 10:30 is unknown. Compare the two modes separately and use a different unseen roster if the person already knows this answer. A change in correct decisions or effort would justify the interactive version. See the [sketch format](../../skills/explore-interactions/references/examples.md).

With the optional Playwright extra and Chromium installed, `python scripts/check_interactions.py` checks both files at 320, 375, 768, 1024 and 1440 CSS pixels. It exercises keyboard and simulated touch input, case changes, reset, missing requirements, static fallback and report expansion. It checks for external requests and browser errors.

## Which guidance changes a decision?

The [reference reader](../../skills/explore-interactions/references/tools.md) searched 4,326 rows in 35 CSVs from the [pinned MIT-licensed UI UX Pro Max data](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill/tree/713eef51b04efc98d6fa565323b495f7c9c89fd4/src/ui-ux-pro-max/data). The digest of the local collection was `999e440a74227cadf90a4db2b101f409f455b2f934beda02875790a76f7fd1b9`. No provider code ran. From the repository root, set `DATA` to that data directory and try the following commands.

```sh
python skills/explore-interactions/scripts/design_reference.py guidance "how to show the difference between a threshold breach and a ranking" --library "$DATA" --domain charts
python skills/explore-interactions/scripts/design_reference.py guidance F1 --finding docs/evidence/fixture-cycle-002/findings.json --library "$DATA" --domain ux-guidelines
```

| Query | Previous first result | New first result, all datasets |
| --- | --- | --- |
| how to show the difference between a threshold breach and a ranking | Error Placement | Performance vs Target |
| draw a time series with an alarm threshold | Focus Appearance | Trend Over Time |
| rank outliers | No match | Distribution / Statistical |
| gesture conflicts | Gesture Conflicts | Gesture Conflicts |

**Keep the domain filter.** The first query with `--domain charts` gives two candidates. A single measure against a fixed goal favors a target display. Comparing sites by magnitude favors sorted categories. For “rank outliers”, the task may be detecting exceptional values or ordering already identified ones. The first match alone cannot tell us which. The contact form finding also returned focus guidance before recovery guidance. Check the evidence and choose accordingly.

These are development examples used while tuning retrieval. They establish reproducible changes on those queries. They cannot estimate accuracy on other projects.
