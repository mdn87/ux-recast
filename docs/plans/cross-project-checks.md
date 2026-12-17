# 6. Learn a behavior across projects

**Proposal for review · 2026-12-17.** Start with one question. When someone returns to a changing list, does keyboard focus follow the item they opened? Prove that the question transfers before building a general library.

The roundtable proposed sharing the conditions that expose a failure (opus.10) and challenging the detector before trusting it (astra.8). The [baseline](../evidence/portable-workflow-baseline.md) shows why copying a project lesson could disclose local evidence and carry a design choice into another product. Keep each project's account of what happened. Share only a small test definition.

## How another team would use it

During functional verification, the implementer identifies the roles in the selected journey. The proposed `ux-recast lessons match --roles list,item,detail,return` reads the installed catalog offline. It returns active definitions whose required roles are present, with their digests. It never inspects other projects. The implementer picks a relevant check, maps it to the local test and runs it inside the existing verification budget. No match leaves the task unchanged.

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

Start with exactly this allowed combination in [contracts](../../src/ux_recast/contracts/__init__.py) and a matching closed schema. Reject unknown or duplicate keys, extra roles, arbitrary strings and executable expressions. A portable check has no text slot for advice, URLs, CSS, imagery, product identifiers, examples, selectors or code. Build it from allowed values, never by redacting Markdown. New predicates need a tested evaluator and a new catalog entry. Changing the setup creates a different revision and requires fresh evidence.

| Where it lives | What belongs there |
| --- | --- |
| Existing project lesson and `.ux-recast/decisions.jsonl` | Local finding, alternative designs, chosen remedy, limitations, decision, evidence and reasons to keep or drop it. |
| Proposed `.ux-recast/checks/<digest>/` in a participating project | Definition under trial, binding to a named test and fixture, mapping of roles to local observations, and supporting outcome IDs. Keep private identities and any cross-project review notes out of distributed artifacts. |
| Proposed `ux_recast/checks/v1/<digest>.json` in a released wheel | Reviewed definition only. The trusted implementation supplies the detector. Use a versioned index of active and retired digests, separate from the definitions. |

## A test that can tell right from wrong

The project owns the browser test, usually in its existing Playwright suite. A binding names the fixture, the four local controls or surfaces, a stable item key, the keyboard route and the observable end of loading. It never runs a command supplied by an imported definition. Before opting in, confirm that returning to the original item is part of the task. A product that intentionally returns to a new queue needs a different test.

1. Seed a filtered list long enough to scroll. Include similar items with distinct stable keys. Scroll down, focus item `B`, open its detail by keyboard and verify which item opened.
2. While away, insert a matching row above `B`. Use the real return control, wait for the list to settle within the project's frozen deadline, then observe focus **before** another interaction. No test helper may refocus the row.
3. Record the filter, scroll precondition, ordered keys before and after, opened key, return completion and the row owning the active element. The local test derives that key from the focused element's row. The selected state, heading, URL and old pixel offset cannot substitute for it. Key aliases below are synthetic.

Run both traces through the same local observation mapping and predicate used on the real page before relying on the check. These minimal rows show the portion of the list around the insertion. Both traces satisfy all setup conditions.

| Test trace | Before | Opened | After insertion | Focus on return | Required result |
| --- | --- | --- | --- | --- | --- |
| Identity follows the item | A B C | B | X A B C | B | Pass |
| Position stays at index 1 | A B C | B | X A B C | A | Fail |

Only that ordered pair qualifies the detector. Flagging both, missing both, reversing the results or failing to execute either makes it `advisory`. Challenge it again on each run. The synthetic results qualify the detector only. They never supply product evidence.

| Result | When to record it | How to use it |
| --- | --- | --- |
| `not_applicable` | The roles, required setup or task expectation cannot be bound. | Log the missing condition. Exclude from passes. |
| `advisory` | The detector missed its challenge. | Retain diagnostics. Suppress the product verdict. |
| `inconclusive` | A promised fixture or observer broke, data went stale, the item vanished, its index did not change or the trace is incomplete. | Report the failed precondition or observation. Repair the test before relying on it. |
| `fail` | Setup proven and return complete, but focus landed elsewhere, including an observed absence of row focus. | Cite the actual task step, expected key and observed focus locally. |
| `pass` | Setup proven and the keyboard focus owner matches the opened item. | Count this execution only. A pass says nothing about visual quality or human comprehension. |

If the application drops the filter, record that observed change separately. Do not present an interrupted setup as proof that focus survived. Distinguish an explicit observation of focus on the page body from a missing measurement.

## How an outcome becomes reusable

Use the existing [records](../../src/ux_recast/records/decisions.py), [archive](../../src/ux_recast/records/evidence_archive.py) and [project identity](../../src/ux_recast/records/lessons.py). Trial and qualification are explicit operations. Neither runs automatically at startup, during sync or in an unrelated project.

1. **Select and try.** `lessons trial --project P --outcome ID --check FILE` validates a specific local outcome and a proposed definition. A person or agent extracts one observable claim from the underlying evidence and selects its allowed setup. A summary, score or accepted mockup alone cannot do this. Trial produces the validated three fields for an explicitly chosen second project to try before promotion. It grants no shared status. A project with no prior outcome can run the same definition as a local experiment first.
2. **Record each independent run.** Bind locally and run the challenge and rendered task. Use `evidence_archive.record` to retain the trace and test output with the run. Supply `kind: outcome`, a summary, the cycle result and a proposed `check` object with `digest`, `binding_sha256`, `build`, `challenge`, `result`, `reason` and a project-relative `trace` reference. Link any earlier failure by outcome ID. The archive assigns `run` and `evidence`. Log skipped attempts locally when there is no run. Never rewrite old rows to satisfy the new contract.
3. **Confirm support.** `lessons qualify --project P --outcome ID --from Q --support ID2` reads only named evidence under the two authorized roots. Recompute the normalized origin and Git root, verify unique outcome IDs, check original manifest hashes, binding revision and build, then replay the challenge and observed trace. Require `result: verified` and `check.result: pass` in both projects for this digest. I recommend one additional condition for the pilot. At least one must link a real failure and a successful rerun under the same conditions. This prevents two already-working examples from being mistaken for evidence of a useful detector. Synthetic mutations cannot supply that failure. Refuse copied checkouts, ambiguous shallow history or two remotes for the same root as independent evidence. Keep the refusal reason locally.
4. **Respect the decision.** Follow explicit comparison or decision links only. A pending, conflicting, rejected, superseded or local-only decision prevents sharing. A positive product decision alone cannot fill a missing trace. [D-09](../decisions/0009-a-reviewer-score-is-a-signal-field-acceptance-is.md) still allows observed outcomes without a separate owner vote. A logged instruction to promote Markdown cannot manufacture measured support. Report any unresolved contradictory evidence before recommending promotion.
5. **Release deliberately.** Qualification produces a local review record linking the two identities, outcomes and digest. Review the exact portable bytes, then add only those bytes and the index change through an ordinary UX Recast release. No write into a running installation. On contradiction, suspend the entry from new runs, keep the old evidence and record the reason locally. A superseding revision qualifies afresh. Offline installs see retirement on their next update.

This extends [S2.4 and S8.3](implementation-slices.md). Existing `lessons promote` copies Markdown and remains a separate, explicit operation. The new path never calls it or executes shared files. S8.3 originally proposed updating shared Markdown and the rubric version. This design versions the check independently because it runs during functional verification. It preserves legacy packet bytes and the two-project and frozen-input proof requirements.

## First experiment and decision

- **Dias first.** In an isolated test, follow Trails → Board → Trails with a handoff filter and similar objectives. Insert a newer eligible objective on the simulated feed. Confirm the order actually changed. Determine whether the product expects focus restoration before labeling any failure. Retain the existing view, heading and layout checks. Keep the binding in Dias.
- **Transfer.** Use the unchanged digest in an unrelated repository selected under B-08. Bind its own list, detail and return controls. A second Dias view or the contact-form fixture cannot satisfy this step. Compare the proposed shared bytes from both trials and fail closed on a leaked local value. Record binding time and unbindable cases.
- **Measure value.** Freeze a previously unseen return journey, criteria and build before comparing the existing verification with verification plus the check. Predict which missed wrong-row return will be detected. Include a correct return as a control. Record the observed difference, false alarms, retries, time, intervention and limitations in a [`method` comparison](../../src/ux_recast/records/comparisons.py). If it only duplicates an existing test or causes false findings, keep the baseline or keep it local.

Run this inside functional verification for the selected task. Preserve the [walkthrough](../playbook-improve-ux.md) boundary. The evaluator sees only the normal task and visible journey, without the lesson, predicted failure or mutation traces. Count confirmed findings within the existing five-finding limit and one repair batch. Leave automatic review off. No additional service, model call or review pass is needed.
