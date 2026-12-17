# 6. Learn a behavior across projects

**Proposal for review · revised 2026-12-17.** Start with one question. When someone returns to a changing list, does keyboard focus follow the item they opened? Prove that the question actually exposes a real failure and transfers across two unrelated projects before building a general library.

The roundtable proposed sharing the conditions that expose a failure (`opus.10`) and challenging the detector before trusting it (`astra.8`). The [baseline](../evidence/portable-workflow-baseline.md) shows why copying a project lesson could disclose local evidence and carry a design choice into another product. Keep each project's account of what happened. Share only a small closed test definition.

**Scope boundary with qualitative lessons.** This proposal covers *executable behavioral invariants* verified during functional verification (Stage 4). Higher-level design and interaction lessons (for example, showing a pending decision above secondary metadata) cannot be reduced to a closed DOM predicate; those stay in the existing Markdown [lessons](../../src/ux_recast/records/lessons.py) track, and surfacing confirmed qualitative lessons in Stage 2 without visual leakage is a separate follow-on slice.

## How another team would use it

During functional verification, the implementer identifies the roles in the selected journey. The proposed `ux-recast lessons match --roles list,item,detail,return` reads offline from two sources:

1. **Built-in released catalog** bundled in the installed wheel (`ux_recast/checks/v1/`).
2. **Optional local user catalog** (`~/.config/ux-recast/checks/v1/`, or `--catalog PATH`) so a solo operator or team can reuse newly qualified checks across their own repositories immediately without cutting a new `ux-recast` package release for each check—provided every entry still binds strictly to a trusted evaluator already shipped in `ux_recast`.

`lessons match` returns active definitions whose required roles are present, with their digests and source tier (`builtin` or `local`). It never inspects other projects or executes imported code. The implementer picks a relevant check, binds it to the local Playwright test and runs it inside the existing verification budget. No match leaves the task unchanged.

For example, two teams could use different controls to open a record and return to a list. If the check fails, each team sees the step and the item that received focus. Each chooses its own remedy. [Installing the skills](skills-sync.md) neither enrolls a project in testing nor transfers its records.

## What travels

This is the **entire** proposed `check@1` payload. Its format version belongs to the containing directory. Identify a revision by the SHA-256 of UTF-8 JSON with sorted keys, compact separators and no trailing newline. Array order is significant.

```json
{
  "roles": ["list", "item", "detail", "return"],
  "setup": ["filtered", "scrolled", "similar_pair", "insert_before_open_item"],
  "predicate": "focus_returns_to_open_item"
}
```

The expected digest for this example is `b4d0556a3eb2ae619fa0a01b7c522651b3b84d75c379ed81a2615d5c0e1df196`.

Start with exactly this allowed combination in [contracts](../../src/ux_recast/contracts/__init__.py) and a matching closed schema. Reject unknown or duplicate keys, extra roles, arbitrary strings and executable expressions. A portable check has no text slot for advice, URLs, CSS, imagery, product identifiers, examples, selectors or code. Build it from allowed values, never by redacting Markdown. New predicates require a tested trusted evaluator in `ux_recast` and a new catalog entry. Changing the setup creates a different revision and requires fresh evidence.

| Where it lives | What belongs there |
| --- | --- |
| Existing project lesson and `.ux-recast/decisions.jsonl` | Local finding, alternative designs, chosen remedy, limitations, decision, evidence and reasons to keep or drop it. |
| Proposed `.ux-recast/checks/<digest>/` in a participating project | Definition under trial, binding to a named test and fixture (item selector, key attribute and navigation steps), and supporting outcome IDs. Keep private identities and cross-project review notes out of distributed artifacts. |
| Proposed `ux_recast/checks/v1/<digest>.json` (wheel) and optional `~/.config/ux-recast/checks/v1/<digest>.json` (local catalog) | Reviewed closed definition only. The trusted `ux_recast` package supplies both the browser observer and the predicate evaluator. Separate `index.json` tracks active and retired digests. |

## A test that proves both the DOM observer and the predicate

A pure-Python mutation test over synthetic JSON traces proves only that `focused_key == opened_key` works; it **cannot** catch the most realistic Playwright bug—a project test accidentally reading `[aria-pressed="true"]`, `.selected`, or a scroll pixel offset instead of real keyboard focus (`document.activeElement`).

Solve that by splitting ownership cleanly:

1. **Trusted browser focus observer (`ux_recast.evidence.focus_probe`).** Alongside [tap_to_target.py](../../src/ux_recast/evidence/tap_to_target.py) (under the optional `[playwright]` extra), `ux_recast` supplies the browser-side JS evaluation probe. Given only the project's `list_selector`, `item_selector` and `key_attribute`, the probe walks open shadow roots to `document.activeElement`, climbs to the nearest matching `item_selector`, reads `key_attribute` and reports `{ordered_keys, focused_key, active_tag, on_body, scroll_top}`. A project binding supplies selectors, fixture seeding and real user navigation steps; it never supplies custom focus-detection code or test helpers that refocus the row.
2. **Real rendered run (owned by the project's Playwright suite).** Before opting in, confirm that returning focus to the original item is the intended product behavior (a product that intentionally lands on a new top queue item needs a different check):
   - Seed a filtered list long enough to scroll, with similar items carrying distinct stable keys. Scroll down, focus item `B`, open its detail by keyboard and verify which item opened.
   - While away, insert a matching row above `B`. Use the real return control, wait for the list to settle within the project's frozen deadline, then call `focus_probe` **before** any further interaction.
   - Record the filter state, scroll precondition, ordered keys before and after, opened key, return completion and the probe output.
3. **Two-level detector challenge on every run.** Before trusting the product verdict, run both challenges through the exact same probe and predicate code:
   - **Predicate challenge (pure Python, offline):** Run the two minimal trace dicts below through the predicate evaluator.
   - **DOM observer challenge (Playwright inline fixture via `page.set_content`):** Render two minimal HTML lists using the binding's `list_selector`, `item_selector` and `key_attribute` with a **decoy selection state** (`aria-pressed="true"` and `.selected` placed on the *opposite* row from `document.activeElement`):
     - *Identity trace:* rows `X A B C`, decoy `aria-pressed="true"` on `A`, real `.focus()` on `B` → probe must read `B` and predicate must return **Pass**.
     - *Index-1 trace:* rows `X A B C`, decoy `aria-pressed="true"` on `B`, real `.focus()` on `A` → probe must read `A` and predicate must return **Fail**.

| Test trace | Before | Opened | After insertion | Decoy `aria-pressed` | Real `.focus()` | Required result |
| --- | --- | --- | --- | --- | --- | --- |
| Identity follows the item | A B C | B | X A B C | A | B | Pass |
| Position stays at index 1 | A B C | B | X A B C | B | A | Fail |

Only that ordered pair (`Pass`, then `Fail`) qualifies the detector. Flagging both, missing both, reversing results (which catches reading `aria-pressed` instead of focus) or failing to execute either demotes the run to `advisory`. Synthetic challenge traces qualify the detector only and never supply product evidence.

| Result | When to record it | How to use it |
| --- | --- | --- |
| `not_applicable` | The roles, required setup or task expectation cannot be bound. | Log the missing condition. Exclude from passes. |
| `advisory` | Either the predicate challenge or the DOM decoy challenge missed its required pair. | Retain diagnostics. Suppress the product verdict. |
| `inconclusive` | A fixture or observer broke, data went stale, the item vanished, its index did not shift or the trace is incomplete. | Report the failed precondition or observation. Repair the test before relying on it. |
| `fail` | Setup proven and return complete, but real keyboard focus landed elsewhere (including `on_body: true`). | Cite the actual task step, expected key and observed focus locally. |
| `pass` | Setup proven, both challenges passed and real keyboard focus owner matches the opened item. | Count this execution only. A pass says nothing about visual quality or human comprehension. |

If the application drops the filter on return, record that observed change separately. Do not present an interrupted setup as proof that focus survived. Distinguish `on_body: true` from a missing measurement.

## How an outcome becomes reusable

Reuse [decisions.py](../../src/ux_recast/records/decisions.py) and extend [evidence_archive.py](../../src/ux_recast/records/evidence_archive.py) and [lessons.py](../../src/ux_recast/records/lessons.py) where their current contracts are too narrow. Trial and qualification are explicit operations; neither runs automatically at startup, during sync or in an unrelated project.

### Required extensions to existing `ux_recast` modules

1. **Packetless check archiving (`evidence_archive.record_check`).** Existing `evidence_archive.record()` requires an active `.ux-review/packets/.../packet.json` and raises `ValueError: no packet to archive` without one. Because standalone verification trials run with automatic review off and no review pass, add `evidence_archive.record_check(project, check_run_id, record, cited=...)`: it writes a write-once archive under `.ux-recast/evidence/checks/<check_run_id>/` with `manifest.json` (`schema: "ux-recast/check-archive@1"`, recording exact SHA-256 digests for the trace, binding snapshot and test output) and appends the `kind: outcome` record to `.ux-recast/decisions.jsonl`. When a check *does* run inside a full UX review cycle, keep using `evidence_archive.record()` unchanged.
2. **Strict Git project identity (`lessons.verified_identity`).** Existing `lessons.identity()` returns `<normalized_origin>#<first_root>` without checking for shallow clones or shared roots across different remotes (two remotes for the same repository currently produce different identity strings). Add `lessons.verified_identity(project)` for `lessons qualify` (keeping `lessons.identity()` backward-compatible for existing tests):
   - Refuse if `git rev-parse --is-shallow-repository` returns `true` or fails.
   - Return `{origin, roots}` where `roots` is the sorted tuple of all commits from `git rev-list --max-parents=0 HEAD`.
   - Refuse qualification as independent projects if the two repositories share the same normalized `origin` **or** share any commit hash in `roots` (blocking copies, mirrors, forks and dual remotes of the same repository).

### Five-step qualification lifecycle

1. **Select and try.** `lessons trial --project P --outcome ID --check FILE` validates a specific local outcome and a proposed `check@1` definition. A summary, score or accepted mockup alone cannot supply the outcome. Trial emits the validated three fields for a chosen second project to test before promotion; it grants no shared status. A project with no prior outcome can run the same definition locally first.
2. **Record each independent run.** Bind locally and run both detector challenges and the rendered task. Archive via `evidence_archive.record_check` (standalone) or `evidence_archive.record` (inside a review cycle) with `kind: outcome`, summary, cycle/test result and a `check` object holding `digest`, `binding_sha256`, `build`, `challenge` (both `predicate` and `dom_observer` challenge results), `result`, `reason` and project-relative `trace` reference. Link any earlier failure by outcome ID. Never rewrite old `decisions.jsonl` rows.
3. **Confirm support.** `lessons qualify --project P --outcome ID --from Q --support ID2` reads only named evidence under the two authorized roots. It verifies independence via `lessons.verified_identity`, confirms unique outcome IDs, checks manifest hashes, binding revision and build, and replays the predicate challenge and recorded trace. Require `result: verified` and `check.result: pass` in both projects for this digest, **plus** at least one project linking an earlier real rendered failure and a verified rerun under the same conditions (so two already-working apps cannot qualify an unproved detector; synthetic challenges cannot stand in for that failure). Keep refusal reasons locally.
4. **Respect product decisions.** Follow explicit comparison or decision links only. A pending, conflicting, rejected, superseded or local-only decision prevents sharing. A positive product decision alone cannot fill a missing trace. [D-09](../decisions/0009-a-reviewer-score-is-a-signal-field-acceptance-is.md) still allows observed outcomes without a separate owner vote. A logged instruction to promote Markdown cannot manufacture measured support. Report any contradictory evidence before recommending promotion.
5. **Promote deliberately.** Qualification writes a local review record linking both verified identities, outcome IDs and the digest. After reviewing the exact portable bytes, add the closed definition either to the local user catalog (`~/.config/ux-recast/checks/v1/` for immediate cross-repo reuse on this machine) or to `ux_recast/checks/v1/` through an ordinary UX Recast release. Never write into a running installation's site-packages. On contradiction, suspend the digest in `index.json`, retain historical evidence and record the reason locally; a superseding revision qualifies afresh.

This extends [S2.4 and S8.3](implementation-slices.md). Existing `lessons promote` remains separate for Markdown lessons and is never invoked by this path.

## Two-phase pilot: prove the signal before building the qualification CLI

Do not build `lessons match/trial/qualify`, `record_check` or `verified_identity` until Phase A proves the Dias journey actually needs and benefits from this check.

- **Phase A — Zero-CLI Dias spike (first).** Add one isolated Playwright test in Dias exercising `Trails → Board → Trails` with the handoff filter, similar objectives and a simulated feed insertion that shifts row order. Confirm two facts first: (1) whether Dias *intends* keyboard focus to return to the opened objective, and (2) whether Dias currently fails focus restoration while existing view/heading/layout checks pass. Keep all selectors and fixtures inside Dias. If Dias already preserves focus or intentionally focuses a different target, stop and pick a real recurring failure instead.
- **Phase B — Plumbing, second repo and method comparison (only if Phase A confirms a real failure).**
  1. Implement `ux_recast.evidence.focus_probe` (with the decoy `aria-pressed` DOM challenge), `evidence_archive.record_check`, `lessons.verified_identity` and `lessons match/trial/qualify`.
  2. Transfer the unchanged digest (`b4d0556a...`) to one unrelated repository selected under B-08 (not a second Dias view and not the contact-form fixture). Verify fail-closed rejection on any leaked local value and record binding time and unbindable cases.
  3. Freeze a previously unseen return journey, criteria and build before comparing existing verification with verification plus the check. Predict which missed wrong-row return will be caught, include a correct return as control and record the outcome, false alarms, retries, time and limitations in a [`method` comparison](../../src/ux_recast/records/comparisons.py). If it duplicates existing tests or creates false findings, keep the baseline or keep the check local.

Run within functional verification for the selected task. Preserve the [walkthrough](../playbook-improve-ux.md) boundary: the evaluator sees only the normal task and visible journey, never the lesson, predicted failure or challenge traces. Count confirmed findings inside the existing five-finding limit and one repair batch. Leave automatic review off. No additional service, model call or review pass is needed.
