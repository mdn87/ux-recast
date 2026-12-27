---
name: explore-interactions
description: Find a subject-specific interaction for a redesign or prototype when users must mentally compare, reconstruct, predict, or understand a change. Use for creative exploration, distinct design directions, or a request like the rough-to-cut stone. Skip routine audits, styling, and isolated bug fixes.
---

# Explore interactions

Start with one person, one decision and a real example from the project. A clear static answer can win. Keep existing product rules, scope and acceptance criteria.

## Find the work

Walk the current path. A failure, avoidable mental work or a creative opportunity can each justify exploration. Record what the person sees, what they must remember or infer between views, and where a wrong inference matters. Separate user feedback from your interpretation. Check the available data, units, missing cases and rights to use assets. Keep internal notes and invented metrics out of the public interface.

When two cases look alike yet require different actions, try revealing the missing fact first. Reserve an unseen third case for evaluation. When the task is discovery or appreciation, start with what someone could notice, feel or try. A creative brief needs no prior failure. For a shared link or handoff, also try opening it as the recipient in a clean session.

Ask both questions before looking at a component library.

- What could someone experience directly about this subject that words currently explain?
- What are they doing in their head that the interface could do for them?

If an ordinary control or a clearer label fully solves the task, describe that fix and stop. If the data cannot support a representation, narrow the claim, label a schematic or drop it.

## Try different explanations

1. Give the strongest simple alternative equal care. Use the same content, initial conditions and task throughout. A paired image, short worked example or sorted table may be enough.
2. When the direction is open, vary what the person starts with, what they do and what they learn. For example, follow an object through a process, isolate a difference, or vary a constraint. Swapping fonts or adding motion to the same path gives little information. If comparison depends on an image or a sequence, use representative examples early. Label illustrative assets and keep the same subject recognizable across stages.
3. For each promising idea, name the action, the immediate visible result, what stays fixed and the decision it could improve. Remove it mentally. What must the person reconstruct again? Weigh that cost against discovery, input effort, lost context and misleading precision. Drop ideas that add ceremony.
4. Recommend zero or one hypothesis per flow. State the static alternative, why the choice could help, a keyboard and nonvisual equivalent, a new example with a known answer and a result that would make you drop the interaction. Keep the other directions and reasons for rejection brief.

Compare proposals by what the person knows, can change and eventually commits to. If those are identical, ask how perception, understanding or enjoyment would differ. Keep a genuinely different experience even if it uses the same steps.

See [worked examples](references/examples.md) for a portable sketch with a matching table. Consult [optional design tools](references/tools.md) only for a specific unresolved question. No tool is required.

Search the [scenario catalog](references/scenarios.json) by the task failure. When the CLI is available, `ux-recast toolkit suggest "inspect dependencies" --out review.html` returns up to three local options with exact Plain and Enhanced links. Replace the query with the actual task and use `--gallery review.html` to reuse a matching gallery. Compare the baseline, why to try the change, when to skip it and the acceptance check. For a requested Autowork opinion during Redesign, the parent may add `--autowork REPO` with the exact Git root. This sends only the catalog options and workspace for a read-only choice. A child never delegates. Keep the local order if no choice was confirmed. Keep the advice out of the fresh walkthrough. Use `ux-recast toolkit gallery --view scenarios --out toolkit.html` to compare Plain and Enhanced offline. Each entry has a state table, recovery instructions and checks. Use the surface alternatives for native and terminal work. The [original patterns](references/toolkit.json) remain available separately. Skip an effect if it adds no useful feedback. Keep implementation within the requested deliverable.

Record the chosen and rejected options, costs, reasons and before/after evidence in the project's decision record and flows. Keep expected answers, discovery leads and proposed fixes out of walkthrough packets. An example does not establish a reusable review rule. Never send project content to public discovery.

## Match the requested deliverable

- **Exploration or plan.** Return the comparison and the proposed path. Under UX Recast use this in Redesign stage 2 after the current flow, inside the existing pass. Put reasoning in **Alternatives considered** in `flows.md`. Give the fresh walkthrough only the proposed visible steps, controls and consequences. Keep hypotheses, predictions, alternatives and transfer tests out. Preserve direction acceptance, existing checkpoints and review limits. Leave Assess, Fix and automatic review settings alone.
- **Requested prototype or accepted implementation.** Build the smallest working interaction in the existing stack alongside a fair baseline. Keep experimental controls and private notes out of visitor output. Make the change reversible. Preserve scale, units, landmarks or selection as appropriate. Let people recover, reset and return without losing their place. Provide direct alternatives to gestures, visible focus, reduced motion and a text or tabular route to the same answer. Keep publication separate from prototyping.
- **Verify a build.** Exercise both paths on the same case. Check endpoints, a meaningful intermediate state, reverse, reset, missing data and return navigation where applicable. Test both the `target` and `stress` operating conditions for the app's surface (see [surface conditions](../improve-ux/references/surfaces.md)), keyboard and pointer/touch as relevant. Check for abrupt changes of theme, scale, or focus across the journey. Record the actual results and limitations.

To test understanding, use a neutral task on a **different** example. Ask for the answer or prediction without naming the gesture. Compare correctness and any remaining reconstruction work against the baseline. Distinguish measured behavior, personal feedback and untested expectations. Preserve the reason for keeping or dropping each idea with the project. Generalize the underlying relationship only as far as the evidence supports.
