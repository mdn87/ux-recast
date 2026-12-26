"""Run the actual self-contained gallery and exported files with no network."""
import json
import os

import pytest

from ux_recast import skills, toolkit
from ux_recast import toolkit_artifacts as art


@pytest.fixture(scope="module")
def browser():
    pw = pytest.importorskip("playwright.sync_api")
    with pw.sync_playwright() as p:
        try:
            b = p.chromium.launch()
        except pw.Error:
            if os.environ.get("UX_RECAST_BROWSER_TESTS") == "1":
                raise
            pytest.skip("Playwright Chromium unavailable")
        yield b
        b.close()


@pytest.fixture
def page(browser):
    page = browser.new_page(viewport={"width": 1240, "height": 950}, has_touch=True)
    errors, network = [], []
    page.set_default_timeout(4000)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("request", lambda r: network.append(r.url) if r.url.startswith(("http:", "https:")) else None)
    page.context.set_offline(True)
    yield page
    page.close()
    assert not errors, errors
    assert not network, network


@pytest.fixture(scope="module")
def library(tmp_path_factory):
    path = tmp_path_factory.mktemp("offline") / "toolkit.html"
    assert toolkit.main(["gallery", "--view", "scenarios", "--out", str(path)]) == 0
    return path.as_uri()


def ready(page):
    from playwright.sync_api import expect
    expect(page.locator("#step")).to_be_enabled()
    assert page.locator("#preview").get_attribute("sandbox") == "allow-scripts"


def press_step(page, n):
    from playwright.sync_api import expect
    page.locator("#step").evaluate("b => b.click()")
    expect(page.locator("#events li")).to_have_count(n)


def test_gallery_search_and_replay(page, library):
    from playwright.sync_api import expect
    page.goto(library)
    ready(page)
    page.locator("#query").fill("filter coffee beans")
    assert page.locator("#empty").is_visible() and not page.locator("#preview").count()
    assert page.locator("#query").input_value() == "filter coffee beans"
    page.locator("#clear").click()
    page.locator("#query").fill("people keep tapping Export twice")
    assert page.locator("#results button").first.get_attribute("data-id") == "button-to-progress"
    ready(page)
    press_step(page, 1)
    snapshot = json.loads(page.locator("#snapshot").text_content())
    page.locator("#enhanced").click()
    ready(page)
    assert page.locator("#events li").count() == 1
    assert json.loads(page.locator("#snapshot").text_content()) == snapshot
    page.evaluate("""() => window.postMessage({type:'state', run:'fake', event:{action:'fake'}},'*')""")
    page.locator("#step").click()
    expect(page.locator("#events li")).to_have_count(2)
    page.locator("#replay").click()
    expect(page.locator("#events li")).to_have_count(1)
    page.locator("#play").click()
    assert page.locator("#play").text_content() == "Play"
    page.locator("#reset").click()
    ready(page)
    assert not page.locator("#events li").count()
    page.locator("#surface").select_option("cli")
    assert not page.locator("#preview").count()
    page.locator("#surface").select_option("web")
    page.locator("#query").fill("cursor-craft")
    assert page.locator("#notice").is_visible() and not page.locator("#preview").count()


def test_no_untrusted_markup_or_forged_parent(tmp_path, page):
    files = skills.load_bundle()["files"]
    catalog = json.loads(files[art.SCENARIOS])
    entry = next(e for e in catalog["entries"] if e["id"] == "return-to-record")
    entry["title"] = "</script><script>window.broken=true</script>"
    path = tmp_path / "safe.html"
    path.write_text(art.gallery(files, catalog), encoding="utf-8")
    page.goto(path.as_uri())
    ready(page)
    assert page.locator("h1").text_content() == entry["title"]
    assert page.evaluate("!window.broken")
    assert page.frames[1].evaluate("""() => {
        try {return !parent.document.body} catch(e) {return e.name === 'SecurityError'}
    }""")


def test_replay_stops_at_recorded_boundary_and_back_survives_remount(page, library):
    from playwright.sync_api import expect
    page.goto(library)
    ready(page)
    press_step(page, 1)
    page.locator("#replay").click()
    expect(page.locator("#events li")).to_have_count(1)
    expect(page.locator("#play")).to_have_text("Play", timeout=2000)
    assert page.locator("#events li").count() == 1
    page.locator("#enhanced").click()
    ready(page)
    page.locator("#family").select_option("Continuity")
    page.locator("#query").fill("return-to-record")
    expect(page.locator("#enhanced")).to_have_attribute("aria-pressed", "true")
    expect(page.locator("#events li")).to_have_count(1)
    page.evaluate("history.back()")
    expect(page.frame_locator("#preview").locator("[data-results]")).to_be_visible()
    expect(page.locator("#events li")).to_have_count(2)
    assert page.locator("#step").is_disabled()  # manual departure from the prescribed sequence
    page.locator("#reset").click()
    ready(page)


def test_stalled_preview_can_be_reset(page, library):
    from playwright.sync_api import expect
    page.add_init_script("""
        if (window === parent) {
            let first = true;
            window.addEventListener("message", event => {
                if (first && event.data.type === "state") {
                    first = false;
                    event.stopImmediatePropagation();
                }
            });
        }""")
    page.goto(library)
    ready(page)
    page.locator("#step").click()
    expect(page.locator("#next")).to_contain_text("Reset", timeout=7500)
    page.locator("#reset").click()
    ready(page)
    press_step(page, 1)


def test_all_comparisons_play_in_gallery_and_from_disk(page, library, tmp_path):
    files = skills.load_bundle()["files"]
    catalog = json.loads(files[art.SCENARIOS])
    seen = set()
    page.goto(library)
    for entry in catalog["entries"]:
        if entry["kind"] != "comparison":
            continue
        key = entry["id"]
        seen.add(key)
        page.locator(f'#results button[data-id="{key}"]').click()
        ready(page)
        assert page.locator("#plain").get_attribute("aria-pressed") == "true"
        press_step(page, 1)
        out = tmp_path / key
        art.write_new(out, art.build(files, catalog, entry, "web"))
        for variant in ("plain", "enhanced"):
            narrow = variant == "enhanced"
            page.set_viewport_size({"width": 390 if narrow else 1240, "height": 840})
            page.emulate_media(reduced_motion="reduce" if narrow else "no-preference")
            page.goto((out / (variant + ".html")).as_uri())
            ready(page)
            assert page.locator("#side").text_content().lower() == variant
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1"), key
            if narrow:
                assert page.locator("#reduce").is_checked() and page.locator("#reduce").is_disabled()
            total = int(page.locator("#stepCount").text_content().split("/")[-1])
            assert 4 <= total < 60, key
            for n in range(total):
                press_step(page, n + 1)
            assert page.locator("#step").is_disabled()
            assert json.loads(page.locator("#snapshot").text_content()) is not None
            page.locator("#reset").click()
            ready(page)
            assert not page.locator("#events li").count()
        page.goto(library)
    assert len(seen) == 26
