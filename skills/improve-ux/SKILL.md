---
name: improve-ux
description: >-
  Redesign, improve, review or critique the UX/UI of a project around a person's goal.
  Use UX Recast for a brief, current and proposed flows, visual design, a fresh-context
  cognitive walkthrough, verification and a before-and-after comparison. Use when
  asked to improve a project's UX or UI, redesign an interface, make a tool less
  awkward or more usable, critique a user interface or suggest design improvements.
---

# Improve the UX/UI of a project

The job is product and interaction design on top of a working application (web, desktop, mobile, TUI, CLI, or custom): understand what it does, work out how a person should accomplish their task, and produce an interface that makes that path clear and looks intentionally designed. Finding defects and polishing is part of it, never the whole; an awkward organization that survives is a failed cycle. The tool is `ux-recast`; read its `docs/playbook-improve-ux.md` (commands and lessons), `skills/improve-ux/references/surfaces.md` (surface conditions and capture recipes), and the redesign section of `docs/REFERENCES.md` the first time you use this skill in a session. Templates: `templates/brief.md`, `templates/flows.md`, `templates/comparison.example.json`, `templates/comparison-cli.example.json`.

## Shape of the ask

| They said | Do |
| --- | --- |
| "improve", "redesign", "awkward", "make it usable" (default) | **Redesign**: stages 1 to 5 on one selected task |
| "what would you change", "review", "critique" | **Assess**: stages 1, 2 (current flow), 4 on the current interface |
| a named defect | **Fix**: one bounded cycle on the existing flow |

Unsure, ask in one line. Artifacts go in the project under `ux/<task>/`; controller state in `.ux-review/`.

## Stages

0. **Tooling.** `ux-recast rubric --version` (or `python -m ux_recast.cli rubric --version`); if missing, `pip install -e <ux-recast checkout>`. Read the project's `PRODUCT.md` and `DESIGN.md` if present. Install nothing without a go-ahead; no plugin, hook, MCP server or external design tool is needed.
1. **Brief.** From code, screens, docs and complaints: who does this and how often, what brings them, the result, what they already know, what the application can infer or remember, mandatory rules with sources, anti-goals, recovered capabilities. Derive the interface from the work, not from storage or processing. Mark `[assumed]`; ask only what would change the design. Write `task.json` with observable acceptance and `ux_context` (`surface`, distinct `target` and `stress`, optional `extra`, and `note` when `surface == "custom"`), then open that surface's row in `skills/improve-ux/references/surfaces.md`.
2. **Flows.** Document the current flow as a step table. For Assess, continue to stage 4.
   For Redesign only, optionally use the interaction discovery questions in `templates/flows.md` before drafting the proposed flow. Consider [Explore Interactions](../explore-interactions/SKILL.md) when a task fails, people must mentally reconstruct a change, or the subject offers an experience worth exploring even though the current flow works. You may explore multiple concepts and recommend at most one design hypothesis per flow. Include the proposed step table, reasons for kept steps and structural changes, alternatives where open, the expert path, states and recovery.
   During Redesign, `ux-recast toolkit suggest "TASK FAILURE"` can shortlist concrete alternatives. Use `--out FILE.html` for direct comparison links. Only the parent may add `--autowork REPO` for an explicitly requested second opinion. Record why to keep or skip the enhancement and the observable check under **Alternatives considered**.
   For the plan-stage walkthrough (`checkpoint --stage plan`, `review --mode walkthrough`, `packet prompt --out`), limit `plan` to user-visible steps, controls and consequences. A **fresh subagent context** gets only the hand-off text and images. Exclude code, brief, hypotheses and rationale. Record findings and revise the flow. Commit stages 1 and 2 and wait for a person to accept the direction. No cosmetic work before this exists.
3. **Interface design.** Build the proposed flow as a working revision or prototype with realistic content and states for the target surface (layout, hierarchy, typography, colour, components for GUI; grid, key hints and `NO_COLOR` focus for TUI; command grammar, help, `stderr` recovery and piped output for CLI), including empty/loading/error/complete and long content. Not accepted: old layout with a new palette; generic card dashboard. Stay inside `DESIGN.md` or seed one (`basis: proposed`).
   For an accepted web flow, optionally search the [UI toolkit](../explore-interactions/references/toolkit.json) by task failure. Compare its simpler alternative, adapt the behavior to the project's controls and test it with reduced motion.
4. **Evaluate.** Capture the real task under both the `target` and `stress` conditions declared in `ux_context` (see `skills/improve-ux/references/surfaces.md`; for CLI use `ux-recast capture cli`), every state, on the same synthetic seed as the before side. Attach screenshots and/or up to 5 workspace-local `transcripts` in `evidence.json`. Run the functional verification and land its fixes, then take the implementation-stage checkpoint in walkthrough mode; fresh context again; record; `packet consume` must say `current`; address findings in the one repair batch (`phase repair`, re-checkpoint `--origin repair`, `phase verify`); rerun the verification across both conditions. If a fix lands after the checkpoint, finish that run `remaining` and walk the repaired surface in a new run. `finish --result verified|remaining`. The walkthrough is an automated inspection, not a user test; say so.
5. **Compare.** `comparison.json` (`comparison@3` for `ux_context` tasks; `comparison@1`/`@2` for legacy viewport comparisons) validated with `ux-recast validate comparison`: same content and conditions, both flows, structural changes, improvements labelled `observed` or `judgement` with before and after evidence, findings disposition (ids prefixed by run: `plan F1`, `build-1 F1`), checks and failure paths, assumptions and limitations (including unexercised conditional extras or anything a stand-in could not produce), `decision: pending` for a person to set. Deliver brief, flows, the revision or prototype, before/after views or transcripts, comparison, walkthrough findings.

## Rules

- The fresh evaluator never sees code, brief or rationale. If the building context fills the findings, name it in `reviewer` and treat the result as weaker.
- No finding without an observation; no `verified` without a rerun check; no score as evidence; fewer clicks is not the objective.
- Everything is a draft until a person reviews it; a redesign direction is implemented only after a person accepts it.
- Install nothing without a go-ahead.
