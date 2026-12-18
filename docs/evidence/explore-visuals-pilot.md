# `#8` (`explore-visuals`) Phase A Controlled Pilot Evidence — Renewed Works

**Date:** 2026-12-18  
**Plan:** [docs/plans/explore-visuals.md](../plans/explore-visuals.md) (`f3550ed`)  
**Target repository & branch:** `renewed-project-works/renewed-works` · `pilot/explore-visuals-phase-a` (final verdict commit `35afe64`; implementation baseline `771e7cf` vs `e26648d`)  
**Pre-registered comparison record:** `renewed-works/ux/gemstone-showcase/comparison.json` (`ux-recast/comparison@2`, `kind: "method"`, `criteria.frozen_at: 2026-12-18T05:45:00Z`, validated via `ux-recast validate comparison`)  
**Phase A Verdict:** **`PASS`** (`decision: "accept"`), **with Phase B paused** pending a dedicated UTP visual-comparison viewer and instruction-framing improvement pass in the `utp` workspace.

---

## Executive Summary

In a controlled two-arm pilot on Renewed Works' rough-to-polished gemstone inspection flow—judged blindly on **built software** using an **unseen held-out specimen** (`specimen-citrine-02`, Bahia Citrine, Emerald Step Cut, `18.6 → 5.9 ct`, `32%` yield) excluded from all image-generation prompts—the image-first arm (**Arm I**, Stage 3A–3C) beat the fresh-context code-first control (**Arm C**, existing Stage 3):

- **Blind built-software verdict (`V-20261218-45b0a046`):** Arm I (`Candidate B`) won **`5 / 5`** vs Arm C (`Candidate A`) **`3 / 5`**. Operator verbatim note: *"mobile is too crowded on A, too boxy as well."*
- **Fidelity & usability:** Independent blind Pass A usability found `0` blocker and `0` major defects on either arm. Independent Pass B paired-crop fidelity initially caught `Move 01` procedural SVG `unintended-drift` (including a broken highlight shard and flat olive palette on the unseen Emerald Step Cut), which was resolved within the single allowed bounded repair batch (`771e7cf`) to **`0` remaining `unintended-drift`** across all four signature moves (`Move 01: planned-correction`, `Move 02: planned-correction`, `Move 03: preserved`, `Move 04: preserved`).
- **Automated parity (`verify-both.json`):** Both arms passed TypeScript (`tsc --noEmit`), WCAG contrast (`≥ 9.15:1` Arm I / `≥ 10.09:1` Arm C, `0` below `4.5:1`), `44 px` touch targets across all 6 controls on desktop and `375 × 812` mobile, keyboard sweep + `Enter` + `:focus-visible`, `prefers-reduced-motion`, zero console/page errors, zero prices, and held-out Bahia Citrine rendering with zero hardcoded Amethyst leaks. Arm I placed mobile controls `111 px` higher above the fold (`526.5 px` vs `637.6 px`, both within `812 px`).
- **Budget & time:** Arm I used `7 / 9` Stage 3A frames (`5/5` pre-selection, `2/3` development, `0/1` reserve) and ~`27.0 min` active agent time; Arm C used `9.7 min` active agent time; both stayed well under the `90 min` per-arm ceiling with `0` standalone non-UI assets generated. Operator active UTP review time was logged separately (`6.0 min` total across Stage 3A + Stage 4).
- **Why Phase B is paused despite `PASS`:** Two real UTP comparison-tool friction points surfaced during this trial (unreadable ~280 px preview thumbnails requiring an emergency UTP viewer patch `602db35`, plus awkwardness in how UTP structures and instructs multi-criteria visual comparisons). Before building the Phase B `explore-visuals` skill or running the utilitarian Dias transfer pilot, Matt opted to spin off a dedicated UTP visual-comparison & instruction improvement pass in the `utp` workspace.

---

## Settled Pilot Controls & Isolation

1. **Time ceiling:** Shared `90 min` agent active-work ceiling per arm (including research; excluding async idle wait and operator review time, with operator UTP review duration logged separately).
2. **Standalone assets:** Both arms were allowed standalone non-UI assets within budget, logged per arm for attribution (`0` used by Arm I beyond Stage 3A mockups; `0` used by Arm C).
3. **Crop storage & disk hygiene:** Raw Stage 3A PNGs and Playwright build captures lived exclusively outside `MyDocs` under `%LOCALAPPDATA%\ux-recast\visuals\renewed-works\gemstone-showcase\`. Next.js runtime/build lived under `%USERPROFILE%\.cache\renewed-works\runtime\`. Only `art-direction.md`, `DESIGN.md`, and 4 WebP signature-move crops (`68.2 KB / 300 KB` cap) were committed under `renewed-works/ux/gemstone-showcase/art-direction/crops/` (with `crops_in_repo: false` documented for work repos).
4. **Control isolation:** Arm C ran in a fresh subagent session (`e1670d71-3883-41a1-b59a-753b5dd39d0b`) receiving only `flows.md`, `task.json`, `pilot-specimens.ts`, and Renewed Works brand rules, with zero access to Stage 3A renders, `art-direction.md`, or Stage 3B crops.
5. **Production safety:** Synthetic pilot fixtures (`specimen-amethyst-01`, `specimen-citrine-02`) stayed isolated in `apps/web/src/lib/pilot-specimens.ts` and `/pilot/arm-{i,c}`; `PUBLIC_GEMSTONES` was untouched.

---

## Stage 3A: Run Notes, Reference Ledger, Funnel, and Blind Selection

- **Host tool & model:** Antigravity built-in `image-generator` subagent (Nano Banana; `lugos_media` on `3060pc` returned `502 No route to host`).
- **First-party prompting guidance checked (2026-12-18):** Google Gemini / Nano Banana guidelines (`ai.google.dev` / `blog.google`): concrete visual attributes, explicit flat-on digital web interface framing, back-to-front spatial layering, exact HEX color obedience (`#0D1B2A`, `#1D6A8A`, `#C8E6F0`, `#D4622A`), named typography (Cormorant Garamond, Inter), positive framing, zero legacy diffusion tag-soup (`8k`, `octane`), zero WCAG numbers or HTML widget names.
- **Observed vs documented behavior:** Strong exact-HEX obedience, clean serif/tabular glyph rendering, and tight desktop→mobile cohesion when passing the generated desktop frame as a style anchor for the `9:16` portrait companion. Still capable of inventing unbriefed chrome (caught in Direction 3 below).
- **Open-access reference ledger (`9` items, inspection gate passed):** All 9 Wikimedia Commons / Internet Archive references (`R1`–`R9` in `renewed-works/ux/gemstone-showcase/art-direction.md`) were downloaded externally and visually inspected with explicit *borrow X* / *exclude Y* entries across Natural History Museum (`R1`–`R3`), Luxury Editorial (`R4`–`R6`), and Lapidary Workshop (`R7`–`R9`). All 3 directions were unanchored (`anchored: false`).

### Frame Log (`7 / 9` Total: `5/5` Pre-Selection + `2/3` Development + `0/1` Reserve)

| Frame | Direction | Viewport | State | Coverage Check | Disposition |
| --- | --- | --- | --- | --- | --- |
| `F01` | D1 · Natural History Museum (*Archival Specimen Plate*) | Desktop (`16:9`) | `50%` Preform | **PASS** | Advanced to Top 2 |
| `F02` | D2 · Luxury Editorial (*Parisian Vitrine*) | Desktop (`16:9`) | `50%` Preform | **PASS** | Advanced to Top 2 (Canonical) |
| `F03` | D3 · Lapidary Workshop (*Optical Drafting Sheet*) | Desktop (`16:9`) | `50%` Preform | **FAIL** — invented unbriefed machine telemetry (`INDEX: 96 // SPEED: 1800 RPM // WATER DRIP: 1.5 L/H // BENCH ID: FACET-04`) | Eliminated at coverage gate |
| `F04` | D1 · Natural History Museum | Mobile (`9:16`) | `50%` Preform | **PASS** | Paired into UTP `judge` |
| `F05` | D2 · Luxury Editorial | Mobile (`9:16`) | `50%` Preform | **PASS** | Paired into UTP `judge` |
| `F06` | D2 · Luxury Editorial (winner) | Desktop (`16:9`) | `0%` Rough | **PASS** | Development frame `1/3` |
| `F07` | D2 · Luxury Editorial (winner) | Desktop (`16:9`) | `100%` Cut | **PASS** | Development frame `2/3` |

### Stage 3A Blind Selection Gate (`V-20261218-4a2fba90`)

- **Winner:** `Candidate A` -> **Direction 2 — Luxury Editorial (*Parisian Vitrine*)** (`page_response_ms: 257,382 ms` / `~4.3 min`, `repeat_test: true`, `feedback: "wrong_options"`).
- **Operator verbatim feedback:** *"I don't understand why we would be proposing one light theme and one dark theme with two different sets of content. It makes judging stupid. There's things that I like better on B but the modern typography is not the right direction."*
- **Observed failure mode #1 (mandatory Stage 3A rule fix):** Leaving surface polarity (`light` vs `dark`) in `NOT-fixed` and allowing nav/field labels to drift slightly across competing directions confounded visual craft with theme polarity and IA. Any future `explore-visuals` brief must **freeze exact verbatim field keys/navigation items across all directions** and **hold primary theme polarity constant** unless polarity itself is the variable under test.

---

## Stage 3B Frozen Signature-Moves Contract & Stage 4 Evaluation

Frozen before Arm I code (`12fbfe3`, `2026-12-18T06:29:00Z`) alongside `DESIGN.md` (`basis: proposed`, verified WCAG table `5.05:1–16.66:1`, planned-divergence ledger `PD-01..PD-06`) and 4 WebP crops (`68.2 KB` total):

| Move | Defining? | Crop (`art-direction/crops/`) | Pre-Repair Pass B | Post-Repair Pass B | Notes |
| --- | --- | --- | --- | --- | --- |
| `Move 01` · Luminous specimen inside stationary Ice rough contour | **Yes** | `move-01-specimen-chamber.webp` | `unintended-drift` | **`planned-correction`** (`PD-04`) | Repair removed spoke seams, stray Amethyst dots, dangling leader, and Citrine bevel shard/muddy palette; added smooth Catmull-Rom double-line Ice ghost contour, 50% preform shoulder, and luminous honey-gold step facets. |
| `Move 02` · Hairline optical crossfade rail & hollow Ember diamond bezel | **Yes** | `move-02-optical-rail.webp` | `planned-correction` | **`planned-correction`** (`PD-01..03, PD-06`) | Whisper-thin `0%/50%/100%` ticks added in repair; zero fidelity regression. |
| `Move 03` · Hushed Parisian gallery provenance plaque | No | `move-03-editorial-plaque.webp` | `preserved` | **`preserved`** | Cormorant italic display + tabular Inter ledger, zero boxes or prices. |
| `Move 04` · `375 px` mobile specimen + control co-visibility | No | `move-04-mobile-co-visibility.webp` | `preserved` | **`preserved`** | All 6 mobile controls `≥ 44 px`, controls end at `526.5 px <= 812 px`, `0` overflow. |

- **Pass A (fresh blind usability, `1e6ea78d-4a3a-4184-b4f3-08d89b1a7f9c`):** `0` blocker / `0` major defects on both arms; 4 minor defects on Arm I (landmark glyph mismatch, missing 50% preform silhouette, faint 0% track, missing `Pilot Specimen` disclosure) and 3 Playwright harness gaps (`:focus-visible`, keyboard `Enter`, mobile `44 px` bounds) were all resolved in the single repair batch and re-verified (`verify-both.json`).
- **Pass B (fresh paired-crop fidelity, `0dff8e38-2895-4fd3-b065-a72e88da7ffb`):** Proved the value of separating Pass B from Pass A and checking the unseen held-out specimen—without Pass B, procedural SVG breakdown on the unseen Emerald Step Cut would have shipped into judging.

---

## Final Built-Software Blind Judge Verdict (`V-20261218-45b0a046`)

| Candidate (Randomized) | Unsealed Identity | Rating | Automated Checks (`verify-both.json`) | Mobile Control Bottom (`375 × 812`) |
| --- | --- | --- | --- | --- |
| `Candidate A` | **Arm C** · Code-first control (`e26648d`) | `3 / 5` | 100% pass (`min 10.09:1`, 6/6 desktop & mobile `44 px`, `0` errors) | `637.6 px` |
| `Candidate B` (**Winner**) | **Arm I** · Image-first `explore-visuals` (`771e7cf`) | **`5 / 5`** | 100% pass (`min 9.15:1`, 6/6 desktop & mobile `44 px`, `0` errors) | **`526.5 px`** |

- **Operator verbatim note:** *"mobile is too crowded on A, too boxy as well"*
- **Operator active review time (`page_response_ms`):** `100,276 ms` (`~1.7 min`).

---

## Effort Summary

| Category | Active Time | Ceiling / Notes |
| --- | --- | --- |
| **Arm I active agent work** (Stage 3A research/refs/7 frames + Stage 3B contract/crops + Stage 3C build + 1 bounded repair batch) | `~1,620 s` (`~27.0 min`) | Under `90 min` ceiling (`7/9` frames, `0` standalone non-UI assets; excludes UTP viewer detour & idle wait) |
| **Arm C active agent work** (fresh blind subagent) | `584 s` (`9.7 min`) | Under `90 min` ceiling (`0` standalone non-UI assets) |
| **Stage 4 independent audits** (Pass A + pre/post-repair Pass B) | `~300 s` (`~5.0 min`) | Two separate fresh contexts |
| **Operator active UTP review time** (logged separately) | `357.7 s` (`~6.0 min`) | Stage 3A `257.4 s` (`V-20261218-4a2fba90`) + Stage 4 `100.3 s` (`V-20261218-45b0a046`) |

---

## Observed Failure Modes, Limitations, and Next Prerequisite

1. **Observed failure mode #1 — Stage 3A polarity & IA confound:** Unconstrained light-vs-dark polarity and copy/nav drift made Stage 3A blind selection frustrating (`wrong_options`). Fix: lock verbatim field keys, nav items, and primary polarity across competing directions before generating.
2. **Observed failure mode #2 — Procedural SVG generalization drift on unseen shapes:** Arm I's initial SVG renderer looked acceptable on Portuguese Round Amethyst but suffered a bevel shard and flat olive-khaki palette on the unseen Emerald Step Cut Citrine. Stage 4 Pass B + held-out specimen inspection caught it cleanly before judging.
3. **Observed failure mode #3 — UTP visual comparison ergonomics & comparison instructions:**
   - UTP originally displayed blind `judge` previews at ~280 px side-by-side (too small to judge typography/layout), requiring an emergency UTP patch (`mdn87/utp` commit `602db35`: wide stacked viewer + fullscreen A/B lightbox) mid-pilot.
   - Even after `602db35`, Matt flagged that UTP needs a dedicated improvement pass in the `utp` workspace—both polishing the large visual comparison viewer and improving how UTP frames and instructs reviewers on multi-criteria visual comparisons (e.g. structured craft vs clarity prompts, multi-state views instead of stitched contact sheets, and guardrails against confounded options).
4. **Limitation — single operator & single creative project:** The same human operator voted on both Stage 3A selection and Stage 4 blind built software (still blind to Candidate A/B mapping on an unseen specimen), and this pilot only tested a creative redesign. Utilitarian transfer (Dias `Trails → Board → Trails`) and Phase B `explore-visuals` skill authoring remain **paused** until the UTP comparison improvement pass completes.
