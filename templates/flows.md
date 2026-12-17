# Flows: <task name>

Stage 2 of the redesign method. Both flows as step lists under the same conditions. A step is something the person does or decides; a screen is where it happens. For every step kept in the proposed flow, say why the person must perform it and what information on screen supports the decision.

## Current

| # | Screen | The person does | Must know or enter | Where that comes from | Decision served |
| --- | --- | --- | --- | --- | --- |
| 1 | | | | | |

Observations: where the current organization follows storage or processing rather than the task; information asked for that the application holds; decisions split across screens; machinery exposed.

## Interaction discovery (optional, Redesign only)

- What is unique about this subject that could be experienced interactively instead of explained through text?
- What is the person currently having to do in their head that the interface could let them do directly?

If ordinary controls already serve the task, keep them and skip exploration. Otherwise, name the relationship the person needs to grasp and the evidence available to show it faithfully.

Start with the strongest simple static explanation. You can explore several ways to act on the relationship, such as isolating a difference or changing a constraint. What would the person have to work out again if each interaction disappeared? Even with equivalent information, reduced cognitive effort, improved spatial understanding or easier comparison can justify the interaction.

Compare promising options under **Alternatives considered**. If the evidence is weak or the benefit too small, keep the baseline and make no recommendation.

Otherwise recommend the simplest effective option as a **design hypothesis** (at most one per flow). In one sentence, connect the action, its immediately visible consequence and the insight it could give. Include an accessible fallback, a task that tests the same insight on an unfamiliar example and a reason to drop the interaction.

## Proposed

Scope deliberately open to change: screen boundaries and navigation, the order of decisions, grouping and placement, labels and explanations, defaults and remembered choices, when advanced options appear, and progress, completion and recovery behaviour.

| # | Screen | The person does | Must know or enter | Supported by (on screen) | Why this step exists |
| --- | --- | --- | --- | --- | --- |
| 1 | | | | | |

### Structural changes and reasons

- **Change**: ... **Reason**: ...

### Alternatives considered

Where the structure was open, the two plausible shapes compared briefly (for example a guided sequence for occasional use against a persistent workbench for repeated work) and the choice made within the brief.

### Expert path

How a frequent or expert operator does the same task faster or in bulk, and why that is not everyone's starting point.

### States and recovery

Empty, loading, error, partial completion, and what the person sees and can do in each. What "done" looks like: what was produced, where it is, what comes next.

## Walkthrough evidence

For the plan-stage checkpoint, put only the proposed user-visible steps, controls and consequences in `evidence-plan.json` as `plan`. Keep hypotheses, alternatives, rationale, predicted insights and transfer tasks out of the fresh evaluator's handoff.
