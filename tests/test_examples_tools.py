"""Chromium checks for the layout and manipulation comparisons.

The harness only mounts one example and records events. Expected values live here, so an
example cannot pass by printing its own success message.
"""
import json
import os
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parents[1] / "skills/explore-interactions/assets/comparisons/tools.js"
IDS = ["request-fit", "split-view", "velocity-tilt", "draft-commands", "canvas-navigation", "selection-align"]
VARIANTS = [False, True]
HARNESS = r"""
window.defs = {};
window.register = (id, make) => { defs[id] = make; };
window.mount = (id, enhanced, seed = [], options = {}) => {
  window.demo?.abort.abort();
  const host = document.querySelector('#host');
  host.replaceChildren();
  const root = document.createElement('div');
  host.append(root);
  const abort = new AbortController(), events = [], reports = [];
  let replaying = false, ready = false, acting = false;
  const apply = (action, value) => { acting = true; try { made.act(action, value); } finally { acting = false; } };
  const emit = (action, value = null) => {
    if (!ready || acting) throw Error('emit during init or act: ' + action);
    const copy = JSON.parse(JSON.stringify(value));
    events.push([action, copy]);
    apply(action, copy);
  };
  const made = defs[id]({
    root, enhanced, emit, report: text => reports.push(text),
    reduced: () => !!options.reduced || matchMedia('(prefers-reduced-motion: reduce)').matches,
    signal: abort.signal, replaying: () => replaying,
    escape: text => String(text).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`),
  });
  ready = true;
  replaying = true;
  for (const [action, value] of seed) { events.push([action, value]); apply(action, value); }
  replaying = false;
  window.demo = { ...made, emit, events, reports, abort, id, enhanced };
};
window.swap = () => mount(demo.id, !demo.enhanced, demo.events.slice());
"""


@pytest.fixture(scope="module")
def browser():
    pw = pytest.importorskip("playwright.sync_api")
    with pw.sync_playwright() as driver:
        try:
            instance = driver.chromium.launch()
        except pw.Error:
            if os.environ.get("UX_RECAST_BROWSER_TESTS") == "1":
                raise
            pytest.skip("needs Playwright Chromium")
        yield instance
        instance.close()


@pytest.fixture
def page(browser):
    context = browser.new_context(viewport={"width": 900, "height": 900}, has_touch=True)
    page = context.new_page()
    errors, network = [], []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("request", lambda request: network.append(request.url))
    page.set_default_timeout(3000)
    page.set_content('<!doctype html><html lang="en"><meta name="viewport" content="width=device-width">'
                     '<body style="margin:0"><main id="host"></main></body></html>')
    page.add_script_tag(content=HARNESS)
    page.add_script_tag(content=SCRIPT.read_text(encoding="utf-8"))
    yield page
    context.close()
    assert errors == [] and network == []


def mount(page, key, enhanced, seed=(), **options):
    page.evaluate("([id, enhanced, seed, options]) => mount(id, enhanced, seed, options)",
                  [key, enhanced, list(seed), options])


def snap(page):
    return page.evaluate("JSON.parse(JSON.stringify(demo.snapshot()))")


def emit(page, action, value=None):
    page.evaluate("([a, v]) => demo.emit(a, v)", [action, value])


def actions(page):
    return page.evaluate("demo.events.map(e => e[0])")


def button(page, name):
    return page.get_by_role("button", name=name, exact=True)


def center(locator):
    locator.scroll_into_view_if_needed()
    box = locator.bounding_box()
    return box["x"] + box["width"] / 2, box["y"] + box["height"] / 2


# Shared contract

def test_registers_exactly_the_assigned_examples(page):
    assert page.evaluate("Object.keys(defs)") == IDS


@pytest.mark.parametrize("key", IDS)
def test_steps_match_in_both_variants_and_survive_a_switch_at_every_step(page, key):
    runs = []
    for enhanced in VARIANTS:
        mount(page, key, enhanced)
        steps = page.evaluate("demo.steps")
        assert len(steps) >= 4
        assert len({step["label"] for step in steps}) == len(steps)
        seen = [snap(page)]
        for step in steps:
            emit(page, step["action"], step.get("value"))
            seen.append(snap(page))
            assert seen[-1] != seen[-2], (key, step)
            assert page.evaluate("demo.reports.length") >= 1
            page.evaluate("swap()")
            assert snap(page) == seen[-1], (key, step)
            assert page.evaluate("demo.reports") == []
            page.evaluate("swap()")
            assert snap(page) == seen[-1], (key, step)
            emit_free = page.evaluate("demo.events.length")
            assert emit_free == len(seen) - 1
            page.evaluate("demo.reports.push('previous report')")
        runs.append((steps, seen))
    assert runs[0] == runs[1]


@pytest.mark.parametrize("key", IDS)
@pytest.mark.parametrize("enhanced", VARIANTS)
def test_unknown_and_malformed_events_change_nothing(page, key, enhanced):
    mount(page, key, enhanced)
    before = snap(page)
    names = {step["action"] for step in page.evaluate("demo.steps")} | {"not-an-action"}
    for name in names - {"commit", "cancel", "undo", "revisit", "reset", "fit", "submit", "lose-selection", "next", "drag-start", "drag-cancel", "reopen", "restore", "close"}:
        for value in ({"x": "wide", "dx": "NaN", "id": "<img>"}, "<script>", [[]]):
            if name == "draft" and isinstance(value, str) or name == "query" and isinstance(value, str):
                continue
            emit(page, name, value)
            assert snap(page) == before, (key, name, value)
    assert page.locator("#host img, #host script").count() == 0


@pytest.mark.parametrize("key", IDS)
@pytest.mark.parametrize("enhanced", VARIANTS)
def test_reflow_names_focus_and_contrast_modes(page, key, enhanced):
    for width in (300, 390, 1100):
        page.set_viewport_size({"width": width, "height": 800})
        mount(page, key, enhanced)
        for step in [None, *page.evaluate("demo.steps")]:
            if step:
                emit(page, step["action"], step.get("value"))
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (width, step)
    unnamed = page.evaluate("""[...document.querySelectorAll('#host :is(button,input,textarea,select,[tabindex="0"])')]
      .filter(el => el.checkVisibility() && !(el.getAttribute('aria-label') || el.getAttribute('aria-labelledby')
        || el.labels?.length || (el.tagName === 'BUTTON' && el.textContent.trim()))).map(el => el.outerHTML)""")
    assert unnamed == []
    assert page.evaluate("""[...document.querySelectorAll('#host *')].flatMap(el => [...el.attributes])
      .filter(a => a.name.startsWith('on')).length""") == 0
    ids = page.evaluate("[...document.querySelectorAll('#host [id]')].map(el => el.id)")
    assert len(ids) == len(set(ids))
    page.emulate_media(forced_colors="active", contrast="more")
    page.keyboard.press("Tab")
    outline = page.evaluate("""() => { const s = getComputedStyle(document.activeElement);
      return [document.activeElement !== document.body, s.outlineStyle, parseFloat(s.outlineWidth)] }""")
    assert outline[0] and outline[1] != "none" and outline[2] >= 2
    page.emulate_media(forced_colors="none", contrast="no-preference")


def test_source_is_a_local_classic_script():
    source = SCRIPT.read_text(encoding="utf-8")
    for banned in ("fetch(", "XMLHttpRequest", "eval(", "innerHTML", "insertAdjacentHTML", "setTimeout", "setInterval",
                   "import ", "url(", "localStorage", "Date.now", "Math.random"):
        assert banned not in source, banned


# Fit a long request

@pytest.mark.parametrize("enhanced", VARIANTS)
def test_request_keeps_draft_focus_and_reachable_action_through_reflow(page, enhanced):
    page.set_viewport_size({"width": 1000, "height": 900})
    mount(page, "request-fit", enhanced)
    draft = page.get_by_label("Note to the requester")
    draft.fill("Check the east door first.")
    page.get_by_label("Ask for changes").check()
    draft.focus()
    draft.evaluate("el => el.setSelectionRange(6, 14)")
    for action, value in (("width", "narrow"), ("text", "200"), ("label", "long"), ("viewport", "short")):
        emit(page, action, value)
        assert draft.evaluate("el => [document.activeElement === el, el.selectionStart, el.selectionEnd]") == [True, 6, 14]
    frame = page.get_by_role("region", name="Change request")
    assert frame.evaluate("el => el.scrollWidth <= el.clientWidth")
    size = frame.evaluate("el => [el.getBoundingClientRect().width, el.clientHeight, parseFloat(getComputedStyle(el).fontSize)]")
    assert size[0] <= 320 and size[1] < 260 and size[2] >= 30
    assert "READINGROOM" in frame.inner_text()
    for control in (page.get_by_label("Ask for changes"), draft, page.get_by_role("button", name="Send response")):
        control.focus()
        seen = control.evaluate("""el => {
          const a = el.getBoundingClientRect(), b = el.closest('[role=region]').getBoundingClientRect();
          const y = Math.max(a.top, b.top) + 6, hit = document.elementFromPoint(a.left + Math.min(a.width / 2, 20), y);
          return [y < b.bottom, !!hit && (el.contains(hit) || el.parentElement.contains(hit)), a.top, b.top, b.bottom, hit?.outerHTML.slice(0, 80)] }""")
        assert seen[:2] == [True, True], seen
    page.keyboard.press("Enter")
    assert snap(page)["recorded"] == {"choice": "changes", "note": "Check the east door first."}
    page.get_by_role("button", name="Send response").press("Enter")
    assert snap(page)["submissions"] == 1
    button(page, "Reopen response").click()
    assert snap(page)["recorded"] is None and draft.input_value() == "Check the east door first."
    assert draft.is_editable()


@pytest.mark.parametrize("enhanced", VARIANTS)
def test_request_without_a_choice_explains_recovery(page, enhanced):
    mount(page, "request-fit", enhanced)
    page.get_by_role("button", name="Send response").click()
    assert snap(page)["submissions"] == 0
    assert page.get_by_text("Choose a response before sending.").is_visible()
    assert page.evaluate("document.activeElement.type") == "radio"
    page.keyboard.press("Space")
    page.get_by_role("button", name="Send response").click()
    assert snap(page)["submissions"] == 1


def test_request_layouts_differ_only_when_there_is_room(page):
    page.set_viewport_size({"width": 1000, "height": 900})
    tops = {}
    for enhanced in VARIANTS:
        mount(page, "request-fit", enhanced)
        read = page.locator(".fit-read").bounding_box()
        decide = page.locator(".fit-decide").bounding_box()
        tops[enhanced] = decide["y"] >= read["y"] + read["height"] - 1
    assert tops == {False: True, True: False}
    emit(page, "width", "narrow")
    assert page.locator(".fit-decide").bounding_box()["y"] > page.locator(".fit-read").bounding_box()["y"] + 50
    assert "not a physical keyboard" in page.locator("#host").inner_text()


# Control a split view

def test_separator_keys_pointer_cancel_and_reset(page):
    page.set_viewport_size({"width": 900, "height": 800})
    mount(page, "split-view", True)
    sep = page.get_by_role("separator")
    value = lambda: int(sep.get_attribute("aria-valuenow"))
    pane = lambda: round(page.locator(".split-list").bounding_box()["width"])
    assert value() == pane() == 240
    sep.focus()
    page.keyboard.press("ArrowRight")
    assert value() == pane() == 256
    page.keyboard.press("Home")
    assert value() == pane() == int(sep.get_attribute("aria-valuemin")) == 180
    page.keyboard.press("End")
    assert value() == pane() == int(sep.get_attribute("aria-valuemax")) == 408
    assert page.locator(".split-note").bounding_box()["width"] >= 219
    page.keyboard.press("ArrowRight")
    assert value() == 408
    x, y = center(sep)
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x - 100, y, steps=4)
    assert pane() < 330
    page.keyboard.press("Escape")
    assert pane() == value() == 408 and snap(page)["preferred"] == 408
    page.mouse.up()
    assert pane() == 408
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x - 100, y, steps=4)
    page.mouse.up()
    assert abs(value() - 308) <= 8 and snap(page)["pending"] is None
    button(page, "Reset width").click()
    assert value() == pane() == 240


def test_split_stacks_then_recovers_the_preference(page):
    mount(page, "split-view", True)
    emit(page, "resize", 400)
    page.get_by_role("separator").focus()
    page.get_by_label("Available width").select_option("300")
    assert page.get_by_role("separator").count() == 0
    boxes = [page.locator(f".split-{name}").bounding_box() for name in ("list", "note")]
    assert boxes[1]["y"] >= boxes[0]["y"] + boxes[0]["height"]
    assert page.get_by_role("button", name="Measurements").is_visible()
    page.get_by_label("Available width").select_option("480")
    assert page.get_by_role("separator").get_attribute("aria-valuenow") == "248"
    page.get_by_label("Available width").select_option("640")
    assert page.get_by_role("separator").get_attribute("aria-valuenow") == "400"


def test_split_clamps_to_the_real_container_and_does_not_strand_focus(page):
    mount(page, "split-view", True)
    page.get_by_role("separator").focus()
    page.set_viewport_size({"width": 320, "height": 800})
    page.wait_for_function("!document.querySelector('[role=separator]')?.checkVisibility()")
    assert page.evaluate("document.activeElement !== document.body && document.activeElement.checkVisibility()")
    page.set_viewport_size({"width": 900, "height": 800})
    page.get_by_role("separator").wait_for()
    assert snap(page)["preferred"] == 240


def test_plain_split_is_stacked_with_native_width_control(page):
    mount(page, "split-view", False)
    assert page.get_by_role("separator").count() == 0
    slider = page.get_by_role("slider", name="List width")
    slider.focus()
    page.keyboard.press("ArrowRight")
    assert snap(page)["preferred"] == 256
    assert round(page.locator(".split-list").bounding_box()["width"]) == 256
    page.get_by_role("button", name="Measurements").click()
    assert snap(page)["open"] == "measurements"
    page.get_by_label("Available width").select_option("300")
    assert slider.is_disabled()


# Cancel a drag

@pytest.mark.parametrize("reduced", ["", "system", "preview"])
def test_print_drag_threshold_cancel_reverse_and_motion(page, reduced):
    page.emulate_media(reduced_motion="reduce" if reduced == "system" else "no-preference")
    if reduced == "preview":
        page.evaluate("document.documentElement.dataset.reduced = 'true'")
    mount(page, "velocity-tilt", True, reduced=reduced == "preview")
    target = page.get_by_role("group", name="Print viewer")
    x, y = center(target)

    def drag(points, finish=page.mouse.up):
        page.mouse.move(x, y)
        page.mouse.down()
        for dx, dy in points:
            page.mouse.move(x + dx, y + dy, steps=3)
        transform = page.locator(".tilt-print").evaluate("el => getComputedStyle(el).transform")
        finish()
        return transform

    page.get_by_label("Keep for the exhibition").check()
    moving = drag([(-39, 4)])
    assert (moving == "none") is bool(reduced)
    assert snap(page)["index"] == 0
    drag([(-41, 12)])
    assert snap(page)["index"] == 1
    drag([(-80, 14), (-10, 14)])
    assert snap(page)["index"] == 1
    drag([(-80, 0)], lambda: page.keyboard.press("Escape"))
    page.mouse.up()
    state = snap(page)
    assert state["index"] == 1 and state["drag"] is None and state["kept"] == ["dawn"]
    drag([(-80, 0)], lambda: page.evaluate("""() => { const el = document.querySelector('.tilt-stage');
      for (let id = 0; id < 20; id++) if (el.hasPointerCapture(id)) el.releasePointerCapture(id); }"""))
    page.mouse.move(x - 82, y)
    page.mouse.up()
    assert snap(page)["index"] == 1 and snap(page)["cancelled"] == 2
    drag([(4, 60), (90, 90)])
    assert snap(page)["index"] == 1
    drag([(60, 0)])
    assert snap(page)["index"] == 0
    assert page.locator(".tilt-print").evaluate("el => el.style.getPropertyValue('--tilt')") in ("", "0deg")


@pytest.mark.parametrize("enhanced", VARIANTS)
def test_print_keyboard_route(page, enhanced):
    mount(page, "velocity-tilt", enhanced)
    button(page, "Next print").focus()
    page.keyboard.press("Enter")
    page.keyboard.press("ArrowRight")
    assert snap(page)["index"] == 2
    page.keyboard.press("ArrowLeft")
    assert snap(page)["index"] == 1
    assert page.get_by_role("heading", name="Tide line").is_visible()
    assert page.evaluate("document.activeElement.textContent") == "Next print"


def test_print_touch_scrolls_vertically_and_swipes_sideways(page):
    mount(page, "velocity-tilt", True)
    page.evaluate("document.body.style.paddingBottom = '1500px'")
    x, y = center(page.get_by_role("group", name="Print viewer"))
    cdp = page.context.new_cdp_session(page)

    def swipe(dx, dy):
        cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x, "y": y}]})
        for i in range(1, 9):
            cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": x + dx * i / 8, "y": y + dy * i / 8}]})
            page.wait_for_timeout(16)
        cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})

    swipe(-90, 4)
    assert snap(page)["index"] == 1 and page.evaluate("scrollY") == 0
    swipe(6, -120)
    assert page.evaluate("scrollY") > 60
    assert snap(page)["index"] == 1 and snap(page)["moves"] == 1 and snap(page)["drag"] is None


# Preserve a draft

DRAFT = "The archive opens on Monday.\nBring the east room key."


def selection(page):
    return page.locator("textarea").evaluate("el => [document.activeElement === el, el.selectionStart, el.selectionEnd]")


def test_command_menu_cancel_search_run_and_undo(page):
    mount(page, "draft-commands", True)
    draft = page.get_by_label("Visitor notice")
    assert draft.input_value() == DRAFT
    draft.focus()
    draft.evaluate("el => el.setSelectionRange(4, 11)")
    page.keyboard.press("Control+k")
    search = page.get_by_role("combobox", name="Search commands")
    assert search.evaluate("el => el === document.activeElement")
    page.keyboard.type("zzz")
    assert page.get_by_text("No command matches").is_visible()
    page.keyboard.press("Enter")
    assert draft.input_value() == DRAFT
    page.keyboard.press("Escape")
    assert selection(page) == [True, 4, 11] and draft.input_value() == DRAFT
    page.keyboard.press("Control+k")
    assert search.input_value() == ""
    page.keyboard.press("ArrowDown")
    page.keyboard.press("ArrowUp")
    active = search.get_attribute("aria-activedescendant")
    assert page.locator(f"#{active}").get_attribute("aria-selected") == "true"
    page.keyboard.type("bold")
    page.keyboard.press("Enter")
    assert draft.input_value() == DRAFT.replace("archive", "**archive**")
    assert selection(page) == [True, 6, 13]
    page.keyboard.press("Control+z")
    assert draft.input_value() == DRAFT and selection(page) == [True, 4, 11]
    page.keyboard.press("Control+Shift+z")
    assert "**archive**" in draft.input_value()


def test_plain_toolbar_keeps_range_and_returns_focus(page):
    mount(page, "draft-commands", False)
    draft = page.get_by_label("Visitor notice")
    draft.focus()
    draft.evaluate("el => el.setSelectionRange(4, 11)")
    button(page, "Bold").focus()
    page.keyboard.press("Escape")
    assert selection(page) == [True, 4, 11]
    button(page, "Bold").click()
    assert draft.input_value() == DRAFT.replace("archive", "**archive**")
    button(page, "Undo").click()
    assert draft.input_value() == DRAFT and selection(page) == [True, 4, 11]


@pytest.mark.parametrize("enhanced", VARIANTS)
def test_draft_lost_and_out_of_range_selection(page, enhanced):
    mount(page, "draft-commands", enhanced)
    page.get_by_label("Visitor notice").focus()
    emit(page, "select", {"start": 4, "end": 11})
    button(page, "Simulate a lost selection").click()
    assert snap(page)["selection"] is None
    emit(page, "command", {"id": "bold"})
    assert "**archive**" in page.locator("textarea").input_value()
    emit(page, "undo")
    emit(page, "select", {"start": 500, "end": 900})
    assert snap(page)["selection"] == {"start": len(DRAFT), "end": len(DRAFT)}


@pytest.mark.parametrize("enhanced", VARIANTS)
def test_shortcuts_leave_composing_text_alone(page, enhanced):
    mount(page, "draft-commands", enhanced)
    draft = page.locator("textarea")
    draft.focus()
    draft.evaluate("el => el.setSelectionRange(0, 0)")
    cdp = page.context.new_cdp_session(page)
    cdp.send("Input.imeSetComposition", {"text": "にほ", "selectionStart": 2, "selectionEnd": 2})
    assert snap(page)["composing"] is True
    prevented = draft.evaluate("""el => ['k', 'z', 'Escape', 'Enter'].map(key => { const e = new KeyboardEvent('keydown',
      { key, ctrlKey: key.length === 1, bubbles: true, cancelable: true, isComposing: true }); el.dispatchEvent(e); return e.defaultPrevented })""")
    assert prevented == [False] * 4
    emit(page, "command", {"id": "bold"})
    emit(page, "open", {"start": 0, "end": 0})
    assert snap(page)["menu"] is False and draft.input_value() == "にほ" + DRAFT
    cdp.send("Input.insertText", {"text": "日本"})
    assert snap(page)["text"] == draft.input_value() == "日本" + DRAFT
    assert snap(page)["composing"] is False
    page.keyboard.press("Control+z")
    assert draft.input_value() == DRAFT


# Find an object

def test_canvas_pointer_keyboard_fit_and_reset_keep_selection_and_geometry(page):
    mount(page, "canvas-navigation", True)
    start = snap(page)
    page.get_by_role("button", name="Weather mast").click()
    state = snap(page)
    assert state["selected"] == "mast" and state["camera"]["zoom"] >= 1
    mast = state["objects"]["mast"]
    assert [state["camera"]["x"], state["camera"]["y"]] == mast
    work = page.get_by_role("group", name="Site workspace")
    svg = page.locator(".canvas-map")
    view = lambda: [float(n) for n in svg.get_attribute("viewBox").split()]
    work.focus()
    page.keyboard.press("+")
    assert snap(page)["camera"]["zoom"] > state["camera"]["zoom"]
    before = view()
    page.keyboard.press("ArrowLeft")
    assert view()[0] < before[0]
    x, y = center(work)
    before = view()
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + 60, y + 20, steps=3)
    assert view()[0] < before[0]
    page.keyboard.press("Escape")
    page.mouse.up()
    assert view() == before
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + 60, y + 20, steps=3)
    page.mouse.up()
    width = svg.bounding_box()["width"]
    assert view()[0] == pytest.approx(before[0] - 60 * before[2] / width, abs=1.5)
    for name in ("Fit all", "Reset view"):
        button(page, name).click()
        assert snap(page)["selected"] == "mast" and snap(page)["objects"] == start["objects"]
    assert snap(page)["camera"] == start["camera"]


@pytest.mark.parametrize("enhanced", VARIANTS)
def test_canvas_list_keyboard_filter_and_revisit(page, enhanced):
    mount(page, "canvas-navigation", enhanced)
    find = page.get_by_label("Find an object")
    find.fill("seed")
    page.keyboard.press("Tab")
    page.keyboard.press("Enter")
    assert snap(page)["selected"] == "seeds"
    find.fill("nothing here")
    assert page.get_by_text("No object matches").is_visible()
    assert snap(page)["selected"] == "seeds"
    button(page, "Clear search").click()
    assert find.input_value() == "" and find.evaluate("el => el === document.activeElement")
    page.get_by_role("button", name="Boathouse").press("Enter")
    left = snap(page)["camera"]
    button(page, "Zoom in").click()
    button(page, "Revisit previous").click()
    assert snap(page)["selected"] == "seeds"
    emit(page, "jump", "removed-object")
    assert snap(page)["selected"] == "seeds" and "no longer" in page.evaluate("demo.reports.at(-1)")
    assert left["zoom"] >= 1


def test_canvas_fit_shows_every_object_and_click_selects(page):
    mount(page, "canvas-navigation", True)
    button(page, "Fit all").click()
    outer = page.locator(".canvas-map").bounding_box()
    shapes = page.locator("[data-object]")
    assert shapes.count() == 8
    for i in range(8):
        box = shapes.nth(i).bounding_box()
        assert box["x"] >= outer["x"] - 1 and box["x"] + box["width"] <= outer["x"] + outer["width"] + 1
        assert box["y"] >= outer["y"] - 1 and box["y"] + box["height"] <= outer["y"] + outer["height"] + 1
    page.mouse.click(*center(page.locator("[data-object=pond]")))
    assert snap(page)["selected"] == "pond"


# Select and align

START = {"invoice": [40, 40], "photo": [200, 36], "map": [340, 60], "quote": [60, 180], "sketch": [208, 190], "caption": [350, 330]}


@pytest.mark.parametrize("enhanced", VARIANTS)
def test_region_rule_excludes_edge_contact_and_cancel_restores(page, enhanced):
    mount(page, "selection-align", enhanced)
    assert snap(page)["objects"] == START
    emit(page, "region", {"x0": 136, "y0": 0, "x1": 200, "y1": 400, "additive": False})
    assert snap(page)["selected"] == ["quote"]
    emit(page, "commit")
    emit(page, "region", {"x0": 201, "y0": 100, "x1": 135, "y1": 0, "additive": True})
    assert snap(page)["selected"] == ["invoice", "photo", "quote"]
    page.locator("#host input").first.focus()
    page.keyboard.press("Escape")
    assert snap(page)["selected"] == ["quote"] and snap(page)["pending"] is None


@pytest.mark.parametrize("enhanced", VARIANTS)
def test_checkbox_range_reverses_and_escape_restores(page, enhanced):
    mount(page, "selection-align", enhanced)
    page.get_by_label("Quote").check()
    page.get_by_label("Invoice").focus()
    page.keyboard.press("Space")
    page.keyboard.press("Shift+ArrowDown")
    page.keyboard.press("Shift+ArrowDown")
    assert snap(page)["selected"] == ["invoice", "photo", "map", "quote"]
    page.keyboard.press("Shift+ArrowUp")
    assert snap(page)["selected"] == ["invoice", "photo", "quote"]
    assert page.get_by_label("Photo").evaluate("el => el === document.activeElement && el.checked")
    page.keyboard.press("Escape")
    assert snap(page)["selected"] == ["invoice", "quote"]
    page.get_by_label("Map").click(modifiers=["Shift"])
    assert snap(page)["selected"] == ["invoice", "photo", "map", "quote"]


@pytest.mark.parametrize("enhanced", VARIANTS)
def test_snap_ties_disable_exact_coordinates_and_undo(page, enhanced):
    mount(page, "selection-align", enhanced)
    page.get_by_label("Caption").check()
    # At x 204, Photo and Sketch each offer three edges at distance 4. Photo's left edge wins.
    emit(page, "move-to", {"dx": -146, "dy": 0})
    state = snap(page)
    assert state["pending"]["snap"]["x"] == {"id": "photo", "edge": "left", "with": "left", "at": 200, "distance": 4}
    assert state["pending"]["snap"]["y"] is None
    assert state["objects"]["caption"] == [200, 330]
    assert page.get_by_text("Photo left edge").first.is_visible()
    assert page.locator("[data-card=caption]").evaluate("""el => { const a = el.getBoundingClientRect(),
      b = el.closest('.align-board').getBoundingClientRect(); return a.top >= b.top && a.bottom <= b.bottom }""")
    assert page.locator(".align-guide:visible").count() == (1 if enhanced else 0)
    button(page, "Cancel").click()
    assert snap(page)["objects"] == START
    page.get_by_label("Snap to nearby edges").uncheck()
    page.get_by_label("X", exact=True).fill("204")
    page.get_by_label("Y", exact=True).fill("330")
    button(page, "Preview position").click()
    assert snap(page)["objects"]["caption"] == [204, 330] and snap(page)["pending"]["snap"] == {"x": None, "y": None}
    button(page, "Apply").click()
    assert snap(page)["moves"] == 1
    button(page, "Nudge left").click()
    assert snap(page)["objects"]["caption"] == [203, 330]
    button(page, "Undo move").click()
    button(page, "Undo move").click()
    assert snap(page)["objects"] == START


def test_board_pointer_rectangle_scroll_drag_snap_and_cancel(page):
    mount(page, "selection-align", True)
    board = page.get_by_role("group", name="Layout board")
    board.scroll_into_view_if_needed()
    box = board.bounding_box()
    at = lambda x, y: (box["x"] + 1 + x - board.evaluate("el => el.scrollLeft"), box["y"] + 1 + y - board.evaluate("el => el.scrollTop"))
    page.mouse.move(*at(10, 10))
    page.mouse.down()
    page.mouse.move(*at(210, 110), steps=5)
    assert snap(page)["selected"] == ["invoice", "photo"] and page.locator(".align-marquee").is_visible()
    page.keyboard.press("Escape")
    page.mouse.up()
    assert snap(page)["selected"] == [] and not page.locator(".align-marquee").is_visible()
    page.mouse.move(*at(10, 10))
    page.mouse.down()
    page.mouse.move(*at(210, 110), steps=5)
    page.mouse.up()
    assert snap(page)["selected"] == ["invoice", "photo"]
    board.evaluate("el => { el.scrollTop = 1000 }")
    page.keyboard.down("Shift")
    page.mouse.move(*at(330, 300))
    page.mouse.down()
    page.mouse.move(*at(420, 360), steps=4)
    page.mouse.up()
    page.keyboard.up("Shift")
    assert snap(page)["selected"] == ["invoice", "photo", "caption"]
    button(page, "Clear selection").click()
    board.scroll_into_view_if_needed()
    box = board.bounding_box()
    page.mouse.move(*at(390, 350))
    page.mouse.down()
    page.mouse.move(*at(244, 350), steps=6)
    assert page.locator(".align-guide:visible").count() == 1
    page.keyboard.press("Escape")
    page.mouse.up()
    assert snap(page)["objects"] == START and snap(page)["selected"] == []
    page.mouse.move(*at(390, 350))
    page.mouse.down()
    page.mouse.move(*at(244, 350), steps=6)
    page.mouse.up()
    state = snap(page)
    assert state["objects"]["caption"] == [200, 330] and state["moves"] == 1 and state["pending"] is None
    board.focus()
    page.keyboard.press("ArrowRight")
    assert snap(page)["objects"]["caption"] == [201, 330]
    page.evaluate("swap()")
    assert json.dumps(snap(page)["objects"]["caption"]) == "[201, 330]"
