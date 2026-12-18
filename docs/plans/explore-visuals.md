# 8. Visual art direction with image models (`explore-visuals`)

**Proposal for next improvement round · 2026-12-17.** Add a companion skill, `explore-visuals`, alongside [Explore Interactions](../../skills/explore-interactions/SKILL.md) so an image generator creates competing visual art directions first, the coding agent acts as art director and implementation engineer, and `ux-recast` verifies whether the built interface actually works and stays faithful to the chosen direction.

## Motivation

`ux-recast` now teaches agents how to diagnose tasks, explore subject-specific interactions (`explore-interactions`), verify behavioral invariants ([`#6`](cross-project-checks.md)), and distribute skills across hosts ([`#7`](skills-sync.md)). One major gap remains: during Stage 3, we still rely on the coding agent to invent visual design while writing layout and CSS code.

Operator observation (2026-12-17):

- Having a modern image generator (such as GPT Image 2.6 or Nano Banana 3) design the visual surface first—after the agent researches current model-specific prompting practices and curates real visual references—consistently produces far stronger visual design than asking a coding agent to design directly in code.

## Where it fits in `ux-recast`

Split existing Stage 3 (**Visual design**) of [the redesign-first method](redesign-first.md) into three explicit sub-stages when visual exploration is active:

| Stage | Responsibility | Primary owner |
| --- | --- | --- |
| 1. Discovery | Understand the person, task, constraints, and real content (`brief.md`, `task.json`) | `improve-ux` |
| 2. Interaction exploration | Discover better ways to experience or accomplish the task (`flows.md`, interactive sketch) | `improve-ux` + `explore-interactions` |
| **3A. Art direction** | Research image-model prompting, curate cross-disciplinary visual references, generate 3 competing directions, and develop the winning direction across desktop, mobile, and consequential states | `explore-visuals` (image generator + agent as art director) |
| **3B. Design translation** | Extract a coherent token and component system (`DESIGN.md`, `basis: proposed` per [D-16](../decisions/0016-an-accepted-design-direction-design-md-basis-acc.md)) from the accepted direction, reconciling accessibility and real data ranges | `explore-visuals` + coding agent |
| **3C. Implementation** | Build the working interface in the target stack | Coding agent |
| 4. Evaluation | Run functional & behavioral checks ([`#6`](cross-project-checks.md)), fresh-context walkthrough, and **visual fidelity comparison** of rendered screenshots against the accepted Stage 3A target | `ux-recast` + fresh evaluator |
| 5. Comparison | Record before/after evidence, fidelity deltas, accepted/rejected art directions, and lessons | `ux-recast` (`comparison.json`, `.ux-recast/`) |

## Activation policy

Keep creative exploration high-leverage without adding ceremony or image-generation cost to routine work:

| Project / task shape | `explore-visuals` policy |
| --- | --- |
| Substantial creative redesign or new visual identity, when an image generator is available | **Default visual exploration path** (Stages 3A → 3B → 3C) |
| Utilitarian or data-dense operator application (especially when an accepted `DESIGN.md` already exists per D-16) | **Optional (opt-in)** when visual hierarchy or density needs a fresh break |
| Routine bug fixes, isolated layout/focus repairs, or `Assess` critiques | **Skip** |
| No image-generation backend available in the host session | **Degrade cleanly** to text/reference art direction or manual image import; never block `improve-ux` or install paid tools unprompted |

## Proposed workflow

### 1. Research the active image generator (model-neutral, cached locally)

- Identify whichever image generator is actually configured in the session (for example, GPT Image 2.6, Nano Banana 3 / Gemini image generation, `lugos.media`, or an operator-supplied tool). `ux-recast` core stays stdlib-only ([D-02](../decisions/0002-python-3-11-standard-library-core-optional-extra.md)) and never hardcodes one vendor API.
- Retrieve current, model-specific prompting guidance (how the model handles multi-reference image conditioning, layout composition, typography rendering, aspect ratios, iterative region edits, and failure modes).
- Cache distilled prompting notes locally under `~/.config/ux-recast/image-guides/<model-family>.md` with `fetched_at`, source URLs, and a staleness window (for example, 30 days) so subsequent runs reuse verified guidance instead of repeating broad searches or relying on stale wheel-baked prompt recipes.

### 2. Research and curate cross-disciplinary visual references

- Look beyond existing websites and UI kits: pull from editorial print, industrial design, architecture, museum exhibition plates, technical manuals, packaging, photography, and physical objects intrinsic to the subject.
- Assign every curated reference an explicit **role**—such as `typography`, `composition`, `material`, `lighting`, `color-temperature`, or `information-density`—so the prompt specifies *what to borrow from each reference* rather than blending them into generic collage noise.
- Record source attribution and rights notes. References and generated concept renders guide visual design; never copy third-party copyrighted art, photography, or game assets into production builds without explicit rights.

### 3. Generate three substantially different art directions

- Hold **content, domain facts, and Stage 2 functional/interaction requirements constant** across all three directions so differences reflect genuine art direction rather than missing features or lorem ipsum.
- **Unanchored ("clean-slate") requirement:** Generate **at least one direction without showing the image generator the existing interface**. Withholding the current screenshot prevents anchoring every candidate to layout decisions the redesign is trying to escape.
- Example application (**Renewed** gemstone showcase, incorporating the rough-to-polished interaction from Stage 2):

| Direction | Cross-disciplinary reference material | Anchored to current UI? |
| --- | --- | --- |
| Natural history museum | Mineral specimen plates, archival photography, exhibition typography | No (clean-slate) |
| Luxury editorial | Jewelry advertisements, fashion spreads, macro photography | No (clean-slate) |
| Lapidary workshop | Technical illustrations, cutting diagrams, artisan notebooks | Optional / functional anchor |

- Present the three directions for human selection (supporting blind side-by-side comparison—for example via UTP `judge` ballots or an offline `ux-recast compare` board—so directions compete on visual craft and task fit rather than prompt rhetoric).

### 4. Develop the selected direction across viewports and states

- Once a direction is chosen, iteratively generate consistent companion views using the winning render as the style anchor:
  - **Desktop** target viewport and **mobile (`375 px`)** layout.
  - **Consequential interaction states** identified in Stage 2 (for example, mid-interaction rough-to-polished transition, dense/long-title stress case, empty/unavailable state, or error/recovery state).

### 5. Translate to `DESIGN.md` and code (Stage 3B → 3C)

Image generators excel at composition, hierarchy, material mood, color temperature, and typographic proportion, but frequently hallucinate micro-copy, invent unreadable small labels, or violate accessibility contrast and touch-target minimums. Stage 3B draws a hard boundary between what transfers from the mockup and what engineering owns:

| Taken from the generated art direction | Owned by `DESIGN.md` translation and code |
| --- | --- |
| Visual hierarchy, focal composition, spatial rhythm, grid proportions | Real application copy, data bindings, and long-text wrapping |
| Surface/material palette, color temperature, light/dark polarity | Verified WCAG contrast ratios (`>= 4.5:1` body text, `>= 3:1` UI controls) |
| Typographic pairing, scale contrast, display vs metadata voice | Licensed/web-safe font loading and fallback stacks |
| Visual framing of the Stage 2 interaction | Keyboard navigation, visible focus rings, `>= 44 px` tap targets, reduced motion, and real loading/empty/error states |

- Extract tokens, surface rules, spacing scale, type roles, and component anatomy into `DESIGN.md` (`basis: proposed` until the built revision is accepted per D-16) before writing UI code.

### 6. Visual fidelity check and reusable design knowledge (Stage 4 → 5)

- Capture real browser/app screenshots of the built Stage 3C implementation on the same synthetic seed across desktop, `375 px` mobile, and key interaction states.
- Run a **Target Art Direction vs Built Implementation** visual diff pass alongside the standard Stage 4 fresh-context cognitive walkthrough and functional checks:
  - Separate **unintended visual drift** (flattened hierarchy, broken spacing rhythm, wrong surface contrast, lost focal moment) from **intentional usability/accessibility corrections** (larger legible labels, verified contrast adjustments, responsive stacking).
  - Fix unintended visual drift in the bounded repair pass without regressing usability or behavioral checks.
- **Storage & disk-hygiene contract:** Generated candidate PNGs are bulky and must not bloat Git history or mirrored workspaces:
  - Keep full-resolution generated candidates and raw iterations under gitignored `.ux-review/visuals/<task>/` (or outside the repository in `~/.cache/ux-recast/visuals/<project>/<task>/`).
  - Persist compact, structured design knowledge in the project under `.ux-recast/visuals/<task>/` (or `ux/<task>/art-direction.md`): model & prompting-guide revision, curated reference list with assigned roles, exact prompts, selected vs rejected directions with explicit reasoning, and any fidelity deviations resolved. Commit raster thumbnails only when explicitly opted in by the project.
  - Keep project-specific visual aesthetics local (matching `#6` and `AGENTS.md`: visual identity never leaks across unrelated projects; only the `explore-visuals` methodology and cached model-prompting craft travel).

## Phased rollout plan

Follow the same evidence-first staging used for `#6`: prove the workflow on a real redesign before adding CLI automation.

### Phase A — Manual pilot (prove quality & translation fidelity first)

1. Run the `explore-visuals` method manually on **Renewed** across the three directions (*Natural history museum*, *Luxury editorial*, *Lapidary workshop*), with at least one direction generated blind to the existing site and all three incorporating the rough-to-polished interaction.
2. Document retrieved model-prompting findings (GPT Image 2.6 and/or Nano Banana 3), reference roles, generated candidates, blind selection outcome, `DESIGN.md` extraction, and a fidelity review comparing rendered browser screenshots against the chosen concept.
3. Record observed failure modes (for example, font matching, text hallucination, mobile collapse drift, or over-ornamentation) in `docs/evidence/explore-visuals-pilot.md`.

### Phase B — Portable skill, schema, and `skills sync` integration

1. Author `skills/explore-visuals/SKILL.md` (with `agents/openai.yaml` and concise reference/prompt-brief templates) and link it from `skills/improve-ux/SKILL.md` (Stage 3A/3B) and `docs/playbook-improve-ux.md`.
2. Add a closed metadata schema `art-direction@1` (`schemas/art-direction.schema.json`) recording model family, prompting-guide cache timestamp, reference-role manifest, unanchored flag per direction, prompt digests, selection verdict, and rejection reasons.
3. Add `explore-visuals` to the `skills sync` (`#7`) allowlist (`scripts/sync_skill_data.py`, `src/ux_recast/skills.py`, and `ux-recast doctor`) so `ux-recast skills sync --scope user|project` installs all three skills (`improve-ux`, `explore-interactions`, `explore-visuals`) together.

### Phase C — Comparison viewer & prompting-guide cache helpers

1. Extend `ux-recast compare` to support a **Target Direction vs Built Screen** visual-fidelity view mode alongside **Before vs After** (annotating intentional accessibility deviations separately from visual drift).
2. Add a lightweight local guide cache helper (`ux-recast visuals guide show|update <model-family>`) storing user-level model prompting notes under `~/.config/ux-recast/image-guides/` with staleness reporting in `ux-recast doctor`.

## Open questions to resolve during Phase A

1. **Image backend invocation:** Should `explore-visuals` stay strictly backend-agnostic via whatever image tool the host agent already has (Antigravity `image-generator`, Claude/MCP image tools, `lugos.media`, or manual upload), or also expose an optional adapter wrapper in `ux-recast`?
2. **Thumbnail retention:** What is the smallest durable visual artifact worth keeping alongside `.ux-recast/visuals/<task>/art-direction.json` (for example, one compact WebP contact sheet per cycle vs pure cache/UTP references)?
3. **Freshness threshold for model guides:** How quickly do GPT Image / Nano Banana prompting best practices drift—should cached guides warn at 30 days or tie staleness to model version strings?
