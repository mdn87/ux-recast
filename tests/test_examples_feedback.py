"""Chromium tests for the feedback comparisons, each mounted alone in a tiny harness.

Expected values live here, never in the rendered examples. Pointer and touch
input is browser emulation, not a physical device.
"""
import os
import re
from pathlib import Path

import pytest

SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "skills/explore-interactions/assets/comparisons/feedback.js"
)
IDS = [
    "button-to-progress", "skeleton-handoff", "toggle-squash", "hold-to-confirm",
    "tab-pill-glide", "search-expand", "magnetic-button", "liquid-heart", "recover-notice",
]
SIDES = pytest.mark.parametrize("enhanced", [False, True], ids=["plain", "enhanced"])

HARNESS = """
window.defs = {}; window.faults = [];
window.register = (id, make) => {
  if (defs[id]) faults.push("registered twice: " + id);
  defs[id] = make;
};
window.mount = (id, enhanced, history = []) => {
  window.live?.stop.abort();
  const root = document.querySelector("#root");
  root.replaceChildren();
  const live = window.live = {log: [], reports: [], stop: new AbortController(), depth: 0, replaying: true};
  let ready = false;
  const act = (action, value) => {
    live.depth++;
    try { live.demo.act(action, value); } finally { live.depth--; }
  };
  live.demo = defs[id]({
    root, enhanced, signal: live.stop.signal,
    emit(action, value = null) {
      if (!ready) faults.push("emit during init: " + action);
      if (live.depth) faults.push("emit from act: " + action);
      if (JSON.stringify(JSON.parse(JSON.stringify(value))) !== JSON.stringify(value)) faults.push("unsafe value");
      live.log.push([action, value]);
      act(action, value);
    },
    report(text) { live.reports.push(text); },
    reduced: () => matchMedia("(prefers-reduced-motion: reduce)").matches || document.documentElement.dataset.reduced === "true",
    replaying: () => live.replaying,
    escape: text => String(text).replace(/[&<>"']/g, c => "&#" + c.charCodeAt(0) + ";"),
  });
  ready = true;
  history.forEach(([action, value]) => act(action, value));
  live.replaying = false;
  live.act = act;
  return live.demo.steps;
};
window.snap = () => JSON.parse(JSON.stringify(live.demo.snapshot()));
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
    page = browser.new_page(viewport={"width": 900, "height": 900}, has_touch=True)
    errors, network = [], []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("request", lambda r: network.append(r.url) if r.url.startswith("http") else None)
    page.set_default_timeout(3000)
    page.set_content(
        '<!doctype html><html lang="en"><body style="margin:12px"><button id="outside">Outside</button>'
        '<div id="root"></div></body></html>'
    )
    page.add_script_tag(content=HARNESS)
    page.add_script_tag(content=SCRIPT.read_text(encoding="utf-8"))
    yield page
    faults = page.evaluate("faults")
    page.close()
    assert errors == [] and network == [] and faults == []


def mount(page, key, enhanced):
    return page.evaluate("([id, enhanced]) => mount(id, enhanced)", [key, enhanced])


def act(page, action, value=None):
    page.evaluate("([a, v]) => live.act(a, v)", [action, value])


def snap(page):
    return page.evaluate("snap()")


def button(page, name, exact=True):
    return page.locator("#root").get_by_role("button", name=name, exact=exact)


def focused(page):
    return page.evaluate(
        "() => { const e = document.activeElement; return e.getAttribute('aria-label') || e.innerText || e.tagName; }"
    )


def reports(page):
    return page.evaluate("live.reports")


# Shared contract


def test_blocks_are_separated(page):
    for key in IDS:
        mount(page, key, True)
        assert page.evaluate("getComputedStyle(document.querySelector('#root .fb')).rowGap") == "12px"


def test_registers_each_assigned_id_once(page):
    assert page.evaluate("Object.keys(defs)") == IDS


def test_source_stays_self_contained():
    source = SCRIPT.read_text(encoding="utf-8")
    for banned in ("innerHTML", "insertAdjacentHTML", "setTimeout", "setInterval", "requestAnimationFrame",
                   "eval(", "import ", "fetch(", "XMLHttpRequest", "localStorage", "Math.random", "Date.now"):
        assert banned not in source, banned
    assert not re.search(r"https?://(?!www\.w3\.org/2000/svg)", source)


@pytest.mark.parametrize("key", IDS)
def test_same_steps_state_and_announcements_on_both_sides(page, key):
    runs = []
    for enhanced in (False, True):
        steps = mount(page, key, enhanced)
        assert len(steps) >= 4 and all(set(s) >= {"label", "action"} for s in steps)
        trail = [snap(page)]
        for step in steps:
            act(page, step["action"], step.get("value"))
            trail.append(snap(page))
        runs.append((steps, trail, reports(page)))
    assert runs[0] == runs[1]
    assert runs[0][1][0] != runs[0][1][-1]


@pytest.mark.parametrize("key", IDS)
def test_switching_after_any_step_restores_state_silently(page, key):
    steps = mount(page, key, False)
    history = []
    for step in steps:
        history.append([step["action"], step.get("value")])
        mount(page, key, False)
        for action, value in history:
            act(page, action, value)
        expected = snap(page)
        page.locator("#outside").focus()
        page.evaluate("([id, h]) => mount(id, true, h)", [key, history])
        assert snap(page) == expected, step["label"]
        assert reports(page) == []
        assert focused(page) == "Outside"


@SIDES
@pytest.mark.parametrize("key", IDS)
def test_controls_are_named_sized_and_reflow(page, key, enhanced):
    for width in (900, 300):
        page.set_viewport_size({"width": width, "height": 900})
        steps = mount(page, key, enhanced)
        for step in [None, *steps]:
            if step:
                act(page, step["action"], step.get("value"))
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (width, step)
            bad = page.evaluate("""() => [...document.querySelectorAll('#root :is(button,input,select)')]
              .filter(e => e.checkVisibility())
              .filter(e => {
                const box = (e.closest('label') || e).getBoundingClientRect();
                const name = e.getAttribute('aria-label') || e.getAttribute('aria-labelledby') || e.labels?.[0]?.innerText || e.innerText;
                return box.height < 43.5 || !name || !name.trim();
              }).map(e => e.outerHTML)""")
            assert bad == [], (width, step)
            ids = page.evaluate("[...document.querySelectorAll('#root [id]')].map(e => e.id)")
            assert len(ids) == len(set(ids))


@SIDES
@pytest.mark.parametrize("key", IDS)
def test_text_contrast_and_visible_focus(page, key, enhanced):
    mount(page, key, enhanced)
    low = page.evaluate("""() => {
      const parse = c => c.match(/[\\d.]+/g).map(Number);
      const lum = c => c.slice(0, 3).map(v => (v /= 255) <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4)
        .reduce((sum, v, i) => sum + v * [.2126, .7152, .0722][i], 0);
      return [...document.querySelectorAll('#root *')].filter(e => e.checkVisibility() && e.tagName !== 'STYLE'
        && [...e.childNodes].some(n => n.nodeType === 3 && n.data.trim())).map(e => {
        let p = e, bg = [255, 255, 255];
        for (; p; p = p.parentElement) {
          const c = parse(getComputedStyle(p).backgroundColor);
          if (c.length < 4 || c[3] === 1) { bg = c; break; }
        }
        const a = lum(parse(getComputedStyle(e).color)), b = lum(bg);
        return [(Math.max(a, b) + .05) / (Math.min(a, b) + .05), e.innerText];
      }).filter(([ratio]) => ratio < 4.5);
    }""")
    assert low == []
    page.locator("#outside").focus()
    page.keyboard.press("Tab")
    assert page.evaluate("document.querySelector('#root').contains(document.activeElement)")
    assert page.evaluate("""() => {
      const style = getComputedStyle(document.activeElement);
      return style.outlineStyle !== 'none' && parseFloat(style.outlineWidth) >= 2;
    }""")


@pytest.mark.parametrize("how", ["system", "preview"])
@pytest.mark.parametrize("key", IDS)
def test_reduced_motion_removes_movement_without_changing_results(page, key, how):
    steps = mount(page, key, True)
    for step in steps:
        act(page, step["action"], step.get("value"))
    expected = snap(page)
    if how == "system":
        page.emulate_media(reduced_motion="reduce")
    else:
        page.evaluate("document.documentElement.dataset.reduced = 'true'")
    steps = mount(page, key, True)
    for step in steps:
        act(page, step["action"], step.get("value"))
        moving = page.evaluate("""() => document.querySelector('#root').getAnimations({subtree: true})
          .filter(a => a.effect.getTiming().easing !== 'steps(1)' && !a.effect.target.matches('.fb-cue'))
          .map(a => a.effect.target.className)""")
        assert moving == [], step["label"]
    assert snap(page) == expected


@pytest.mark.parametrize("key", IDS)
def test_forced_colors_keep_control_edges(page, key):
    page.emulate_media(forced_colors="active")
    mount(page, key, True)
    assert page.evaluate("""() => [...document.querySelectorAll('#root button')].filter(e => e.checkVisibility())
      .every(e => parseFloat(getComputedStyle(e).borderTopWidth) >= 1)""")


# Button to progress. Acceptance worked example 2.


@SIDES
def test_export_enter_tap_and_key_repeat_dispatch_once(page, enhanced):
    mount(page, "button-to-progress", enhanced)
    export = button(page, "Export report")
    export.focus()
    page.keyboard.down("Enter")
    page.keyboard.down("Enter")
    page.keyboard.down("Enter")
    page.keyboard.up("Enter")
    export.tap(force=True)
    state = snap(page)
    assert (state["dispatches"], state["writes"], state["phase"]) == (1, [], "pending")
    assert state["ignored"] >= 1
    assert focused(page).startswith("Export report")
    assert export.get_attribute("aria-disabled") == "true"
    text = page.locator("#root").inner_text()
    assert "%" not in text and "Exported" not in text


@SIDES
def test_export_progress_is_measured_and_monotonic(page, enhanced):
    mount(page, "button-to-progress", enhanced)
    button(page, "Export report").click()
    act(page, "progress", {"attempt": 1, "done": 2, "total": 8})
    assert "25%" in page.locator("#root").inner_text()
    act(page, "progress", {"attempt": 1, "done": 6, "total": 8})
    act(page, "progress", {"attempt": 1, "done": 3, "total": 8})
    act(page, "progress", {"attempt": 1, "done": 9, "total": 8})
    act(page, "progress", {"attempt": 1, "done": 1, "total": 0})
    assert snap(page)["done"] == 6
    act(page, "progress", {"attempt": 1, "done": 8, "total": 8})
    assert snap(page)["phase"] == "pending" and snap(page)["writes"] == []
    act(page, "complete", {"attempt": 1})
    before = reports(page)
    act(page, "complete", {"attempt": 1})
    act(page, "progress", {"attempt": 1, "done": 7, "total": 8})
    state = snap(page)
    assert state["phase"] == "done" and state["writes"] == ["export-1"] and len(state["receipts"]) == 1
    assert reports(page) == before


@SIDES
def test_export_cancel_then_late_replies_then_retry(page, enhanced):
    mount(page, "button-to-progress", enhanced)
    export = button(page, "Export report")
    export.click()
    cancel = button(page, "Cancel export")
    cancel.focus()
    page.keyboard.press("Enter")
    assert snap(page)["phase"] == "cancelling"
    assert "Cancelled" not in page.locator("#root .fb-status").inner_text()
    button(page, "Confirm cancellation").click()
    act(page, "complete", {"attempt": 1})
    assert snap(page)["writes"] == [] and snap(page)["phase"] == "cancelled"
    export.click()
    act(page, "progress", {"attempt": 1, "done": 7, "total": 8})
    act(page, "complete", {"attempt": 1})
    act(page, "reject", {"attempt": 1})
    state = snap(page)
    assert (state["phase"], state["attempt"], state["done"], state["dispatches"]) == ("pending", 2, 0, 2)
    act(page, "complete", {"attempt": 2})
    assert snap(page)["writes"] == ["export-2"]


@SIDES
def test_export_focus_moves_to_live_control_when_cancel_disappears(page, enhanced):
    mount(page, "button-to-progress", enhanced)
    button(page, "Export report").click()
    button(page, "Cancel export").focus()
    act(page, "complete", {"attempt": 1})
    assert focused(page).startswith("Export report")


@SIDES
@pytest.mark.parametrize("written", [True, False])
def test_export_lost_reply_reconciles_before_any_retry(page, enhanced, written):
    mount(page, "button-to-progress", enhanced)
    export = button(page, "Export report")
    export.click()
    act(page, "lose", {"attempt": 1, "written": written})
    assert snap(page)["phase"] == "unknown"
    export.click(force=True)
    assert snap(page)["dispatches"] == 1
    button(page, "Check export status").click()
    state = snap(page)
    assert state["lookups"] == 1 and state["dispatches"] == 1
    if written:
        assert state["phase"] == "done" and state["writes"] == ["export-1"]
        export.click(force=True)
        assert snap(page)["dispatches"] == 1
    else:
        assert state["phase"] == "failed" and state["writes"] == []
        export.click()
        act(page, "complete", {"attempt": 1})
        act(page, "complete", {"attempt": 2})
        assert snap(page)["writes"] == ["export-2"]


@SIDES
def test_export_rejection_keeps_inputs_and_retry_writes_once(page, enhanced):
    mount(page, "button-to-progress", enhanced)
    page.get_by_label("Format").select_option("csv")
    button(page, "Export report").click()
    assert page.get_by_label("Format").is_disabled()
    button(page, "Reject request").click()
    assert page.get_by_label("Format").input_value() == "csv"
    assert "storage is full" in page.locator("#root").inner_text()
    button(page, "Export report").click()
    button(page, "Confirm success").click()
    button(page, "Confirm success").click()
    state = snap(page)
    assert state["writes"] == ["export-2"] and [r["op"] for r in state["receipts"]] == ["export-2"]
    assert state["format"] == "csv"
    assert sum("submitted" in line for line in reports(page)) == 1


@SIDES
def test_export_receipt_stages_need_their_own_evidence(page, enhanced):
    mount(page, "button-to-progress", enhanced)
    act(page, "deliver", {"attempt": 1})
    button(page, "Export report").click()
    act(page, "deliver", {"attempt": 1})
    act(page, "resume", {"attempt": 1})
    assert snap(page)["receipts"] == []
    act(page, "complete", {"attempt": 1})
    act(page, "resume", {"attempt": 1})
    assert snap(page)["receipts"][0]["stage"] == "submitted"
    button(page, "Confirm delivery").click()
    act(page, "deliver", {"attempt": 1})
    assert snap(page)["receipts"][0]["stage"] == "delivered"
    button(page, "Dismiss notice").click()
    assert "export-1" in page.locator("#root .fb-receipts").inner_text()
    button(page, "Confirm work resumed").click()
    assert snap(page)["receipts"] == [{"op": "export-1", "stage": "resumed"}]
    button(page, "Start a new export").click()
    assert snap(page)["attempt"] == 2 and len(snap(page)["receipts"]) == 1


# Skeleton handoff


@SIDES
def test_loading_ignores_the_obsolete_answer_and_keeps_input(page, enhanced):
    mount(page, "skeleton-handoff", enhanced)
    load = button(page, "Refresh deliveries")
    load.click()
    slot = page.locator("#root .fb-slot")
    height = slot.bounding_box()["height"]
    note = page.get_by_label("Note for the driver")
    note.click()
    page.keyboard.type("Ring")
    load.click()
    note.focus()
    act(page, "reply", {"request": 2})
    page.keyboard.press("End")
    page.keyboard.type(" bell")
    assert note.input_value() == "Ring bell"
    shown = slot.inner_text()
    act(page, "reply", {"request": 1})
    assert slot.inner_text() == shown
    state = snap(page)
    assert (state["shown"], state["dispatches"], state["note"]) == (2, 2, "Ring bell")
    assert slot.bounding_box()["height"] == height
    assert "%" not in page.locator("#root").inner_text()


@SIDES
def test_loading_ignores_an_old_answer_while_the_new_one_is_pending(page, enhanced):
    mount(page, "skeleton-handoff", enhanced)
    act(page, "load")
    act(page, "load")
    act(page, "reply", {"request": 1})
    act(page, "fail", {"request": 1})
    assert (snap(page)["phase"], snap(page)["shown"]) == ("waiting", None)
    act(page, "reply", {"request": 2})
    assert (snap(page)["phase"], snap(page)["shown"]) == ("ready", 2)


@SIDES
def test_offline_with_and_without_a_saved_copy(page, enhanced):
    mount(page, "skeleton-handoff", enhanced)
    act(page, "load", "instant")
    assert snap(page)["phase"] == "ready"
    page.get_by_label("Offline").check()
    button(page, "Refresh deliveries").click()
    state = snap(page)
    assert state["phase"] == "cached" and state["dispatches"] == 1
    assert "Saved copy" in page.locator("#root .fb-slot").inner_text()
    button(page, "Delete saved copy").click()
    button(page, "Refresh deliveries").click()
    assert snap(page)["phase"] == "empty" and snap(page)["dispatches"] == 1
    page.get_by_label("Offline").uncheck()
    button(page, "Refresh deliveries").click()
    button(page, "Fail current request").click()
    assert snap(page)["phase"] == "failed"
    button(page, "Refresh deliveries").click()
    button(page, "Answer current request").click()
    assert snap(page)["phase"] == "ready" and snap(page)["shown"] == 3


@SIDES
def test_going_offline_discards_the_request_in_flight(page, enhanced):
    mount(page, "skeleton-handoff", enhanced)
    act(page, "load")
    act(page, "connection", "offline")
    act(page, "reply", {"request": 1})
    assert snap(page)["phase"] == "empty" and snap(page)["shown"] is None


def test_only_enhanced_draws_a_placeholder(page):
    for enhanced in (False, True):
        mount(page, "skeleton-handoff", enhanced)
        act(page, "load")
        assert page.locator("#root .fb-bone").count() == (3 if enhanced else 0)
        assert "Loading deliveries" in page.locator("#root").inner_text()
        assert page.locator("#root .fb-slot").get_attribute("aria-busy") == "true"


# Toggle squash


@SIDES
def test_toggle_space_twice_and_a_later_rejection(page, enhanced):
    mount(page, "toggle-squash", enhanced)
    toggle = page.get_by_role("switch" if enhanced else "checkbox", name="Live updates")
    toggle.press("Space")
    assert toggle.is_checked() and snap(page)["confirmed"] is False
    toggle.press("Space")
    act(page, "ok", 2)
    act(page, "ok", 1)
    state = snap(page)
    assert (state["shown"], state["confirmed"], state["dispatches"], state["writes"]) == (False, False, 2, 1)
    toggle.press("Space")
    act(page, "fail", 3)
    assert not toggle.is_checked()
    assert page.locator("#root .fb-value").inner_text() == "Off"
    assert focused(page) in ("INPUT", "Live updates")
    button(page, "Try On again").press("Enter")
    assert toggle.is_checked() and toggle.evaluate("e => e === document.activeElement")
    act(page, "ok", 4)
    act(page, "ok", 4)
    state = snap(page)
    assert (state["shown"], state["confirmed"], state["writes"]) == (True, True, 2)


@SIDES
def test_toggle_old_failure_cannot_roll_back_the_new_choice(page, enhanced):
    mount(page, "toggle-squash", enhanced)
    act(page, "set", True)
    act(page, "ok", 1)
    act(page, "set", False)
    act(page, "set", True)
    act(page, "fail", 2)
    assert snap(page)["shown"] is True
    act(page, "ok", 3)
    assert snap(page)["confirmed"] is True


# Hold to confirm


def test_hold_release_early_blur_escape_and_completion(page):
    mount(page, "hold-to-confirm", True)
    hold = button(page, "Hold to archive")
    hold.press("Space", delay=80)
    assert (snap(page)["phase"], snap(page)["archives"]) == ("active", 0)
    box = hold.bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    page.mouse.move(x, y)
    page.mouse.down()
    assert snap(page)["phase"] == "armed"
    page.mouse.move(x, y + 200)
    assert snap(page)["phase"] == "active"
    page.mouse.up()
    page.mouse.move(x, y)
    page.mouse.down()
    page.keyboard.press("Escape")
    page.wait_for_timeout(1050)
    page.mouse.up()
    assert snap(page)["archives"] == 0
    hold.focus()
    page.keyboard.down("Enter")
    page.evaluate("window.dispatchEvent(new Event('blur'))")
    page.wait_for_timeout(1050)
    page.keyboard.up("Enter")
    assert snap(page)["archives"] == 0
    hold.press("Space", delay=1150)
    assert (snap(page)["phase"], snap(page)["archives"]) == ("archived", 1)
    assert focused(page) == "Undo archive"
    page.keyboard.press("Enter")
    assert (snap(page)["phase"], snap(page)["restores"]) == ("active", 1)
    hold.hover()
    page.mouse.down()
    page.wait_for_timeout(1150)
    page.mouse.up()
    assert (snap(page)["phase"], snap(page)["archives"], snap(page)["restores"]) == ("archived", 2, 1)


def test_restored_hold_has_a_direct_exit_and_a_new_press_starts_over(page):
    page.evaluate("mount('hold-to-confirm', true, [['begin', 'hold']])")
    assert button(page, "Keep note").is_visible() and button(page, "Archive now").is_visible()
    page.wait_for_timeout(1100)
    hold = button(page, "Hold to archive")
    cue = page.locator("#root .fb-cue")
    hold.focus()
    page.keyboard.down("Space")
    assert not cue.is_visible() and not button(page, "Archive now").is_visible()
    page.keyboard.up("Space")
    assert (snap(page)["phase"], snap(page)["archives"]) == ("active", 0)
    page.evaluate("mount('hold-to-confirm', true, [['begin', 'hold']])")
    button(page, "Keep note").click()
    assert snap(page)["phase"] == "active"
    for reduced in ("no-preference", "reduce"):
        page.emulate_media(reduced_motion=reduced)
        hold.focus()
        page.keyboard.down("Space")
        cue.wait_for(state="visible")
        page.keyboard.up("Space")
        assert snap(page)["phase"] == "archived", reduced
        button(page, "Undo archive").click()


@SIDES
def test_untimed_confirmation_is_direct_and_happens_once(page, enhanced):
    mount(page, "hold-to-confirm", enhanced)
    start = button(page, "Archive without holding" if enhanced else "Archive note")
    start.press("Enter")
    assert focused(page) == "Keep note"
    page.keyboard.press("Escape")
    assert snap(page)["phase"] == "active" and focused(page) == start.inner_text()
    start.press("Enter")
    button(page, "Archive now").focus()
    for _ in range(3):
        page.keyboard.down("Enter")
    page.keyboard.up("Enter")
    act(page, "confirm")
    assert (snap(page)["phase"], snap(page)["archives"], snap(page)["restores"]) == ("archived", 1, 0)
    button(page, "Undo archive").click()
    assert snap(page)["phase"] == "active" and focused(page) == start.inner_text()


# Tab pill glide


@SIDES
def test_tabs_agree_after_quick_arrows(page, enhanced):
    mount(page, "tab-pill-glide", enhanced)
    page.get_by_role("tab", name="Day").focus()
    page.keyboard.press("ArrowRight")
    page.keyboard.press("ArrowRight")
    month = page.get_by_role("tab", name="Month")
    assert month.get_attribute("aria-selected") == "true"
    assert month.evaluate("e => e === document.activeElement")
    assert page.get_by_role("tabpanel", name="Month").is_visible()
    assert page.locator("#root [role=tab][tabindex='0']").count() == 1
    if enhanced:
        page.evaluate("document.querySelector('#root').getAnimations({subtree: true}).forEach(a => a.finish())")
        pill, tab = page.locator("#root .fb-pill").bounding_box(), month.bounding_box()
        assert abs(pill["x"] - tab["x"]) < 1.5 and abs(pill["width"] - tab["width"]) < 1.5
    page.keyboard.press("ArrowRight")
    assert snap(page)["selected"] == "day"
    page.keyboard.press("End")
    page.keyboard.press("Home")
    button(page, "Previous view").click()
    assert snap(page)["selected"] == "month"
    act(page, "select", "year")
    assert snap(page)["selected"] == "month"


# Search expand


@SIDES
def test_search_filter_never_hides_and_escape_returns_focus(page, enhanced):
    mount(page, "search-expand", enhanced)
    field = page.get_by_role("searchbox", name="Search notes")
    if enhanced:
        assert not field.is_visible()
        button(page, "Search").press("Enter")
        assert field.evaluate("e => e === document.activeElement")
    field.click()
    page.keyboard.type("tea")
    assert snap(page)["matches"] == ["Tea order", "Team lunch"]
    page.keyboard.press("Escape")
    state = snap(page)
    assert state["query"] == "tea" and state["open"] is False
    assert "2 of 6 notes match “tea”" in page.locator("#root").inner_text()
    assert field.is_visible() is not enhanced
    assert focused(page) == ("Search" if enhanced else "INPUT")
    button(page, "Clear filter").click()
    assert snap(page)["query"] == "" and len(snap(page)["matches"]) == 6
    assert focused(page) == ("Search" if enhanced else "INPUT")
    if enhanced:
        button(page, "Search").click()
    field.fill("zebra")
    assert "No notes match" in page.locator("#root").inner_text()
    field.fill('<img src=x onerror="faults.push(1)">')
    assert page.locator("#root img").count() == 0
    button(page, "Clear filter").click()
    assert field.input_value() == "" and page.locator("#root li:visible").count() == 6


# Magnetic button


@SIDES
def test_magnetic_target_never_moves_and_needs_no_hover(page, enhanced):
    mount(page, "magnetic-button", enhanced)
    add = button(page, "Add visit slot")
    before = add.bounding_box()
    page.mouse.move(before["x"] + before["width"] - 4, before["y"] + 4)
    page.wait_for_timeout(350)
    face = page.locator("#root .fb-face")
    lean = face.evaluate("e => getComputedStyle(e).transform")
    assert (lean not in ("none", "matrix(1, 0, 0, 1, 0, 0)")) is enhanced
    assert add.bounding_box() == before
    assert add.evaluate("e => getComputedStyle(e).cursor") in ("pointer", "default", "auto")
    assert page.evaluate("live.log") == []

    def counts():
        state = snap(page)
        return state["slots"], state["changes"], state["ignored"]

    page.mouse.click(before["x"] + 2, before["y"] + before["height"] / 2)
    assert counts() == (1, 1, 0)
    add.press("Enter")
    assert counts() == (2, 2, 0)
    add.tap()
    assert counts() == (3, 3, 0)
    # Chromium keeps any tapped button :active for about 150 ms after its click. If that
    # ends between Space down and up, the browser cancels the key press, so let it end first.
    page.wait_for_function("e => !e.matches(':active')", arg=add.element_handle())
    add.press("Space")  # A fourth slot is refused.
    assert counts() == (3, 3, 1)
    button(page, "Remove last slot").click()
    add.click()
    assert (snap(page)["slots"], snap(page)["changes"]) == (3, 5)


def test_magnetic_lean_stops_when_motion_is_reduced_midway(page):
    mount(page, "magnetic-button", True)
    act(page, "approach", [1, -1])
    face = page.locator("#root .fb-face")
    page.wait_for_timeout(350)
    assert face.evaluate("e => getComputedStyle(e).transform") != "none"
    page.emulate_media(reduced_motion="reduce")
    assert face.evaluate("e => getComputedStyle(e).transform") == "none"


# Liquid heart


@SIDES
def test_heart_state_name_and_list_agree(page, enhanced):
    mount(page, "liquid-heart", enhanced)
    heart = button(page, "Favorite")
    for expected in ("true", "false", "true"):
        heart.press("Space")
        assert heart.get_attribute("aria-pressed") == expected
        assert snap(page)["saved"] is (expected == "true")
        listed = page.locator("#root .fb-list").inner_text()
        assert ("Fern Trail" in listed) is (expected == "true")
    act(page, "set", True)
    assert snap(page)["changes"] == 3 and snap(page)["ignored"] == 1
    button(page, "Undo last change").click()
    assert snap(page)["saved"] is False
    heart.focus()
    for _ in range(4):
        page.keyboard.down("Enter")
    page.keyboard.up("Enter")
    assert snap(page)["saved"] is True


# Recover notice


@SIDES
def test_notices_never_take_focus_and_recovery_survives_dismissal(page, enhanced):
    mount(page, "recover-notice", enhanced)
    save = button(page, "Save draft")
    for _ in range(3):
        save.press("Enter")
        assert focused(page) == "Save draft"
    assert reports(page) == ["Draft saved."]
    assert snap(page)["log"][0]["count"] == 3
    button(page, "Archive Field notes").click()
    act(page, "dismiss", 2)
    act(page, "tick", 60)
    assert snap(page)["notices"] == []
    log = page.locator("#root .fb-log")
    log.get_by_role("button", name="Undo archive of Field notes").click()
    state = snap(page)
    assert state["archived"] == [] and state["writes"] == 5
    act(page, "undo", 2)
    assert snap(page)["writes"] == 5
    assert "Field notes restored." in reports(page)


@SIDES
def test_failure_persists_until_one_retry_resolves_it(page, enhanced):
    mount(page, "recover-notice", enhanced)
    button(page, "Upload photo").click()
    button(page, "Upload photo").click()
    act(page, "tick", 600)
    state = snap(page)
    assert state["notices"] == [1] and state["writes"] == 0 and state["log"][0]["count"] == 2
    assert len([r for r in reports(page) if "failed" in r]) == 1
    page.locator("#root .fb-log").get_by_role("button", name="Retry photo upload").click()
    act(page, "retry", 1)
    state = snap(page)
    assert state["writes"] == 1 and state["notices"] == [] and state["log"][0]["status"] == "resolved"
    assert focused(page) != "BODY"


@SIDES
def test_old_undo_cannot_reverse_a_newer_archive(page, enhanced):
    mount(page, "recover-notice", enhanced)
    act(page, "archive", "notes")
    act(page, "undo", 1)
    act(page, "archive", "notes")
    act(page, "undo", 1)
    assert snap(page)["archived"] == ["notes"]
    act(page, "undo", 2)
    assert snap(page)["archived"] == []


def test_focused_notice_does_not_expire_and_dismiss_keeps_focus(page):
    mount(page, "recover-notice", True)
    button(page, "Save draft").click()
    button(page, "Archive Field notes").click()
    dismiss = page.locator("#root .fb-notices").get_by_role("button", name="Dismiss: Field notes archived")
    dismiss.focus()
    act(page, "tick", 60)
    assert snap(page)["notices"] == [1, 2]
    assert dismiss.evaluate("e => e === document.activeElement")
    page.keyboard.press("Enter")
    assert snap(page)["notices"] == [1] and snap(page)["archived"] == ["notes"]
    assert focused(page) != "BODY"
    act(page, "tick", 60)
    assert snap(page)["notices"] == []
    button(page, "Save draft").click()
    button(page, "Pause notices").click()
    button(page, "Pass 5 seconds").click()
    assert len(snap(page)["notices"]) == 1
    button(page, "Resume notices").click()
    button(page, "Pass 5 seconds").click()
    assert snap(page)["notices"] == []


def test_listeners_end_with_the_run(page):
    mount(page, "hold-to-confirm", True)
    hold = button(page, "Hold to archive")
    hold.hover()
    page.mouse.down()
    page.evaluate("window.old = live; mount('toggle-squash', true)")
    size = page.evaluate("old.log.length")
    page.evaluate("window.dispatchEvent(new Event('blur'))")
    page.mouse.up()
    assert page.evaluate("old.log.length") == size
