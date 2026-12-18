# 8. Visual art direction with image models (`explore-visuals`)

**Proposal for next improvement round · revised 2026-12-17 after 3-family debate panel** (Claude Opus, Codex Astra, Gemini Neon; Chair synthesis). Add a companion skill, `explore-visuals`, alongside [Explore Interactions](../../skills/explore-interactions/SKILL.md) so an image generator creates competing visual art directions first, the coding agent acts as art director and implementation engineer, and `ux-recast` verifies whether the built interface actually works and preserves the chosen craft.

No Phase B or Phase C implementation starts before a Phase A verdict.

## Motivation

`ux-recast` teaches agents how to diagnose tasks, explore subject-specific interactions (`explore-interactions`), verify behavioral invariants ([`#6`](cross-project-checks.md)), and distribute skills across hosts ([`#7`](skills-sync.md)). One major gap remains: during Stage 3, we still rely on the coding agent to invent visual design while writing layout and CSS code.

Operator observation (2026-12-17):

- Having a modern image generator (such as GPT Image 2.6 or Nano Banana 3) design the visual surface first—after the agent researches current model-specific prompting practices and curates real visual references—consistently produces far stronger visual design than asking a coding agent to design directly in code.

**Core roundtable finding:** All three model families agreed that image generators already excel at Stage 3A composition, material mood, and typographic voice, while real shipped quality is lost in **poster-style selection** and **Stage 3B → 3C translation collapse** (a rich mockup silently flattened into generic CSS). This revision trims premature CLI/caching/schema machinery and concentrates rigor on selection survivability, translation fidelity, independent evaluation, and a controlled Phase A pilot.

## What changed from the initial `1e05611` draft

| # | Initial draft (`1e05611`) | Revised after roundtable | Why |
| --- | --- | --- | --- |
| 1 | Select on one desktop hero frame; develop mobile and states after selection. | **5-frame pre-selection funnel:** 3 desktop primaries → coverage check → one `375 px` portrait companion each for the top 2 → anonymous paired judging with a `reject-both` option. | Pretty posters must lose at selection, not in Stage 3C. |
| 2 | At least one direction unanchored. | **Unanchored is the default for all 3 directions** in creative redesigns; `anchored: true` is a logged opt-in for preservation-constrained work. | Escapes inherited layout and avoids confounding anchoring with art direction. |
| 3 | Generate desktop, mobile, mid-interaction, long-title, empty, and error states. | **At most 3 development frames** after selection. Never generate empty, error, or dense-table states. | Prevents cross-generation drift and garbled glyphs; deterministic states belong to `DESIGN.md` tokens and Stage 4. |
| 4 | Stage 2 → 3A handoff contract unstated. | Sanitized `## Visual brief` section in `ux/<task>/flows.md` (with explicit `NOT-fixed` list, stripping the current-flow table) plus **at most one gated `3A → 2` back-edge**. | Keeps `flows.md` as one source of truth without leaking old layout into unanchored runs. |
| 5 | References carry roles only. | Mandatory **inspection gate** and rights ledger (`borrow X`, `exclude Y`). Conditioning is **1 dominant image + at most 1 supporting image**; remaining references pass as concrete visual-language descriptors with negative transfer. | Prevents collage bleed and watermark poisoning; degrades cleanly on text-only backends. |
| 6 | 3B outputs a transfer table plus tokens. | **Signature-moves table** (3–5 rows, 1–2 marked **defining**, realization modes, observable failure conditions) and **planned-divergence ledger**, **frozen before 3C**. Build the hardest transition first in the real component. | Stops silent collapse to flat CSS and prevents post-hoc omissions from being excused as exceptions. |
| 7 | One target-vs-built diff pass inside Stage 4. | **Two separate fresh-context passes:** blind usability **Pass A** first, then paired-crop fidelity **Pass B** with a closed verdict taxonomy, sharing the single repair batch. | Prevents target renders and design rationale from biasing the usability walkthrough. |
| 8 | Store raw PNGs in gitignored `.ux-review/visuals/`. | Store raw renders **outside the repo tree** (`%LOCALAPPDATA%` / `~/.cache`, env-overridable). Commit only `art-direction.md` and small WebP signature-move crops (`~300 KB` max). | `MyDocs` mirrors even gitignored subdirectories to OneDrive without deleting. |
| 9 | Shared `~/.config/ux-recast/image-guides/` cache, 30-day TTL, and `visuals guide` CLI. | **Cut.** Replaced by dated per-run `## Run notes` keyed on host tool + exposed model ID. | A model family name does not identify host tool capabilities, and calendar TTLs create churn. |
| 10 | `art-direction@1` schema in Phase B; `compare` fidelity view in Phase C. | **Deferred** until Phase A shows which fields are actually consumed. | Schemas authored before pilot evidence fossilize guesses. |
| 11 | Uncontrolled Renewed pilot. | **Controlled Image-first (I) vs Code-first (C)** pilot recorded as `ux-recast/comparison@2` (`kind: "method"`), judged blindly on **built software**. Renewed first; Dias only after a Renewed PASS. | Tests the real claim—better shipped software, not prettier pictures. |

## Where it fits in `ux-recast`

Split existing Stage 3 (**Visual design**) of [the redesign-first method](redesign-first.md) into three sub-stages when visual exploration is active:

| Stage | Responsibility | Primary owner |
| --- | --- | --- |
| 1. Discovery | Understand the person, task, constraints, and real content (`brief.md`, `task.json`) | `improve-ux` |
| 2. Interaction exploration | Design and verify the proposed flow (`flows.md`, `## Visual brief`, optional `explore-interactions`, fresh-context plan walkthrough, human direction acceptance) | `improve-ux` + `explore-interactions` |
| **3A. Art direction** | Inspect host image tool & guidance, curate open-access references, run the 5-frame pre-selection funnel, obtain anonymous human selection, and generate up to 3 development frames | `explore-visuals` (image generator + agent as art director) |
| **3B. Design translation** | Freeze the signature-moves table, `DESIGN.md` (`basis: proposed` per [D-16](../decisions/0016-an-accepted-design-direction-design-md-basis-acc.md)), and planned-divergence ledger before writing UI code | `explore-visuals` + coding agent |
| **3C. Implementation** | Build the defining move's hardest transition first in the real component on an isolated route, then integrate with real copy and live data | Coding agent |
| 4. Evaluation | **Pass A (blind):** walkthrough, `#6` behavioral checks, keyboard/focus, reduced motion, held-out fixture. **Pass B (fidelity):** separate paired-crop audit per signature move. One shared repair batch; Pass A always outranks Pass B. | `ux-recast` + two fresh evaluator contexts |
| 5. Comparison | Record Pass A results, Pass B verdicts per move, accepted/rejected directions, effort, and `decision: pending` | `ux-recast` (`comparison.json`, `.ux-recast/`) |

## Activation policy

| Project or task | Policy |
| --- | --- |
| Substantial creative redesign or new visual identity, with an image tool available | **Default 3A–3C path**, pending a Phase A PASS |
| Utilitarian or data-dense app, or when an accepted `DESIGN.md` exists (D-16) | **Opt-in**; narrows to **skip-by-default** if the post-PASS Dias transfer test loses |
| Routine bug fixes, isolated layout/focus repairs, or `Assess` critiques | **Skip** |
| No image-generation backend available in the host session | **Degrade cleanly** to text/reference art direction or manual image import; never block `improve-ux` or install paid tools unprompted |

## Stage handoffs and guardrails

### Stage 2 → Stage 3A: `## Visual brief` in `ux/<task>/flows.md`

Stage 2 finishes and receives human direction acceptance before Stage 3A begins. Pass **only** a sanitized `## Visual brief` extract into Stage 3A (never the current-flow table, which leaks old layout):

- **(a) Screens and states:** At most 5 consequential screens or states, keyed to `task.json` steps (proposed rows only).
- **(b) Content manifest:** Short real domain strings for primary compositions, the longest real headline or caption for the mobile companion, and real counts/data ranges. Never lorem ipsum.
- **(c) Interaction beats stated as behavior:** Describe behavior and keyframes in prose (for example, *"continuous rough-to-polished transition, reversible"* rather than *"horizontal HTML range slider"*).
- **(d) Hard constraints:** Desktop target and `375 px`, platform, and mandated identity assets.
- **(e) `NOT-fixed` list:** Layout geometry, navigation placement, palette, typography, surface materials, imagery, and metaphor.

**Held-out fixture:** Record an unseen specimen or content case by ID in `task.json`. It never appears in `## Visual brief` or in any Stage 3A prompt; Stage 4 Pass A and the Phase A judge test against it to catch hero-data overfitting.

**Bounded `3A → 2` back-edge (at most one per cycle):** Composition changes that leave behavior intact need no back-edge. If a visual direction implies a new action, changes what the user learns, or hides a required step, log an **interaction proposal**, route it back through `explore-interactions` (creative-opportunity trigger), re-run the Stage 2 fresh-context plan walkthrough and human re-acceptance, and re-compare affected directions on the revised brief. Never adopt unreviewed behavior silently in Stage 3C.

**Creativity guardrail:** Do not put WCAG contrast numbers, tap-target pixel rules, or HTML widget names into image prompts. Constraints govern content and transfer, never aesthetics.

### Stage 3A → Stage 3B: `ux/<task>/art-direction.md`

1. **Run notes (no shared guide cache yet):** Record date, host tool (Antigravity `image-generator`, Claude/MCP image tools, `lugos.media`, or manual import—strictly backend-agnostic with zero vendor adapters in `ux-recast` per [D-02](../decisions/0002-python-3-11-standard-library-core-optional-extra.md)), exposed model ID, official first-party sources checked, observed capabilities (attachments, edits, aspect ratios), and *documented vs observed behavior*, warning against legacy diffusion tag-soup guides. Promote to a user-level cache only if Phase A shows repeated research at real cost—and then key it on model ID plus a contradiction trigger, never a calendar TTL.
2. **Reference ledger & inspection gate:**
   - Source from open-access archives (Met Open Access, Smithsonian Open Access, Rijksmuseum, Cooper Hewitt, Library of Congress, NYPL public domain, Wikimedia Commons, Internet Archive) or operator-supplied files. No bulk scraping; no watermarked stock. References are input-only; production asset rights are tracked separately.
   - The agent must actually view each item and log: URL, credit, license/allowed use, assigned role (`typography`, `composition`, `material`, `lighting`, `color-temperature`, `density`), *borrow X*, *exclude Y*, and delivery mode (image or text). Drop any reference the agent cannot articulate.
   - **Anti-collage conditioning cap:** Attach **1 dominant image + at most 1 supporting image** per direction (only where the tool supports it and transmission is permitted), paired with explicit negative transfer (*"no picture frames, hands, or physical tables"*). Translate all other references into concrete visual-language descriptors (grid, paper grain, serif class, polarity, lighting angle—never vague mood adjectives).
3. **Unanchored generation:** By default, all three creative directions run in a fresh context receiving only `## Visual brief` + non-UI references—no current screenshot, no grayscale wireframe, no prior render, and no inherited layout instructions. `anchored: true` is an explicit logged opt-in for preservation-constrained work. Log exact inputs delivered per direction.
4. **Example directions for Renewed** (incorporating the rough-to-polished interaction):

| Direction | Cross-disciplinary reference material | Anchored? |
| --- | --- | --- |
| Natural history museum | Mineral specimen plates, archival photography, exhibition typography | No (default) |
| Luxury editorial | Jewelry print advertisements, fashion spreads, macro photography | No (default) |
| Lapidary workshop | Technical illustrations, cutting diagrams, artisan notebooks | No (default) |

5. **5-frame pre-selection funnel & development cap:**
   - Generate **3 distinct desktop primary compositions** using real short strings (all drawn text is provisional; copy is never extracted from renders).
   - Run a **requirement-coverage check** against `## Visual brief` (required controls present, content capacity, no invented features or facts). Reserve at most 1 regeneration for a coverage miss.
   - Generate **1 `375 px` portrait companion** each for the **top 2** directions, showing the critical intermediate state with space reserved for the longest real headline or caption (judged on composition only; live text wrapping is verified in Stage 4).
   - Present anonymous pairs to the operator (via UTP `judge` or an offline board) with a **`reject-both`** option. If both are rejected, record why and fall back to existing Stage 3 without further generation.
   - On the selected winner, spend **at most 3 development frames**: remaining target viewport plus at most 1 visually transformative state. **Never generate empty, error, or dense-table states.** The selected desktop frame is canonical; conflicts resolve toward it and `DESIGN.md`.
   - **Frame log:** Count every generated output including rejects (cap: 5 pre-selection + at most 3 development + 1 reserve).
   - Before freezing Stage 3B, verify that any source assets required by defining moves are actually obtainable.

### Stage 3B → Stage 3C: Frozen translation contract

Freeze both artifacts in `ux/<task>/art-direction.md` and `DESIGN.md` (`basis: proposed`; preserve any existing accepted D-16 baseline separately) **before writing UI code**:

1. **Signature-moves table** (with `frozen_at` timestamp; 3–5 rows, with **1–2 marked defining**):
   - Columns: `target crop path`, `intent`, `realization mode` (`css-native`, `real-asset`, `interactive-mechanism`, `discard`), `observable failure condition` (DOM-checkable bounds, computed sizes, or co-visibility where possible—no pseudo-precise eyeball raster ratios), `desktop rule`, `375 px rule`, and `technique or asset + fallback`.
2. **`DESIGN.md` (`basis: proposed`)**:
   - Tokens, tested loadable font stacks, verified WCAG contrast table (`>= 4.5:1` text, `>= 3:1` UI controls), spacing, layers/materials, responsive rules, and deterministic empty/error/loading states.
   - **Planned-divergence ledger:** Upfront list of WCAG adjustments, `>= 44 px` targets, keyboard focus rings, real copy wrapping, and any **pre-declared** stack limitations or asset downgrades.

### Stage 3C build order

1. Pin the canonical render and signature-move crops directly in the coding agent's multimodal context.
2. **Build the defining move's hardest transition first, in the real component**, on an isolated route with live text and real input (no throwaway static fidelity page).
3. Capture and inspect it side by side against its target crop.
4. Integrate into the application, recapture after integration, and take one self-check capture before Stage 4.
5. Copy always comes from `brief.md` and live data—never from rendered mockup text.

### Stage 4: Two-pass evaluation (separate fresh contexts, one shared repair batch)

No raw pixel/SSIM diffs and no numeric fidelity scores ([D-09](../decisions/0009-a-reviewer-score-is-a-signal-field-acceptance-is.md)).

- **Pass A — Blind usability & behavior:** Fresh evaluator **never sees** Stage 3A renders, design rationale, or the divergence ledger. Records findings before Pass B starts across: fresh-context walkthrough, `#6` behavioral checks, keyboard/focus, reduced motion, live desktop and `375 px`, forward/reverse/reset transitions (including verifying landmark registration and specimen identity on transitions that could otherwise lie), and the **held-out unseen fixture**.
- **Pass B — Paired-crop visual fidelity:** Separate fresh context receives paired target-vs-built crops at desktop and `375 px` for each signature move, plus the frozen planned-divergence ledger and realization modes. Outputs one cited verdict per move:
  - `preserved`
  - `planned-correction`: pre-listed in the divergence ledger → pass, do not revert.
  - `unintended-drift`: fix in the shared repair batch (including any `real-asset` move silently dropped to flat CSS).
  - `stack-limitation`: valid **only if declared before Stage 3C**. A post-hoc limitation on a defining move counts as `unintended-drift`.
- **Precedence & repair:** Both passes share the existing **single bounded repair batch**. Pass A always outranks Pass B; any fidelity repair that regresses Pass A is reverted. Record Pass A, Pass B verdicts, accepted/rejected directions, frame count, cost, elapsed time, and `decision: pending` in `comparison.json`. If target crops are missing, mark fidelity `unverifiable`.

## Storage and disk hygiene

Because mirrored workspaces such as `MyDocs` sync even gitignored directories to OneDrive without deleting:

- **Raw renders and iterations (always outside the repo tree):**
  - Windows: `%LOCALAPPDATA%\ux-recast\visuals\<project>\<task>\`
  - POSIX: `~/.cache/ux-recast/visuals/<project>/<task>/`
  - Override: `UX_RECAST_VISUALS_CACHE`
- **Tracked inside the project:**
  - `ux/<task>/art-direction.md` (run notes, reference ledger, prompt log, selection record, signature-moves table)
  - Small WebP signature-move crops under `ux/<task>/art-direction/crops/` (`<= ~300 KB` total per task) by default for personal/Lugos repositories so Stage 4 Pass B remains verifiable on clean checkouts; no full plates or contact sheets unless explicitly opted in.
  - **External-only crop toggle (for work / regulated repositories):** Projects can opt out of committing crops (`crops_in_repo: false` in project configuration / `--no-commit-crops` in Phase B) so signature-move crops stay strictly in the external cache outside the repository. On another host without that cache, Stage 4 Pass B records fidelity as `unverifiable`.
- **Project-local aesthetics:** Visual identity never travels across projects; only the `explore-visuals` methodology travels.

## Phase A pilot protocol (Renewed first)

Pre-register the experiment using the already-shipped `ux-recast/comparison@2` (`kind: "method"`) with `criteria.frozen_at` recorded before either arm runs.

- **Arms:**
  - **Arm I (image-first):** Full Stage 3A–3C workflow within the frame budget (5 pre-selection + at most 3 development + 1 reserve).
  - **Arm C (code-first control):** Existing Stage 3. Never sees Stage 3A concepts.
- **Shared controls across both arms:** Accepted rough-to-polished flow and `## Visual brief`, same reference ledger, same starting specimen assets, **same standalone-asset allowance** (both arms may generate standalone non-UI assets within budget, with every generated asset logged per arm for attribution), same stack and coding model, same **agent active-work time ceiling** (including research; excluding async idle wait and operator review time, with operator active review time reported separately alongside effort), and one repair batch. If a `3A → 2` back-edge revises the flow, both arms receive the revised flow before building.
- **Blind evaluation on built software:** Run both built arms on the **held-out unseen specimen** at desktop and `375 px` through the scripted sequence: rough, mid, polished, reverse, reset, keyboard-only, reduced motion. Present randomized, unlabeled built sequences to a judge uninvolved in concept selection; record **craft** and **task clarity** separately (ties allowed). Verify contrast, `>= 44 px` targets, focus, `#6` checks, landmark registration across rough → polished on the same stone, and `375 px` stone + control co-visibility independently against requirements.
- **Decision signals:**
  - **PASS** (proceed to Phase B skill-only trial for creative scope): Arm I wins on craft, loses no task clarity, preserves every defining move (`preserved` or `planned-correction`), has zero behavioral or accessibility regressions vs Arm C or requirements, and stays within the frame budget and time ceiling.
  - **ADJUST:** Pass B shows a defining move lost to `unintended-drift`. Make one Stage 3B translation revision and retest on a fresh specimen/screen; do not add generation machinery.
  - **DROP** (keep code-first Stage 3): Faithful tie or loss on craft, failed ADJUST retry, or Arm I requires more than one repair batch due to regressions.
  - **INCONCLUSIVE:** Missing crops, judge verdict, or effort log—never counts as a pass.
- **Transfer test (only after a Renewed PASS):** Run the same two-arm protocol on **Dias** (`Trails → Board → ← TRAILS` with live row insertion), verifying identity, keyboard focus, and retained filter separately. A loss sets utilitarian apps to skip-by-default while preserving creative scope; a win keeps utilitarian apps opt-in.
- **Deliverable:** `docs/evidence/explore-visuals-pilot.md` recording run notes, reference ledger, frame log, selection, signature-moves table, Pass A and Pass B results, judge verdicts, effort, and observed failure modes.

## Contingent follow-on phases

- **Phase B (only after a Phase A PASS):** Add `skills/explore-visuals/SKILL.md`, `agents/openai.yaml`, templates (visual brief, reference ledger, signature-moves table), links from `skills/improve-ux/SKILL.md` and `docs/playbook-improve-ux.md`, and add `explore-visuals` to `skills sync` (`#7`) and `doctor`.
- **Phase C (only after repeated unmet need is demonstrated):** Add a lean `art-direction@1` schema covering only fields actually consumed, a `ux-recast compare` target-vs-built crop view, and (if repeated research cost is proven) a model-ID + contradiction-triggered prompting guide cache.

## Settled operator decisions (2026-12-17)

1. **Time ceiling & operator selection time:** The Phase A time ceiling measures **agent active-work time only** (excluding asynchronous idle wait—such as overnight UTP review—and operator review minutes). Operator active review time for Arm I direction selection is recorded separately in the `comparison@2` effort section so the craft gain can be weighed against human review minutes.
2. **Standalone asset allowance:** **Allow both arms** (Arm I and Arm C) to generate standalone non-UI assets within budget, logging every generated asset per arm for attribution.
3. **Signature-move crop retention:** **Commit crops by default** (`~300 KB` WebP under `ux/<task>/art-direction/crops/`) for Lugos/personal projects so Stage 4 Pass B stays verifiable across clean checkouts, and include an explicit **project-level toggle** (`crops_in_repo: false` / `--no-commit-crops`) so work or sensitive repositories can keep crops external-only in the out-of-repo cache.
