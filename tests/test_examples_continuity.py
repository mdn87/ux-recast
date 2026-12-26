"""Independent observations of the five local continuity examples in Chromium."""
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

SCRIPT = Path(__file__).resolve().parents[1] / "skills/explore-interactions/assets/comparisons/continuity.js"
IDS = ["return-to-record", "route-return", "breadcrumb-collapse", "origin-aware-menu", "inline-preview"]


@pytest.fixture(scope="module")
def browser():
    source = SCRIPT.read_text(encoding="utf-8")
    with sync_playwright() as driver:
        instance = driver.chromium.launch()
        yield instance, source
        instance.close()


@pytest.fixture(params=[False, True], ids=["plain", "enhanced"])
def page(browser, request):
    instance, source = browser
    p = instance.new_page(viewport={"width": 620, "height": 920}, has_touch=True, offline=True)
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.set_default_timeout(2500)
    # Commit a document before pushState. Chromium can replace the initial
    # about:blank entry on the first navigation in a fresh page.
    p.goto("data:text/html,continuity")
    p.on("request", lambda r: errors.append(r.url))
    p.set_content("""<!doctype html><html lang="en"><style>
      body {margin:0} button,input,select {font:inherit;padding:.4em}
      </style><main></main><script>
      const registry = {}, register = (id, factory) => registry[id] = factory;
      let demo, controller, log, replay = false, message;
      function mount(id, enhanced) {
        controller?.abort();
        controller = new AbortController();
        log = [];
        const root = document.createElement('main');
        document.querySelector('main').replaceWith(root);
        demo = registry[id]({
          root, enhanced, signal:controller.signal, report:text=>message=text,
          reduced:()=>matchMedia('(prefers-reduced-motion: reduce)').matches ||
                       document.documentElement.dataset.reduced === 'true',
          replaying:()=>replay,
          escape:text=>{const e=document.createElement('span'); e.textContent=text; return e.innerHTML},
          emit:(action,value=null)=>{log.push([action,value]); demo.act(action,value)}
        });
      }
      </script></html>""")
    p.add_script_tag(content=source)
    p.evaluate("flag => window.variant=flag", request.param)
    yield p
    p.close()
    assert not errors


def start(page, index=0):
    page.evaluate("id=>mount(id,variant)", IDS[index])


def act(page, action, value=None):
    page.evaluate("args=>demo.act(...args)", [action, value])


def state(page):
    return page.evaluate("demo.snapshot()")


def keys(page):
    return page.locator("[data-key]").evaluate_all("rows=>rows.map(r=>r.dataset.key)")


def position(page, key="B"):
    return page.locator(f'[data-key="{key}"] button').evaluate("""button=>{
      const list=button.closest('[data-results]'), r=button.getBoundingClientRect();
      const top=list.getBoundingClientRect().top+list.clientTop;
      return {scroll:list.scrollTop, max:list.scrollHeight-list.clientHeight,
              height:list.clientHeight, size:r.height, y:r.top-top,
              active:button===document.activeElement}
    }""")


def reach_b(page):
    page.keyboard.press("Tab")
    assert page.get_by_label("Status", exact=True).evaluate("e=>e===document.activeElement")
    for _ in range(40):
        page.keyboard.press("Tab")
        if position(page)["active"]:
            break
    pos = position(page)
    assert_scrolled(pos)
    return pos


def assert_scrolled(pos):
    assert pos["active"] and pos["max"] > 0 and pos["scroll"] > 0
    assert 0 <= pos["y"] <= pos["height"] - pos["size"]


EXPECTED = [f"R{i:02d}" for i in range(1, 17)] + ["A", "B", "C"] + [
    f"R{i:02d}" for i in range(17, 33)
]


def check_return(page, before):
    assert page.get_by_label("Status", exact=True).input_value() == "open"
    assert page.get_by_label("Search", exact=True).input_value() == "bay"
    assert page.get_by_label("Sort", exact=True).input_value() == "newest"
    assert set(keys(page)) == set(EXPECTED + ["X"])
    assert keys(page) == ["X", *EXPECTED]
    button = page.locator('[data-key="B"]').get_by_role("button", name="Open Bay survey")
    assert button.evaluate("el=>document.activeElement===el")
    assert page.locator('[data-key="A"] [aria-pressed=true]').count() == 1
    pos = position(page)
    ideal = min(max(0, before["y"]), pos["height"] - pos["size"])
    target_scroll = max(0, min(pos["max"], pos["scroll"] + pos["y"] - ideal))
    assert abs(target_scroll - pos["scroll"]) <= 1, (pos, before)
    page.evaluate("new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve())))")
    assert position(page) == pos
    assert state(page)["activations"] == 1


@pytest.mark.parametrize("history_back", [False, True])
def test_record_return(page, history_back):
    start(page)
    original_url = page.url
    assert keys(page) == EXPECTED
    before = reach_b(page)
    wrapping = page.locator('[data-key="R16"]')
    initial_height = wrapping.bounding_box()["height"]
    page.keyboard.press("Enter")
    assert page.url == original_url
    for name in ("Insert X", "Wrap row", "Fresh reply", "Stale reply"):
        page.get_by_role("button", name=name, exact=True).click()
    if history_back:
        page.go_back()
    else:
        page.get_by_role("link", name="Return to results").click()
    page.locator("[data-results]").wait_for()
    assert wrapping.bounding_box()["height"] > initial_height
    assert page.url == original_url
    check_return(page, before)
    page.keyboard.press("Tab")
    assert position(page, "C")["active"]
    page.keyboard.press("Shift+Tab")
    page.keyboard.press("Enter")
    assert state(page)["detail"] == "B" and state(page)["activations"] == 2


@pytest.mark.parametrize("reason", ["remove", "close", "revoke", "tail", "empty"])
def test_surviving_neighbor(page, reason):
    start(page)
    act(page, "open", "B")
    act(page, "insert")
    act(page, reason)
    act(page, "return")
    assert "B" not in keys(page)
    assert "unavailable" in page.evaluate("message")
    assert state(page)["activations"] == 1
    if reason == "empty":
        assert page.get_by_role("heading", name="Results").evaluate("e=>e===document.activeElement")
        act(page, "reset")
        assert keys(page) == EXPECTED
    else:
        assert position(page, "A" if reason == "tail" else "C")["active"]


def test_delayed_and_superseded(page):
    start(page)
    act(page, "open", "B")
    act(page, "offline")
    act(page, "return")
    retry = page.get_by_role("button", name="Retry", exact=True)
    assert retry.evaluate("e=>e===document.activeElement")
    assert "unavailable" not in page.evaluate("message")
    retry.click()
    act(page, "fresh")
    assert position(page)["active"]
    for change in ("focus", "query", "filter", "row"):
        act(page, "reset")
        act(page, "open", "B")
        act(page, "delay")
        act(page, "return")
        if change == "focus":
            page.get_by_label("Sort", exact=True).focus()
        elif change == "query":
            page.get_by_label("Search", exact=True).fill("survey")
        elif change == "filter":
            page.get_by_label("Status", exact=True).select_option("all")
        else:
            page.locator('[data-key="C"] button').click()
        assert page.evaluate("document.activeElement !== document.body"), change
        previous = page.evaluate("document.activeElement.outerHTML")
        act(page, "fresh")
        act(page, "stale")
        assert previous == page.evaluate("document.activeElement.outerHTML")
        if change == "query":
            assert keys(page) == ["A", "B"]
        if change == "row":
            assert state(page)["detail"] == "C"


def test_latest_route_and_place(page):
    start(page, 1)
    origin = page.get_by_role("button", name="Tide tables")
    origin.focus()
    page.keyboard.press("Enter")
    page.get_by_role("button", name="Harbor map").click()
    act(page, "resolve", 1)
    assert state(page)["pending"] == 2
    act(page, "resolve", 2)
    assert page.get_by_role("heading", name="Harbor map").evaluate("e=>e===document.activeElement")
    page.go_back()
    page.get_by_role("heading", name="Field notes").wait_for()
    assert page.get_by_role("button", name="Harbor map").evaluate("e=>e===document.activeElement")
    origin.focus()
    before = origin.bounding_box()["y"]
    page.keyboard.press("Enter")
    act(page, "back")
    act(page, "resolve", 3)
    assert origin.evaluate("e=>e===document.activeElement")
    assert abs(origin.bounding_box()["y"] - before) <= 1


def test_ancestry(page):
    start(page, 2)
    toggle = page.get_by_role("button", name="Show ancestors")
    toggle.focus()
    page.keyboard.press("Enter")
    page.get_by_role("link", name="Coast").tap()
    assert page.get_by_role("heading", name="Coast").evaluate("e=>e===document.activeElement")
    page.get_by_role("button", name="Return to buoy log").click()
    assert page.locator('[aria-current="page"]').inner_text() == "Buoy log"


def test_change_trigger_and_escape(page):
    start(page, 3)
    left = page.get_by_role("button", name="Sort by Newest")
    right = page.get_by_role("button", name="View as Grid")
    left.click()
    right.focus()
    page.keyboard.press("Enter")
    assert left.get_attribute("aria-expanded") == "false"
    assert right.get_attribute("aria-expanded") == "true"
    page.keyboard.press("Escape")
    assert right.evaluate("e=>e===document.activeElement")
    assert not page.get_by_role("group").count()
    left.hover()
    page.keyboard.press("Escape")
    act(page, "intent", "sort")
    assert not page.get_by_role("group").count()
    left.tap()
    page.get_by_role("button", name="Oldest", exact=True).tap()
    assert state(page)["sort"] == "Oldest"


def test_preview_slot_and_movement(page):
    start(page, 4)
    source = page.get_by_role("button", name="Preview North pier")
    before = source.bounding_box()
    source.focus()
    if not page.get_by_role("button", name="Dismiss").count():
        page.keyboard.press("Enter")
    if page.evaluate("variant"):
        page.get_by_role("button", name="Move left").tap()
        assert state(page)["edge"] == "left"
    page.get_by_role("button", name="Dismiss").click()
    assert source.evaluate("e=>e===document.activeElement")
    assert source.bounding_box() == before
    source.tap()
    page.keyboard.press("Escape")
    assert not page.get_by_role("button", name="Dismiss").count()


def test_replay_and_motion(page):
    page.set_viewport_size({"width": 300, "height": 650})
    page.emulate_media(forced_colors="active", reduced_motion="reduce")
    page.evaluate("document.documentElement.style.fontSize='200%'; replay=true")
    length = page.evaluate("history.length")
    for index in range(len(IDS)):
        start(page, index)
        steps = page.evaluate("demo.steps")
        assert len(steps) >= 4
        for step in steps:
            act(page, step["action"], step.get("value"))
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), step
            assert not page.evaluate("document.getAnimations().length")
        assert page.evaluate("log") == []
    assert page.evaluate("history.length") == length


def test_missing_scroll_invalidates_fixture(page):
    start(page)
    page.locator('[data-key="B"] button').evaluate("el=>el.focus({preventScroll:true})")
    with pytest.raises(AssertionError):
        assert_scrolled(position(page))


def test_independent_fault_detection(page):
    start(page)
    before = reach_b(page)
    page.keyboard.press("Enter")
    act(page, "insert")
    act(page, "wrap")
    act(page, "return")
    check_return(page, before)
    assert page.locator("[data-results]").evaluate("el=>el.getAnimations({subtree:true}).length") == 0
    restored_scroll = position(page)["scroll"]
    # Isolate defects in rendered output, leaving the example's state untouched.
    for mutation, undo in [
        ("filter.value='all'", "filter.value='open'"),
        ("box.scrollTop+=20", "box.scrollTop-=20"),
        ("b.ariaPressed='true'; a.focus()", "b.ariaPressed='false'; b.focus()"),
        ("b.blur()", "b.focus()"),
        ("box.children[17].querySelector('button').focus()", "b.focus()"),
        ("box.prepend(box.lastElementChild)", "box.append(box.firstElementChild)"),
    ]:
        scope = """() => {
          const box=document.querySelector('[data-results]'),filter=document.querySelector('select');
          const a=box.querySelector('[data-key=A] button'),b=box.querySelector('[data-key=B] button');
        """
        page.evaluate(scope + mutation + "}")
        with pytest.raises(AssertionError):
            check_return(page, before)
        page.evaluate(scope + undo.replace(".focus()", ".focus({preventScroll:true})") + "}")
        page.locator("[data-results]").evaluate("(el,n)=>el.scrollTop=n", restored_scroll)
        check_return(page, before)


def test_reorder_and_jump(page):
    start(page)
    pos = reach_b(page)
    act(page, "insert")
    act(page, "insert")
    assert abs(position(page)["y"] - pos["y"]) <= 1
    assert keys(page) == ["X2", "X", *EXPECTED]
    act(page, "sort", "oldest")
    assert keys(page) == [*reversed(EXPECTED), "X", "X2"]
    assert abs(position(page)["y"] - pos["y"]) <= 1
    page.evaluate("document.documentElement.dataset.reduced='true'")
    assert not page.evaluate("document.getAnimations().length")
    page.get_by_role("button", name="Jump to newest", exact=False).click()
    assert position(page, "X2")["active"]


@pytest.mark.parametrize("key", ["R01", "B", "R32"])
def test_narrow_touch_edges_and_obstruction(page, key):
    start(page)
    page.set_viewport_size({"width": 300, "height": 600})
    page.evaluate("document.documentElement.style.fontSize='200%'")
    page.emulate_media(reduced_motion="reduce")
    target = page.locator(f'[data-key="{key}"] button')
    target.evaluate("el=>el.scrollIntoView({block:'center'})")
    before = position(page, key)
    target.tap()
    assert state(page)["detail"] == key
    act(page, "wrap")
    act(page, "obstruct")
    if key == "B":
        act(page, "shift")
    page.get_by_role("link", name="Return to results").tap()
    pos = position(page, key)
    assert pos["active"] and not page.locator("input:focus").count()
    ideal = max(0, min(before["y"], pos["height"] - pos["size"]))
    attainable = max(0, min(pos["max"], pos["scroll"] + pos["y"] - ideal))
    assert abs(pos["scroll"] - attainable) <= 1
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def test_reverse_replies_and_focus_override(page):
    start(page)
    act(page, "open", "B")
    act(page, "delay")
    act(page, "return")
    act(page, "retry")
    act(page, "fresh", 1)
    assert page.get_by_role("button", name="Retry").is_visible()
    act(page, "fresh", 2)
    assert position(page)["active"]
    page.keyboard.press("Tab")
    act(page, "fresh", 1)
    act(page, "reconnect")
    assert position(page, "C")["active"]
    assert state(page)["activations"] == 1


def test_route_failure_retry_and_note(page):
    start(page, 1)
    page.get_by_label("Reading note").fill("Check at high tide")
    page.get_by_role("button", name="Tide tables").click()
    page.get_by_role("button", name="Fail request").click()
    page.get_by_role("button", name="Retry").click()
    page.get_by_role("button", name="Finish loading").click()
    assert page.get_by_text("High tide", exact=False).is_visible()
    page.get_by_role("link", name="Back to field notes").click()
    assert page.get_by_label("Reading note").input_value() == "Check at high tide"


def test_pointer_intent_and_edge_placement(page):
    start(page, 3)
    page.set_viewport_size({"width": 320, "height": 470})
    left = page.get_by_role("button", name="Sort by Newest")
    right = page.get_by_role("button", name="View as Grid")
    left.focus()
    left.hover()
    if page.evaluate("variant"):
        assert left.get_attribute("aria-expanded") == "true"
        assert left.evaluate("e=>e===document.activeElement")
        a, b = left.bounding_box(), right.bounding_box()
        page.mouse.move(b["x"] + 2, a["y"] + a["height"] - 3)
        assert left.get_attribute("aria-expanded") == "true"
        page.keyboard.press("Escape")
        act(page, "intent", "view")
        assert not page.get_by_role("group").count()
    else:
        assert left.get_attribute("aria-expanded") == "false"
    for trigger in (right, left):
        trigger.tap()
        panel = page.get_by_role("group").bounding_box()
        assert 0 <= panel["x"] <= 320 - panel["width"] + 1
        assert 0 <= panel["y"] <= 470 - panel["height"] + 1
        page.keyboard.press("Escape")
        assert trigger.evaluate("e=>e===document.activeElement")


def test_equivalent_replay_at_each_step(page):
    page.evaluate("replay=true")
    for example in IDS:
        traces = []
        for enhanced in (False, True):
            page.evaluate("args=>mount(...args)", [example, enhanced])
            traces.append(page.evaluate("""demo.steps.map(s=>{
                demo.act(s.action,s.value);
                return structuredClone(demo.snapshot());
            })"""))
        assert traces[0] == traces[1], example


def test_preview_pointer_and_resize(page):
    start(page, 4)
    source = page.get_by_role("button", name="Preview North pier")
    source.hover()
    preview = page.get_by_role("region", name="North pier preview")
    if page.evaluate("variant"):
        assert preview.is_visible()
        right = preview.bounding_box()
        handle = preview.get_by_text("North pier", exact=True).bounding_box()
        page.mouse.move(handle["x"] + 8, handle["y"] + 8)
        page.mouse.down()
        page.mouse.move(35, handle["y"] + 8, steps=4)
        page.mouse.up()
        assert preview.bounding_box()["x"] < right["x"]
    else:
        assert not preview.is_visible()
        source.tap()
    page.set_viewport_size({"width": 300, "height": 560})
    box = preview.bounding_box()
    assert 0 <= box["x"] <= 300 - box["width"] + 1
    page.keyboard.press("Escape")
    assert source.evaluate("el=>el===document.activeElement")
    assert not preview.is_visible()
