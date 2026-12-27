"""Exercises through the script-only sandbox in the packaged gallery."""
import json

import pytest

from ux_recast import toolkit


@pytest.fixture(scope="module")
def gallery(tmp_path_factory):
    path = tmp_path_factory.mktemp("gallery-actions") / "library.html"
    assert toolkit.main(["gallery", "--view", "scenarios", "--out", str(path)]) == 0
    return path.as_uri()


@pytest.fixture
def page(browser):
    page = browser.new_page(viewport={"width": 1250, "height": 980}, has_touch=True)
    page.set_default_timeout(4300)
    page.context.set_offline(True)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("request", lambda r: errors.append(r.url) if r.url.startswith(("https:", "http:")) else None)
    yield page
    page.close()
    assert not errors


def open_demo(page, gallery, key, side):
    page.goto(f"{gallery}#{key}/{side}")
    page.locator("#step:enabled").wait_for()
    page.locator(f'#results [data-id="{key}"][aria-current]').wait_for()
    return page.frame_locator("#preview")


@pytest.mark.parametrize("side", ["plain", "enhanced"])
def test_guided_controls_retain_focus(page, gallery, side):
    from playwright.sync_api import expect

    f = open_demo(page, gallery, "origin-aware-menu", side)
    step = page.locator("#step")
    step.press("Enter")
    expect(page.locator("#stepCount")).to_have_text("1 / 7")
    expect(step).to_be_focused(timeout=1200)
    other = page.locator("#plain" if side == "enhanced" else "#enhanced")
    other.click()
    expect(page.locator("#stepCount")).to_have_text("1 / 7")
    expect(other).to_be_focused()
    step.focus()
    page.keyboard.press("Space")
    expect(page.locator("#stepCount")).to_have_text("2 / 7")
    expect(step).to_be_focused()
    play = page.locator("#play")
    play.press("Enter")
    expect(page.locator("#stepCount")).to_have_text("3 / 7")
    expect(play).to_be_focused()
    page.keyboard.press("Space")
    expect(play).to_have_text("Play")
    replay = page.locator("#replay")
    replay.click()
    expect(page.locator("#events li")).to_have_count(1)
    expect(replay).to_be_focused()
    page.locator("#reset").click()
    page.locator("#step:enabled").wait_for()
    trigger = f.get_by_role("button", name="Sort by Newest")
    trigger.press("Enter")
    expect(f.get_by_role("button", name="Newest", exact=True)).to_be_focused()
    page.keyboard.press("ArrowDown")
    expect(f.get_by_role("button", name="Oldest", exact=True)).to_be_focused()
    page.keyboard.press("Escape")
    expect(trigger).to_be_focused()


def active_state(page):
    return json.loads(page.locator("#snapshot").text_content())


def test_bad_link_never_silently_opens_the_first_example(page, gallery):
    page.goto(gallery + "#unknown-bookmark/enhanced")
    assert page.locator("#empty").is_visible()
    assert not page.locator("#preview").count()
    page.locator("#clear").click()
    page.locator("#step:enabled").wait_for()


def test_finishing_the_last_step_keeps_a_keyboard_anchor(page, gallery):
    from playwright.sync_api import expect

    open_demo(page, gallery, "origin-aware-menu", "enhanced")
    step = page.locator("#step")
    for n in range(1, 8):
        step.press("Enter")
        expect(page.locator("#stepCount")).to_have_text(f"{n} / 7")
        expect(step).to_be_focused(timeout=1000)
    expect(step).to_be_disabled()
    page.keyboard.press("Space")
    expect(page.locator("#stepCount")).to_have_text("7 / 7")
    page.keyboard.press("Tab")
    expect(page.locator("#replay")).to_be_focused()


@pytest.mark.parametrize("side", ["plain", "enhanced"])
def test_dependencies_are_immediate_and_directional(page, gallery, side):
    from playwright.sync_api import expect

    f = open_demo(page, gallery, "canvas-navigation", side)
    assert page.locator("#stepCount").text_content() == "0 / 8"
    page.locator("#exercise").select_option("dependencies")
    f.locator("#blockers").wait_for()
    ids = lambda group: f.locator(f"#{group} [data-item]").evaluate_all("a=>a.map(n=>n.dataset.item)")
    assert ids("blockers") == ["A", "B"] and ids("dependents") == ["D", "E"]
    f.locator('#dependents [data-item="D"]').press("Enter")
    assert ids("blockers") == ["C"] and ids("dependents") == ["F"]
    f.locator("#backToItem").click()
    f.locator("#removeWhatIf").click()
    assert "D, E" in f.locator("#impact").text_content() and "F" in f.locator("#impact").text_content()
    f.locator("#reciprocal").check()
    assert ids("blockers") == ["A", "B", "E"] and ids("dependents") == ["D", "E"]
    if side == "enhanced":
        edges = f.locator("[data-edge]")
        assert sorted(edges.evaluate_all("a=>a.map(n=>n.dataset.edge)")) == ["AC","BC","CD","CE","EC"]
        for name in ("Zoom in", "Pan right", "Fit"):
            button = f.get_by_role("button", name=name, exact=True)
            button.press("Enter")
            expect(button).to_be_focused()
            assert ids("blockers") == ["A", "B", "E"]
    f.locator("#item").select_option("G")
    assert not ids("blockers") and not ids("dependents")
    page.locator("#enhanced" if side == "plain" else "#plain").click()
    expect(f.locator("#item")).to_have_value("G")
    page.locator("#exercise").select_option("")
    expect(page.locator("#stepCount")).to_have_text("0 / 8")


def test_preview_retargets_the_visible_rectangle_and_focus(page, gallery):
    from playwright.sync_api import expect

    f = open_demo(page, gallery, "inline-preview", "enhanced")
    page.locator("#exercise").select_option("retarget")
    panel = f.locator("#detailCard")
    a, b = f.locator("#openA"), f.locator("#openB")
    a.click()
    panel.evaluate("e=>{const m=e.getAnimations()[0]; m.pause(); m.currentTime=m.effect.getTiming().duration/2}")
    def edges():
        return panel.evaluate("e=>{let r=e.getBoundingClientRect();return [r.left,r.top,r.right,r.bottom]}")
    before = edges()
    # Invoke and freeze the replacement at its first frame, with no clock advance.
    panel.evaluate("""e=>{
      e.querySelector('#dismissCard').click();
      const m=e.getAnimations()[0];m.pause();m.currentTime=0;
    }""")
    assert max(abs(x-y) for x,y in zip(before, edges())) <= 1
    a.click()
    b.click()
    expect(panel).to_have_attribute("data-record", "B")
    page.wait_for_timeout(550)
    assert panel.count() == 1 and panel.is_visible()
    expect(b).to_be_focused()
    f.locator("#dock").click()
    page.locator("#reduce").check()
    expect(panel).to_have_attribute("data-dock","left")
    f.locator("#dock").press("Escape")
    expect(panel).to_be_hidden()
    expect(b).to_be_focused()
    page.locator("#plain").click()
    expect(f.locator("#openB")).to_be_visible()
    assert not panel.is_visible()


@pytest.mark.parametrize("side", ["plain", "enhanced"])
def test_tree_hidden_anchor_and_late_results(page, gallery, side):
    from playwright.sync_api import expect

    f = open_demo(page, gallery, "tree-navigation", side)
    f.locator("#choose-Apricot").tap()
    f.locator("#toggle-P").tap()
    f.locator("#through-Berry").tap()
    assert f.locator("#selection").text_content() == "Selected · P, Berry"
    assert not f.locator("#choose-Apricot").is_visible()
    f.locator("#toggle-Q").click()
    f.locator("#toggle-Q").click()
    berry = f.locator("#row-Berry" if side == "enhanced" else "#choose-Berry")
    berry.focus()
    f.locator("#reply-1").evaluate("e=>e.click()")
    expect(berry).to_be_focused()
    expect(f.locator("#row-Q" if side == "enhanced" else "#toggle-Q")).to_have_attribute("aria-expanded","false")
    f.locator("#toggle-Q").click()
    f.locator("#toggle-Q").click()
    f.locator("#toggle-Q").click()
    f.locator("#reply-3").click()
    f.locator("#fail-2").click()
    expect(f.locator("#choose-Quince")).to_be_visible()
    assert "failed" not in f.locator("#loadStatus").text_content().lower()
    page.locator("#plain" if side == "enhanced" else "#enhanced").click()
    expect(f.locator("#choose-Quince")).to_be_visible()
    assert not f.locator("[data-request]").count()


def test_tree_keyboard_moves_focus_without_selecting_hidden_children(page, gallery):
    from playwright.sync_api import expect

    f = open_demo(page, gallery, "tree-navigation", "enhanced")
    tree = f.get_by_role("tree")
    row = lambda k: tree.locator(f'[data-node="{k}"]')
    row("P").press("ArrowRight")
    expect(row("Almond")).to_be_focused()
    page.keyboard.press("a")
    expect(row("Apricot")).to_be_focused()
    page.keyboard.press("Space")
    page.keyboard.press("ArrowLeft")
    page.keyboard.press("ArrowLeft")
    page.keyboard.press("Shift+ArrowDown")
    expect(row("Berry")).to_be_focused()
    assert f.locator("#selection").text_content() == "Selected · P, Berry"
    page.keyboard.press("a")
    expect(row("Berry")).to_be_focused()
    assert tree.locator('[tabindex="0"]').count() == 1


@pytest.mark.parametrize("side", ["plain", "enhanced"])
def test_board_one_edit_survives_twelve_width_changes(page, gallery, side):
    from playwright.sync_api import expect

    f = open_demo(page, gallery, "responsive-board", side)
    cards = f.locator("#board [data-card]")
    order = lambda: cards.evaluate_all("a=>a.map(n=>n.dataset.card).join('')")
    assert order() == "ABCDEF"
    page.set_viewport_size({"width":390, "height":860})
    later = f.locator("#later-B")
    later.press("Enter")
    for i in range(12):
        page.set_viewport_size({"width": 390 if i%2==0 else 1470, "height":860})
        assert order() == "ACBDEF"
        expect(later).to_be_focused()
    assert "1 edit" in f.locator("#editCount").text_content()
    page.keyboard.press("Tab")
    expect(f.locator("#earlier-D")).to_be_focused()
    if side == "enhanced":
        rects = cards.evaluate_all("els=>els.map(e=>e.getBoundingClientRect().toJSON())")
        assert rects[0]["top"] == rects[3]["top"] < rects[4]["top"]
        assert rects[1]["right"] <= rects[2]["left"]
    f.locator("#undoMove").tap()
    assert order() == "ABCDEF"


@pytest.mark.parametrize("key,exercise,query,steps", [
    ("canvas-navigation", "dependencies", "inspect dependencies", 7),
    ("inline-preview", "retarget", "reverse preview", 6),
])
def test_offline_guided_exercise_and_standalone_pair(page, gallery, tmp_path, key, exercise, query, steps):
    from playwright.sync_api import expect

    page.goto(gallery)
    page.locator("#query").fill(query)
    expect(page.locator("#exercise")).to_have_value(exercise)
    page.locator("#enhanced").click()
    assert page.url.endswith(f"#{key}/enhanced/{exercise}")
    page.reload()
    expect(page.locator("#exercise")).to_have_value(exercise)
    page.locator("#reduce").check()
    step = page.locator("#step")
    step.press("Enter")
    count = page.locator("#stepCount")
    expect(count).to_have_text(f"1 / {steps}")
    before = active_state(page)
    page.locator("#plain").click()
    page.locator("#step:enabled").wait_for()
    assert active_state(page) == before
    expect(count).to_have_text(f"1 / {steps}")
    page.locator("#replay").click()
    expect(page.locator("#events li")).to_have_count(1)
    expect(page.locator("#replay")).to_be_focused(timeout=900)
    assert active_state(page) == before
    page.locator("#reset").click()
    expect(count).to_have_text(f"0 / {steps}")
    assert active_state(page) != before

    pair = tmp_path / key
    assert toolkit.main(["export", key, "--view", "scenarios", "--out", str(pair)]) == 0
    for side in ("plain", "enhanced"):
        page.goto((pair / f"{side}.html").as_uri() + "#" + exercise)
        expect(count).to_have_text(f"0 / {steps}")
        page.locator("#reduce").check()
        for i in range(steps):
            step.press("Enter")
            expect(count).to_have_text(f"{i+1} / {steps}")
        assert page.locator("#events li").count() == steps


def test_board_drag_is_only_committed_on_drop(page, gallery):
    from playwright.sync_api import expect

    f = open_demo(page, gallery, "responsive-board", "enhanced")
    grip = f.locator("#card-B .grip")
    target = f.locator("#card-C")
    for cancel in ("Escape", "resize", "lost", None):
        page.set_viewport_size({"width": 1280, "height": 930})
        grip.hover()
        page.mouse.down()
        box = target.bounding_box()
        page.mouse.move(box["x"] + 30, box["y"] + 30, steps=5)
        expect(f.locator("#sequence")).to_contain_text("position 3")
        if cancel == "Escape":
            page.keyboard.press("Escape")
        elif cancel == "resize":
            page.set_viewport_size({"width": 390, "height": 900})
        elif cancel == "lost":
            f.locator("#board").evaluate("e=>e.releasePointerCapture(1)")
            page.mouse.move(box["x"] + 31, box["y"] + 31)
        if cancel:
            expect(f.locator("#sequence")).to_contain_text("Order")
        page.mouse.up()
        expect(f.locator("#editCount")).to_have_text("0 edits" if cancel else "1 edit")
    expect(f.locator("#sequence")).to_contain_text("A → C → B")
    f.locator("#undoMove").click()
    expect(f.locator("#sequence")).to_contain_text("A → B → C")


@pytest.mark.parametrize("side", ["plain", "enhanced"])
@pytest.mark.parametrize("key", ["return-to-record", "route-return", "breadcrumb-collapse", "inline-preview"])
def test_step_owns_the_whole_keyboard_sequence(page, gallery, key, side):
    from playwright.sync_api import expect

    open_demo(page, gallery, key, side)
    step = page.locator("#step")
    count = page.locator("#stepCount")
    total = int(count.text_content().split("/")[-1])
    step.focus()
    for n in range(1, total + 1):
        page.keyboard.press("Enter" if n % 2 else "Space")
        expect(count).to_have_text(f"{n} / {total}", timeout=1400)
        expect(step).to_be_focused(timeout=500)
        if n == 1:
            other = page.locator("#plain" if side == "enhanced" else "#enhanced")
            other.click()
            page.locator("#step:enabled").wait_for()
            expect(other).to_be_focused(timeout=500)
            step.focus()


@pytest.mark.parametrize("query,key,extra", [
    ("inspect dependencies", "canvas-navigation", "dependencies"),
    ("reverse preview", "inline-preview", "retarget"),
    ("select a range in a tree", "tree-navigation", ""),
    ("reorder a board", "responsive-board", ""),
])
def test_search_result_and_picker_survive_reopen(page, gallery, tmp_path, query, key, extra):
    from playwright.sync_api import expect

    open_demo(page, gallery, "button-to-progress", "plain")
    page.locator("#query").fill(query)
    page.locator("#results button").first.click()
    anchor = f"#{key}/plain" + (f"/{extra}" if extra else "")
    assert page.url.endswith(anchor)
    page.reload()
    expect(page.locator("#results [aria-current]")).to_have_attribute("data-id", key)
    expect(page.locator("#exercise")).to_have_value(extra)
    if not extra:
        return
    pair = tmp_path / key
    assert toolkit.main(["export", key, "--view", "scenarios", "--out", str(pair)]) == 0
    page.goto((pair / "enhanced.html").as_uri())
    page.locator("#exercise").select_option(extra)
    assert page.url.endswith("#" + extra)
    page.reload()
    expect(page.locator("#exercise")).to_have_value(extra)
    page.locator("#exercise").select_option("")
    assert "#" not in page.url
    page.reload()
    expect(page.locator("#exercise")).to_have_value("")


def test_animated_close_never_loses_focus_or_reclaims_it_after_tab(page, gallery):
    from playwright.sync_api import expect

    f = open_demo(page, gallery, "inline-preview", "enhanced")
    page.locator("#exercise").select_option("retarget")
    f.locator("#openB").click()
    close = f.locator("#dismissCard")
    close.focus()
    first = close.evaluate("""e=>{
        e.click();
        const animation=e.closest('section').getAnimations()[0];
        animation.pause();
        return document.activeElement.id;
    }""")
    assert first == "openB"
    page.keyboard.press("Tab")
    assert page.evaluate("document.activeElement.id") != "preview"
    focused = page.evaluate("document.activeElement.id")
    f.locator("#detailCard").evaluate("e=>e.getAnimations()[0].finish()")
    expect(f.locator("#detailCard")).to_be_hidden()
    assert page.evaluate("document.activeElement.id") == focused


def test_narrow_ranges_offer_separate_touch_targets(page, gallery):
    page.set_viewport_size({"width": 360, "height": 860})
    f = open_demo(page, gallery, "linked-queue-range", "enhanced")
    for start in (10, 20):
        f.locator("#lo").fill(str(start))
        f.locator("#hi").fill(str(start + 1))
        f.locator("#apply").click()
        for width in (360, 1200, 390):
            page.set_viewport_size({"width": width, "height": 880})
            f.locator("#distribution").scroll_into_view_if_needed()
            centers = f.locator(".handle").evaluate_all("""els=>els.map(e=>{
                const r=e.getBoundingClientRect();
                return document.elementFromPoint(r.left+r.width/2,r.top+r.height/2)?.id;
            })""")
            assert centers == ["lower", "upper"]
        f.locator("#lower").tap()
        assert f.locator("#lo").input_value() == str(start)


def test_tree_semantics_and_recovery(page, gallery):
    from playwright.sync_api import expect

    f = open_demo(page, gallery, "tree-navigation", "enhanced")
    tree = f.get_by_role("tree")
    assert tree.get_by_role("button").count() == 0
    q = tree.get_by_role("treeitem", name="Q", exact=True)
    q.press("ArrowRight")
    expect(q).to_have_attribute("aria-busy", "true")
    f.locator("#fail-1").tap()
    expect(q).to_have_attribute("aria-busy", "false")
    f.locator("#retry").tap()
    f.locator("#empty-2").tap()
    expect(q).to_be_focused()
    expect(f.locator("#loadStatus")).to_have_text("Q has no children.")
    assert tree.locator('[tabindex="0"]').count() == 1
    q.press("ArrowLeft")
    q.press("ArrowRight")
    f.locator("#reply-3").tap()
    q.press("ArrowRight")
    expect(tree.get_by_role("treeitem", name="Quince")).to_be_focused()
    q.locator("#toggle-Q").tap()
    expect(q).to_be_focused()
    assert not tree.get_by_role("treeitem", name="Quince").count()


@pytest.mark.parametrize("side", ["plain", "enhanced"])
def test_missing_dependency_and_invalid_edges_are_recoverable(page, gallery, side):
    from playwright.sync_api import expect

    f = open_demo(page, gallery, "canvas-navigation", side)
    page.locator("#exercise").select_option("dependencies")
    f.locator("#item").select_option("D")
    f.get_by_text("Recovery cases").click()
    f.locator("#missingItem").check(timeout=1200)
    expect(f.locator("#item")).to_have_value("C")
    expect(f.locator("#missingItem")).to_be_focused()
    assert f.locator("#dependents [data-item]").all_text_contents() == ["E · Test"]
    assert not f.locator('[data-edge*="D"], [data-pick="D"]').count()
    expect(f.locator("#edgeWarning")).to_contain_text("D")
    f.locator("#invalidEdges").check()
    expect(f.locator("#edgeWarning")).to_contain_text("self-loop")
    assert not f.locator('[data-edge="CC"], [data-item="C"], [data-item="X"]').count()
    page.locator("#plain" if side == "enhanced" else "#enhanced").click()
    expect(f.locator("#missingItem")).to_be_checked()
    f.get_by_text("Recovery cases").click()
    f.locator("#missingItem").uncheck()
    f.locator("#invalidEdges").uncheck()
    assert f.locator("#dependents [data-item]").count() == 2
    expect(f.locator("#edgeWarning")).to_be_hidden()
