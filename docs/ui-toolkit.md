# UI toolkit

Start with the moment that breaks down. When a person taps Export twice, can they tell the first request started? Would a steady label and a status line fix it? Compare those with the button changing into a progress indicator. If the service only reports "started" and "done", use those states and omit the percentage.

## Browse or pull one example

With this version of UX Recast installed, run these commands from any directory.

```sh
ux-recast toolkit list
ux-recast toolkit search "people keep tapping Export twice" --surface web
ux-recast toolkit show button-to-progress
ux-recast toolkit export button-to-progress --out export.html
ux-recast toolkit gallery --out toolkit.html
```

- **Browse** by opening `toolkit.html` locally. Type a keyword, select a pattern and try it. Use **Reduce motion** to preview the fallback, **Restart** to reset the demo and **Source** to see the original fragment. A system preference for reduced motion takes priority. Append a fragment such as `#liquid-heart` to open a specific example.
- **Search** returns up to five JSON candidates. The CLI ranks names, families, keywords and use cases with the same local search as the design reference reader. Other surfaces return an empty result with `skipped: "surface"`. Search never runs the example.
- **Reuse** the `source` field from `show` for an HTML fragment, or open the standalone page from `export`. Both file commands require a new output path. The examples run with plain HTML, CSS and JavaScript. No server or external assets are needed.

The [catalog](../skills/explore-interactions/references/toolkit.json) travels with the synced interaction guidance. The CLI package carries the executable examples. No command applies a change to your application or promotes a suggestion to a review rule.

## Decide whether to keep it

| Family | Examples | What to check |
| --- | --- | --- |
| Feedback | Button to progress, skeleton handoff, toggle squash, hold to confirm | Can someone tell what happened, interrupt it and recover? |
| Orientation | Tab pill glide, origin-aware menu, search expand | Can someone track the selected view and return to where they started? |
| Expression | Magnetic button, velocity tilt, liquid heart | Does the action work equally well without motion, dragging or hover? |

During exploration, compare the proposed behavior with its `baseline` and read `avoid`. When building an accepted direction, use the product's own controls, copy, tokens and state. Replace simulated jobs and local changes with real events, including failure and cancellation. Try the `check` in the actual flow with keyboard, touch and reduced motion. Record the observed result separately. The examples are design proposals.

## Add a pattern

1. Add a record to [toolkit.json](../skills/explore-interactions/references/toolkit.json) with a unique lowercase ID. Use task failures as keywords. Include a simpler alternative, constraints, accessible behavior, reduced motion, a demo instruction and a concrete product check.
2. Write a matching [assets/toolkit](../skills/explore-interactions/assets/toolkit) fragment named `<id>.html`. Scope the styles to the control and keep scripts local to the instance. Use the existing `(prefers-reduced-motion: reduce)` or `(prefers-reduced-motion: no-preference)` queries so the gallery can preview the fallback. Keep the example self-contained. Treat fragments as executable code during review.
3. Add an interaction test and regenerate the packaged files from the repository root. The gallery and CLI use the same catalog. Leave generated copies under `src/ux_recast/skill_data` to the sync script.

```sh
python scripts/sync_skill_data.py
python scripts/sync_skill_data.py --check
python -m pytest -q tests/test_toolkit.py tests/test_toolkit_web.py tests/test_skills_sync.py tests/test_package_data.py
```

The browser tests use the optional Playwright dependency and Chromium. The wheel tests use the development dependencies.

## Origin

The initial ten interaction ideas came from a screenshot of @theecommguy's “10 High Craft Transitions AI Won’t Do Unless You Ask”. The examples, timing and guidance were written for this repository under its [Apache 2.0 license](../LICENSE). The screenshot, creator assets and third-party implementations are excluded.
