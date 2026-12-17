# Dias Phase A focus-return spike (2026-12-17)

Observed on Dias commit `24fca66` at `1280×800` in Chromium using the isolated Playwright spec `dias/e2e/trails-return-focus.spec.ts` against Dias's local fixture server (`apps/host/dist/main.js`) with mocked `/api/v1/trails` and `/api/v1/trails/handoffs` feeds.

## Setup and journey

1. Loaded `/?surface=mimo-main&view=trails` with 9 objectives (8 with `saved` handoffs, 1 `missing`) and activated the **Handoff available** filter (8 rows visible).
2. Focused objective `key-ux-continuity-beta` (*UX Continuity Audit — Pair B*, index `5`) and pressed `Enter` to open its detail, then focused its `Board: atlas` link and pressed `Enter`.
3. While on `BOARD`, inserted a newer eligible objective `key-ux-continuity-new` into the mocked feed above `key-ux-continuity-beta`.
4. Activated `← TRAILS` via keyboard `Enter` and waited for `TRAILS` (`aria-pressed="true"`), the objective heading (`UX Continuity Audit — Pair B`), and the newly inserted row (`key-ux-continuity-new`) to render.

## Observed trace

- **Row order shifted:** `key-ux-continuity-beta` moved from index `5` to index `6`.
- **Existing visual/selection assertions still pass:** `TRAILS` tab `aria-pressed="true"`, heading `UX Continuity Audit — Pair B` visible, and `pressed_key` on the list button remained `"key-ux-continuity-beta"`.
- **Real keyboard focus was lost (`fail`):** `document.activeElement` dropped onto `<body>` (`focused_key: null`, `active_tag: "body"`, `on_body: true`).
- **Filter state also reset:** `Handoff available` reverted to `aria-pressed="false"` (`filter_preserved: false`), causing the non-handoff row `key-ux-no-handoff-1` to reappear.

## Consequence for #6

This confirms a genuine, undetected keyboard-focus return failure in Dias that passes existing E2E checks—and validates why the [cross-project checks design](../plans/cross-project-checks.md) uses `ux_recast.evidence.focus_probe` plus a decoy `aria-pressed` DOM challenge rather than trusting selection attributes. Fixing Dias's Trails focus/filter restoration remains a separate product change in Dias.
