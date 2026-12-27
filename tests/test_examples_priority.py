"""Exercise both comparisons through the packaged, offline gallery."""
import json

import pytest

from ux_recast import toolkit


@pytest.fixture(scope="module")
def gallery(tmp_path_factory):
    path = tmp_path_factory.mktemp("priority") / "gallery.html"
    assert toolkit.main(["gallery", "--view", "scenarios", "--out", str(path)]) == 0
    return path.as_uri()


@pytest.fixture
def page(browser):
    tab = browser.new_page(has_touch=True, viewport={"width": 1260, "height": 940})
    tab.context.set_offline(True)
    tab.set_default_timeout(4500)
    errors, requests = [], []
    tab.on("pageerror", lambda e: errors.append(str(e)))
    tab.on("request", lambda r: requests.append(r.url) if r.url.startswith(("http:", "https:")) else None)
    yield tab
    tab.close()
    assert not errors
    assert not requests


def open_pair(page, gallery, key, variant):
    page.goto(f"{gallery}#{key}/{variant}")
    page.locator(f'#results [data-id="{key}"][aria-current]').wait_for()
    page.locator("#step:enabled").wait_for()
    return page.frame_locator("#preview")


def jobs(frame):
    return frame.locator("tbody tr[data-job]").evaluate_all("rows => rows.map(row => row.dataset.job)")


def apply(frame, lo, hi):
    frame.get_by_label("From, inclusive", exact=True).fill(str(lo))
    frame.get_by_label("Until, exclusive", exact=True).fill(str(hi))
    frame.get_by_role("button", name="Apply", exact=True).click()


@pytest.mark.parametrize("side", ["plain", "enhanced"])
def test_queue_exact_range_and_recovery(page, gallery, side):
    f = open_pair(page, gallery, "linked-queue-range", side)
    assert jobs(f) == list("ABCDEF")
    apply(f, 5, 15)
    assert jobs(f) == list("BCD")
    assert f.locator("[data-bin]").evaluate_all("bars => bars.map(b=>b.dataset.bin)") == ["0/1","1/1","2/2","0/1","0/1"]
    sort = f.get_by_role("button", name="Sort by wait")
    sort.press("Enter")
    assert jobs(f) == list("CDB") and sort.evaluate("s=>document.activeElement===s")
    for lo, hi in [(15, 5), ("", 10), (1.5, 15), (5, 5), (-1, 21), (5, 22)]:
        apply(f, lo, hi)
        assert jobs(f) == list("CDB") and f.locator("[role=alert]").is_visible()
    for lo, hi, answer in [(10, 15, "CD"), (15, 20, "E"), (20, 21, "F"), (6, 10, "")]:
        apply(f, lo, hi)
        assert jobs(f) == list(answer)
    f.get_by_role("button", name="Clear", exact=True).tap()
    assert jobs(f) == list("FECDBA")


def test_queue_brush_draft_cancel_sort_switch(page, gallery):
    f = open_pair(page, gallery, "linked-queue-range", "enhanced")
    track = f.locator("#distribution").bounding_box()
    x = lambda m: track["x"] + track["width"] * m / 21
    y = track["y"] + 32
    page.mouse.move(x(15), y)
    page.mouse.down()
    page.mouse.move(x(5), y, steps=6)
    assert jobs(f) == list("ABCDEF")
    page.mouse.up()
    assert jobs(f) == list("BCD")
    assert f.locator("#lo").input_value() == "5" and f.locator("#hi").input_value() == "15"
    low = f.get_by_role("slider", name="Lower bound")
    low.press("ArrowRight")
    assert jobs(f) == list("BCD")
    low.press("Escape")
    assert low.get_attribute("aria-valuenow") == "5"
    low.press("ArrowRight")
    low.press("Enter")
    assert jobs(f) == list("CD")
    page.locator("#plain").click()
    f.locator("#lo").wait_for()
    assert jobs(f) == list("CD")
    page.locator("#reset").click()
    f.locator("#lo").wait_for()
    assert jobs(f) == list("ABCDEF")


@pytest.mark.parametrize("side", ["plain", "enhanced"])
def test_specimens_keep_shared_frame_and_distinguish_hidden_from_removed(page, gallery, side):
    f = open_pair(page, gallery, "specimen-inspection", side)
    assert f.locator('[data-stage="rough"] [data-marker="L1"]').count() == 1
    assert not f.locator('[data-stage="cut"] [data-marker="L1"]').count()
    f.locator('[data-landmark="L1"]').tap()
    assert "removed" in f.locator("#finding").inner_text().lower()
    assert f.locator('[data-marker="L3"]').count() == 0
    f.locator('[data-landmark="L3"]').tap()
    assert "hidden" in f.locator("#finding").inner_text().lower()
    f.get_by_role("button", name="Side", exact=True).press("Enter")
    assert f.locator('[data-marker="L3"]').count() == 2
    f.get_by_role("button", name="Jasper", exact=True).tap()
    assert f.locator('[data-stage="cut"] [data-marker="L1"]').count() == 1
    assert f.locator('[data-stage="cut"] [data-marker="L4"]').count() == 0
    assert "illustrative" in f.locator("#example").inner_text().lower()


@pytest.mark.parametrize("side", ["plain", "enhanced"])
def test_specimens_project_known_landmarks_to_registered_screen_positions(page, gallery, side):
    """Independent Front and Side coordinates of the two original solids."""
    f = open_pair(page, gallery, "specimen-inspection", side)
    for name, removed, apex, seam in [
        ("Flint", "L1", (-9, -9), (10, -9.5)),
        ("Jasper", "L4", (14, -14), (10, -16.5)),
    ]:
        f.locator(f'[data-specimen="{name}"]').click()
        for view, landmark, point in (("Front", "L2", apex), ("Side", "L3", seam)):
            f.locator(f'[data-view="{view}"]').click()
            for stage in ("rough", "cut"):
                svg = f.locator(f"#{stage}")
                if view == "Front":
                    assert svg.locator(f'[data-marker="{removed}"]').count() == int(stage == "rough")
                x, y = svg.locator(f'[data-marker="{landmark}"] circle').evaluate("""e=>{
                    const box=e.ownerSVGElement.getBoundingClientRect(), marker=e.getBoundingClientRect();
                    const scale=Math.min(box.width/236,box.height/202);
                    return [(marker.x+marker.width/2-box.x-box.width/2)/scale,
                            (marker.y+marker.height/2-box.y-box.height/2)/scale];
                }""")
                assert (x, y) == pytest.approx(point, abs=.1)


def test_free_orbit_and_exact_return(page, gallery):
    f = open_pair(page, gallery, "specimen-inspection", "enhanced")
    f.locator('[data-landmark="L2"]').click()
    f.get_by_role("button", name="Crown", exact=True).click()
    before = f.locator('[data-stage="cut"] svg').inner_html()
    right = f.get_by_role("button", name="Rotate right")
    right.press("ArrowRight")
    assert "Free" in f.locator("#pose").inner_text()
    assert f.locator('[data-stage="cut"] svg').inner_html() != before
    f.get_by_role("button", name="Return to view").click()
    assert f.locator('[data-stage="cut"] svg').inner_html() == before
    assert f.locator('[data-landmark="L2"]').get_attribute("aria-pressed") == "true"
    page.locator("#plain").click()
    f.locator("#pose").wait_for()
    assert "Crown" in f.locator("#pose").inner_text()
    page.locator("#snapshot:not(:empty)").wait_for(state="attached")
    assert json.loads(page.locator("#snapshot").text_content())["landmark"] == "L2"


def test_queue_tap_endpoints_then_cancel_and_resize(page, gallery):
    f = open_pair(page, gallery, "linked-queue-range", "enhanced")
    chart = f.locator("#distribution")
    for label, minute in [("Set start", 5), ("Set end", 15)]:
        f.get_by_role("button", name=label).tap()
        chart.tap(position={"x": chart.bounding_box()["width"] * minute / 21, "y": 25})
    assert jobs(f) == list("BCD")
    for cancel in ("collapsed", "cancel", "resize"):
        box = chart.bounding_box()
        x, y = box["x"] + box["width"] / 2, box["y"] + 25
        page.mouse.move(x, y)
        page.mouse.down()
        if cancel != "collapsed":
            page.mouse.move(x + 87, y)
            assert f.locator("#draft").is_visible()
        if cancel == "cancel":
            chart.dispatch_event("pointercancel", {"pointerId": 1})
        elif cancel == "resize":
            page.set_viewport_size({"width": 1120, "height": 940})
            f.locator("#draft").wait_for(state="hidden")
        page.mouse.up()
        assert jobs(f) == list("BCD")
        assert [f.locator(s).input_value() for s in ["#lo","#hi"]] == ["5","15"]


def test_matched_landmarks_and_drag_escape(page, gallery):
    f = open_pair(page, gallery, "specimen-inspection", "enhanced")
    rough, cut = f.locator("#rough"), f.locator("#cut")
    for name, location in [("Flint","-9.00 -9.00"), ("Jasper","14.00 -14.00")]:
        f.get_by_role("button", name=name).click()
        for stage in [rough, cut]:
            marker = stage.locator('[data-marker="L2"]')
            assert marker.get_attribute("transform") == f"translate({location})"
    before = [s.inner_html() for s in (rough,cut)]
    box = rough.bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    page.mouse.move(x,y)
    page.mouse.down()
    page.mouse.move(x+70,y-24,steps=4)
    page.mouse.up()
    assert "Free" in f.locator("#pose").inner_text()
    assert all(s.inner_html() != previous for s,previous in zip((rough,cut),before))
    f.get_by_role("button", name="Rotate right").press("Escape")
    assert [s.inner_html() for s in (rough,cut)] == before
