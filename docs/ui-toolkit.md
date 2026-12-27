# UI toolkit

Start with the moment that breaks down. When a person taps Export twice, can they tell the first request started? Would a steady label and a status line fix it? Compare those with the button changing into a progress indicator. If the service only reports "started" and "done", use those states and omit the percentage.

## Start with a task

```sh
ux-recast toolkit suggest "inspect dependencies" --out review.html
ux-recast toolkit suggest "reverse preview" --gallery review.html
ux-recast toolkit suggest "select a range in a tree" --surface mobile
```

The offline shortlist contains up to three comparisons. Each names the exercise, its task, the simpler version, what the enhancement changes, why to try it, when to skip it, recovery and a check you can observe. The two web links open exactly that exercise on each side. Use `--out` to create a new gallery or `--gallery` to reuse a byte-identical gallery. With neither option the command writes nothing and returns relative links plus the command to create `gallery.html`. Other surfaces get written guidance. A miss, guide or caution produces no comparison.

During Redesign stage 2, compare the options before committing to a design. Keep the selected and rejected options in the flow notes and keep them out of the fresh walkthrough. Suggestions are hypotheses. Check the actual product before deciding that one helped.

For an optional second opinion, run `ux-recast toolkit suggest "inspect dependencies" --gallery review.html --autowork .` from the intended Git root with the optional MCP client and `lugos-mcp` installed. This explicitly requests one read-only Autowork comparison. The request names that workspace and sends synthetic catalog choices. It leaves the raw search phrase, files and session history out of the prompt. Autowork can choose a candidate and starting variant. It cannot change the supplied checks or insert links. An unavailable service, hold or unusable reply leaves the local ordering intact. An unknown outcome needs a run lookup before any retry. Neither discovery nor a walkthrough runs automatically.

## Compare two working approaches

```sh
ux-recast toolkit gallery --view scenarios --out library.html
ux-recast toolkit search "keyboard focus returns to same row after insertion" --view scenarios
ux-recast toolkit search "filter queue jobs by waiting minutes" --view scenarios
ux-recast toolkit search "which corner was cut away" --view scenarios
ux-recast toolkit show focus-flow --view scenarios --by-source
ux-recast toolkit list --view scenarios --by-source
ux-recast toolkit list --view scenarios --family Data
ux-recast toolkit export return-to-record --view scenarios --out record-pair
ux-recast toolkit verify --in record-pair
ux-recast toolkit verify
```

Open `library.html` locally. Every interactive comparison starts with Plain. Use **Step** for a single event or **Play** for the sequence. Pause playback to try a control yourself. Switch variants to reconstruct the same point in the other version. Replay repeats recorded actions from the seed. Reset discards the run. The event history and current state use synthetic data. A system request to reduce motion takes precedence.

In **Return to a record**, open B, insert another record and return. Try the explicit link and browser Back separately. Check the filter, matching keys, focused control, visible position and the next Enter press. Delay the reply and change the filter. A response to the old query should leave the new one alone. In **Action feedback**, press Export twice, interrupt the job and reconcile the result before retrying. Check the count of requests and writes beside the reported progress.

In **Filter a queue by wait time** (`linked-queue-range`), enter 5 and 15, then Apply. B, C and D qualify. E waits exactly 15 minutes and falls outside the range. Sort by longest wait and check that both ten-minute jobs remain. Enhanced adds a draggable range, tap controls and keyboard handles. Change a handle with the arrows, then press Enter to apply or Escape to discard. The counts and table reflect the last applied range throughout.

In **Inspect a specimen before and after cutting** (`specimen-inspection`), compare Flint and Jasper from Front. Flint loses L1 and Jasper loses L4. Select L3 and choose Side to see why a hidden seam differs from a removed corner. Enhanced lets you rotate both stages together, then return to the same named view and landmark. Plain always uses named views. The original drawings share a coordinate system and illustrate the task without making physical measurements.

### Four more tasks to try

- **Inspect dependencies** in `canvas-navigation`. Select Build. Brief and Assets are its prerequisites, Package and Test depend on it, and Deliver is affected indirectly. Try **What if I remove this?** and the optional return edge. The lists and the arrows describe the same immediate neighbors. The simulation never removes data. Open Recovery cases to hide Package or test invalid edges. The diagram and lists exclude missing endpoints and self-loops.
- **Reverse a preview** in `inline-preview`. Open North pier, close it and choose South inlet during the transition. Escape should return focus to South inlet. Enhanced retargets the current visible panel. Reduced motion makes the same change immediately.
- **Tree navigation** in `tree-navigation`. Select Apricot, collapse P and select through Berry. The range starts at P. Expand Q, close it and try the delayed reply. Reopen Q and try Fail followed by Retry. Plain uses controls in a list. Enhanced also supports arrows, type-ahead and Shift with arrows.
- **Responsive board** in `responsive-board`. Narrow the window, move B after C, then widen it. Only B and C swap positions. Enhanced adds four columns when there is space and an optional drag handle. Escape cancels a drag. Undo reverses the last committed edit. Nothing is saved.

The gallery updates the bookmark after a search or selection. Reopening it starts the selected task from its initial state. Use the exercise picker to keep the original canvas and inline preview tasks available. To share the other tasks, append `#canvas-navigation/enhanced/dependencies` or `#inline-preview/enhanced/retarget` to the gallery URL. For a standalone pair use `enhanced.html#dependencies` or `enhanced.html#retarget`. Each exercise has its own checks and state transitions. Guided playback keeps focus on the playback controls. Direct interaction uses the example's focus rules.

### Inventory and verification

The [catalog](../skills/explore-interactions/references/scenarios.json) has eight families, 30 comparisons, four guides and two cautions. Two of the comparisons offer a second exercise, for 32 playable tasks. Thirty upstream skills appear in the pinned README. Two more files, `breadcrumb-trails` and `icon-morphs`, are in the same tree. Multiple sources share examples. For instance, one sortable table tests identity, numeric formatting and typography. Direct lookup and browsing expose cautions about cursors and glass. Ordinary recommendations omit them.

Use `--surface desktop`, `mobile`, `cli`, `tui` or `custom` for transferable guidance. The written state tables and alternative controls do not prove native or physical-device behavior. An export for a non-web surface, guide or caution contains only documentation, checks, credits and a descriptor. For web comparisons it also includes `plain.html` and `enhanced.html`. Open either directly from disk.

**Verification.** A trusted local installation checks the file set, paths, sizes and digests, then reproduces the export from that revision. Verification checks integrity only. Browser behavior and user outcomes require separate evidence. Revisions 3 and 4 write `ux-recast/scenario-export@2`. Its descriptor binds the catalog, ledger, renderer assets, relevant source records and complete file set. Frozen descriptor hashes for [revision 1](../skills/explore-interactions/assets/comparisons/verified-v1.json), [revision 2](../skills/explore-interactions/assets/comparisons/verified-v2.json) and [revision 3](../skills/explore-interactions/assets/comparisons/verified-v3.json) cover every earlier entry and surface. This catches changes even when the descriptor has also been rewritten. An unknown revision can only establish internal consistency. Verify never runs supplied HTML. Keep older wheels for reproducing older exports. Choose a new destination every time. Export refuses to replace existing files.

**Catalog versions.** The reader retains the original inventory checks for `ux-recast/scenarios@1`. Revisions 2 through 4 use `ux-recast/scenarios@2` and a release ledger. List each original entry and its kind under `ledger.authored`. External pins must also agree with their reviewed repository, license, notice and destination in `ledger.references`. Original examples can have an empty source list. Register each new executable factory in `toolkit_artifacts.GROUPS`, run `python scripts/sync_skill_data.py` and verify the packaged gallery and exports. Changing the catalog alone cannot add executable code.

**Search.** The CLI and gallery share normalized terms, task groups, exclusions and scoring. Exact IDs, titles and source slugs resolve directly. Related intents need distinct concepts and enough supporting evidence. Ranked suggestions are deduplicated by destination, ordered by score and then ID, and capped at five. Exact lookups return all matches. A shared source has a sorted list of distinct IDs in both its `destination` field and the ledger. Use `show --view scenarios --by-source KEY` to see them and `export --view scenarios --by-source KEY --destination ID --out DIR` to export one. Try “filter coffee beans” for an abstention. A miss stays local. It cannot trigger Deft or the separate CSV guidance reader.

## Keep leads separate from accepted examples

```sh
ux-recast toolkit gap --topic list-return --surface web --out local-gap.json
ux-recast toolkit import-leads --in leads.json --out checked-leads.json
ux-recast toolkit discover --provider deft --topic list-return
ux-recast toolkit refresh --in reviewed-pack --out proposal
```

A gap is a private note. Imported leads must use `ux-recast/leads@1` with `review` set to `unreviewed` and a `leads` array. Each record has a name, canonical HTTPS Deft directory URL, a supported public query and a UTC retrieval time or null. Normalizing a lead never adopts it. The gallery, skill sync, ranking and review process do not consult these files.

**Discovery is optional.** The command above only previews the public destination, exact topic mapping and connection metadata. Sending requires the separate `--enable` switch plus `--confirm` with the code for that preview, valid for five minutes. The adapter permits one logical `search_skills` call to `https://usedeft.dev/mcp`. It allows five seconds, 256 KiB including protocol overhead, five results and 800 bytes of saved lead text. It will not use credentials, retry, redirect, retrieve a skill or follow links. Use `--out` only to save a new unreviewed list. If connectivity, consent or the provider is missing, continue locally.

**Refresh works offline.** Start with a separate AETA review of complete immutable files. Check the original repository and commit independently. A pack can verify its included bytes against its declared tree, but it cannot prove that the tree belongs to the claimed commit. The [pack format](../src/ux_recast/toolkit_maintenance.py) defines `pack.json`, complete files, the previous text for changed sources, rights, notices and per-file review decisions. Review the proposed changes, held items, diffs and rollback copy. A candidate is input to a repository change. Confirm the intended behavior, update affected examples and evidence revisions, regenerate data, test the wheel and preserve the last verified release. Never promote a returned instruction or execute upstream code.

For a reviewed multi-file refresh, `ux-recast/source-pack@2` updates existing references in one ledger group. An independent local review must bind the exact input before refresh. Record the SHA-256 of the raw `pack.json` bytes as `reviewed_pack.manifest_sha256` in the group's trusted ledger, along with `revision`, `keys` and `license_sha256`. Check the commit and rights during that review. The adapter never fetches a commit. The shipping catalog grants no such refresh by default.

The scoped tree lists exactly the license, any notices and reviewed files. Each record names its existing destination or destinations. No README or special filename is required. File bytes, tree blobs, prior text, warnings and decisions are checked individually. Identical files retain separate provenance. The candidate drops the consumed review pin and the rollback copy keeps the original ledger. New references still require an explicit catalog review.

In the original `source-pack@1` adapter, when two files have the same bytes, refresh checks every review before choosing a candidate. An accepted pin takes precedence. Among eligible new copies, the lowest key wins regardless of input order. A rejected, deferred or mismatched review keeps its disposition. If the proposed catalog fails validation, inspect the warning and rollback copy before changing the reviewed inventory.

## Original single examples

With this version of UX Recast installed, run these commands from any directory.

```sh
ux-recast toolkit list
ux-recast toolkit search "people keep tapping Export twice" --surface web
ux-recast toolkit show button-to-progress
ux-recast toolkit export button-to-progress --out export.html
ux-recast toolkit gallery --out toolkit.html
```

- **Browse** by opening `toolkit.html` locally. Type a keyword, select a pattern and try it. Use **Reduce motion** to preview the fallback, **Restart** to reset the demo and **Source** to see the original fragment. A system preference for reduced motion takes priority. Append a fragment such as `#liquid-heart` to open a specific example.
- **Search** uses the same task matcher within the original ten examples and keeps the original JSON fields. Other surfaces return an empty result with `skipped: "surface"`. Search never runs the example.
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

For the full library, update the source ledger, entries, state tables, checks, search intents and exclusions together. Register a first-party comparison in the appropriate [comparison module](../skills/explore-interactions/assets/comparisons) using the same seed and event names on both sides. Keep guide and caution entries inert. Update release inventory checks when intentionally changing coverage. Run `python -m pytest tests -q` with Playwright Chromium installed and `UX_RECAST_BROWSER_TESTS=1` for browser verification.

For compatible single-pattern exports, also do the following.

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

The comparisons and teaching material are original UX Recast work. The [pinned design references](https://github.com/batuhankarasakal/Skills/tree/d8a6fce388d52d30c88a4e5844d225111c826bb8) are by Batuhan Karasakal. The [MIT notice](../skills/explore-interactions/references/batu-license.txt) accompanies the references and exports. Deft is an optional directory. A directory listing provides no redistribution rights.

The initial ten interaction ideas came from a screenshot of @theecommguy's “10 High Craft Transitions AI Won’t Do Unless You Ask”. The examples, timing and guidance were written for this repository under its [Apache 2.0 license](../LICENSE). The screenshot, creator assets and third-party implementations are excluded.
