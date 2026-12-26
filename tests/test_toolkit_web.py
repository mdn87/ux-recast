"""Optional Chromium tests for the offline gallery and its sandboxed examples."""
import os

import pytest

from ux_recast import toolkit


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
def gallery(browser, tmp_path):
    target = tmp_path / "gallery.html"
    assert toolkit.main(["gallery", "--out", str(target)]) == 0
    page = browser.new_page(viewport={"width": 1240, "height": 910}, has_touch=True)
    errors, network = [], []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("request", lambda request: network.append(request.url) if request.url.startswith("http") else None)
    page.set_default_timeout(3500)
    page.goto(target.as_uri())
    yield page
    page.close()
    assert errors == [] and network == []


def test_gallery_sizes_source_and_reduced_motion(gallery):
    page = gallery
    frame = page.frame_locator("iframe")
    page.locator("#reduce").check()
    for width in (1240, 320):
        page.set_viewport_size({"width": width, "height": 850})
        for key in page.locator("select option").evaluate_all("opts => opts.map(o => o.value)"):
            if width < 800:
                page.locator("select").select_option(key)
            else:
                page.locator(f'a[href="#{key}"]').click()
            frame.locator(f'body[data-pattern="{key}"]').wait_for()
            for scope in (page, frame):
                assert scope.locator("html").evaluate("el => el.scrollWidth <= el.clientWidth"), (width, key)
            assert frame.locator("html").evaluate("el => el.scrollHeight <= el.clientHeight"), (width, key)
    page.locator("#code").click()
    assert page.locator("textarea").input_value() == page.evaluate(
        "key => JSON.parse(document.querySelector('#data').textContent).examples[key]", key
    )
    page.locator("#filter").fill("not-a-pattern")
    assert page.locator("#empty").is_visible()
    page.locator("#filter").fill("people keep tapping Export twice")
    assert page.locator("h1").inner_text() == "Button to progress"


def test_motion_preference_and_preview_use_the_same_fallback(gallery):
    page = gallery
    start = page.frame_locator("iframe").locator(".start")
    reduce = page.locator("#reduce")
    page.emulate_media(reduced_motion="no-preference")
    assert start.evaluate("el => getComputedStyle(el).backgroundImage").startswith("linear-gradient")
    reduce.check()
    assert start.evaluate("el => getComputedStyle(el).backgroundImage") == "none"
    assert "prefers-reduced-motion: reduce" in page.locator("textarea").input_value()
    page.emulate_media(reduced_motion="reduce")
    page.locator("#reduce:disabled:checked").wait_for()
    assert start.evaluate("el => getComputedStyle(el).backgroundImage") == "none"


def test_feedback_and_recovery(gallery):
    page, f = gallery, gallery.frame_locator("iframe")
    start = f.locator(".start")
    start.click()
    assert start.get_attribute("aria-disabled") == "true"
    f.locator(".cancel").click()
    assert f.get_by_role("status").inner_text() == "Export cancelled"
    assert start.evaluate("el => el === el.ownerDocument.activeElement")
    page.get_by_role("link", name="Skeleton handoff").click()
    f.get_by_text("Simulate failure").click()
    f.get_by_text("Retry").click()
    f.get_by_text("Updated").wait_for()
    page.get_by_role("link", name="Toggle squash").click()
    box = f.get_by_role("switch")
    box.press("Space")
    assert box.is_checked()
    page.get_by_role("link", name="Hold to confirm").click()
    hold = f.locator(".hold")
    hold.press("Space")
    assert hold.inner_text() == "Hold to archive"
    f.get_by_text("Confirm without holding").click()
    f.get_by_text("Archive", exact=True).click()
    f.get_by_text("Undo").click()
    hold.press("Space", delay=1100)
    assert f.get_by_text("Example archived").is_visible()


def test_drag_and_touch(gallery):
    page, f = gallery, gallery.frame_locator("iframe")
    page.set_viewport_size({"width": 390, "height": 852})
    choose = page.locator("select")
    choose.select_option("toggle-squash")
    switch = f.get_by_role("switch")
    switch.tap()
    assert switch.is_checked()
    choose.select_option("velocity-tilt")
    card = f.locator("figure")
    box = card.bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x - 60, y, steps=4)
    assert card.get_attribute("data-drag") is not None
    page.mouse.up()
    assert f.locator("figcaption").inner_text() == "Blue hour"
    f.get_by_text("Previous").tap()
    assert f.locator("figcaption").inner_text() == "Sunset"
    choose.select_option("hold-to-confirm")
    f.locator(".hold").tap()
    assert f.locator(".hold").inner_text() == "Hold to archive"


def test_direction_focus_and_expression(gallery):
    page, f = gallery, gallery.frame_locator("iframe")
    page.get_by_role("link", name="Tab pill glide").click()
    f.get_by_label("Day").press("ArrowRight")
    assert f.get_by_label("Week").is_checked()
    page.get_by_role("link", name="Origin-aware menu").click()
    f.get_by_text("Grid").first.click()
    f.get_by_text("List").click()
    assert f.locator("[aria-expanded]").last.inner_text() == "List"
    f.get_by_text("Newest").first.click()
    f.get_by_text("Oldest").press("Escape")
    assert f.locator("[aria-expanded]").first.evaluate("el => el === el.ownerDocument.activeElement")
    page.get_by_role("link", name="Search expand").click()
    f.get_by_text("Search").click()
    search = f.get_by_role("searchbox")
    search.fill("ridge")
    assert f.get_by_role("status").inner_text() == "1 result"
    search.press("Escape")
    assert f.get_by_text("Search").evaluate("el => el === el.ownerDocument.activeElement")
    page.get_by_role("link", name="Magnetic button").click()
    f.get_by_role("button", name="Follow").press("Enter")
    assert f.locator(".ux-follow").get_attribute("aria-pressed") == "true"
    page.get_by_role("link", name="Velocity tilt").click()
    f.get_by_text("Next").click()
    assert f.locator("figcaption").inner_text() == "Blue hour"
    page.get_by_role("link", name="Liquid heart").click()
    like = f.get_by_role("button", name="Favorite")
    like.click()
    like.click()
    assert like.get_attribute("aria-pressed") == "false" and like.inner_text() == "Save"
