"""Exercise the comparison factories without the gallery, clock or network."""
from pathlib import Path

import pytest


SCRIPT = Path(__file__).resolve().parents[1] / "skills/explore-interactions/assets/comparisons/data.js"
IDS = ("data-table", "date-range", "series-change", "show-consequence", "live-reading", "media-seek")
HARNESS = """
const factories = new Map();
function register(id, factory) {
  if (factories.has(id)) throw Error(id);
  factories.set(id, factory);
}
let demo, controller, events, reports, animationCount;
function mount([id, enhanced, history = []]) {
  controller?.abort();
  controller = new AbortController();
  const root = document.createElement("main");
  document.body.replaceChildren(root);
  events = [];
  reports = [];
  animationCount = 0;
  let replay = history.length > 0;
  demo = factories.get(id)({
    root, enhanced, signal: controller.signal, replaying: () => replay,
    reduced: () => matchMedia("(prefers-reduced-motion: reduce)").matches ||
                   document.documentElement.dataset.reduced === "true",
    escape(text) {
      const el = document.createElement("span");
      el.textContent = text;
      return el.innerHTML;
    },
    report(text) { reports.push(text); },
    emit(action, value = null) {
      events.push({action, value});
      demo.act(action, value);
      animationCount = document.getAnimations().length;
    }
  });
  for (const {action, value} of history) demo.act(action, value);
  replay = false;
  return demo.snapshot();
}
"""


@pytest.fixture(scope="module")
def browser():
    source = SCRIPT.read_text(encoding="utf-8")
    pw = pytest.importorskip("playwright.sync_api")
    with pw.sync_playwright() as driver:
        instance = driver.chromium.launch()
        yield instance, source
        instance.close()


@pytest.fixture
def page(browser):
    instance, source = browser
    tab = instance.new_page(viewport={"width": 870, "height": 740}, has_touch=True)
    errors, requests = [], []
    tab.on("pageerror", lambda error: errors.append(str(error)))
    tab.on("request", lambda request: requests.append(request.url))
    tab.route("**/*", lambda route: route.abort())
    tab.set_default_timeout(2500)
    tab.set_content('<!doctype html><html lang="en"><body></body></html>')
    tab.add_script_tag(content=HARNESS)
    tab.add_script_tag(content=source)
    yield tab
    tab.close()
    assert not errors and not requests


@pytest.fixture(params=[False, True], ids=["plain", "enhanced"])
def enhanced(request):
    return request.param


def button(page, name):
    return page.get_by_role("button", name=name, exact=True)


@pytest.mark.parametrize("scenario", IDS)
def test_step_parity_replay_and_narrow_reduced_motion(page, scenario):
    page.set_viewport_size({"width": 300, "height": 500})
    page.emulate_media(reduced_motion="reduce", forced_colors="active")
    page.add_style_tag(content="html {font-size: 200%}")
    page.evaluate("mount", [scenario, False])
    steps = page.evaluate("demo.steps")
    assert len(steps) >= 4
    for index in range(len(steps) + 1):
        history = steps[:index]
        plain = page.evaluate("mount", [scenario, False, history])
        assert page.evaluate("events") == []
        assert page.evaluate("reports") == []
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert page.evaluate("mount", [scenario, True, history]) == plain
        assert page.evaluate("demo.steps") == steps
        assert page.evaluate("events") == []
        assert page.evaluate("reports") == []
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert page.evaluate("document.getAnimations().length") == 0
    page.keyboard.press("Tab")
    assert page.evaluate("document.activeElement.matches('main :focus-visible')")


def test_table_stable_keys_precision_and_filter(page, enhanced):
    page.evaluate("mount", ["data-table", enhanced])
    button(page, "Inspect Birch").press("Enter")
    button(page, "Compact numbers").click()
    button(page, "Price").press("Enter")
    rows = page.locator("tbody tr:visible")
    assert rows.locator("th").all_inner_texts() == ["Dune", "Cedar", "Alder", "Birch", "Elm"]
    assert rows.nth(1).locator("td").first.inner_text() == rows.nth(2).locator("td").first.inner_text()
    button(page, "Price").press("Space")
    assert rows.locator("th").all_inner_texts() == ["Alder", "Birch", "Cedar", "Dune", "Elm"]
    assert page.locator('th[aria-sort="descending"]').count() == 1
    assert "Unknown" in rows.last.inner_text()
    page.get_by_label("Filter records").fill("none")
    assert rows.count() == 0
    button(page, "Clear filter").click()
    assert button(page, "Inspect Birch").get_attribute("aria-pressed") == "true"
    page.get_by_label("Number format").select_option("de-DE")
    detail = page.locator("[data-detail]")
    assert "1.250,02" in detail.inner_text() and "-2,50" in detail.inner_text()
    button(page, "Secondary columns").press("Space")
    assert button(page, "Secondary columns").evaluate("el => el === document.activeElement")
    button(page, "Update Birch").click()
    assert rows.first.locator("th").inner_text() == "Birch"
    assert "1.251,02" in detail.inner_text()
    button(page, "Compact numbers").click()
    assert "12.341" in rows.first.inner_text()
    assert "0,00" in rows.nth(3).inner_text()
    assert "Unknown" in rows.nth(3).inner_text()
    button(page, "Preisänderung").press("Enter")
    assert rows.locator("th").all_inner_texts() == ["Birch", "Elm", "Cedar", "Alder", "Dune"]
    assert "+3,75" in rows.nth(3).inner_text()
    page.set_viewport_size({"width": 300, "height": 500})
    page.add_style_tag(content="html {font-size:200%} .ux-data {font-family:serif}")
    button(page, "Secondary columns").press("Space")
    assert button(page, "Preisänderung").is_hidden()
    assert "Preisänderung ascending" in page.locator("caption").inner_text()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    button(page, "Inspect Alder").press("Enter")
    assert "+3,75" in detail.inner_text()
    history = page.evaluate("events")
    state = page.evaluate("demo.snapshot()")
    assert page.evaluate("mount", ["data-table", not enhanced, history]) == state
    assert page.evaluate("events") == []


def test_dates_validate_before_commit_and_convert_day_boundaries(page, enhanced):
    page.evaluate("mount", ["date-range", enhanced])
    start = page.get_by_label("Start date")
    end = page.get_by_label("End date")
    for invalid in ("03/04/24", "2023-02-29", "2024-04-31", "2025-01-01"):
        start.fill(invalid)
        button(page, "Apply range").press("Enter")
        assert start.input_value() == invalid
        assert start.get_attribute("aria-invalid") == "true"
        assert page.evaluate("demo.snapshot().applied") is None
    start.fill("2024-02-29")
    end.fill("2024-03-01")
    button(page, "Apply range").click()
    assert "2024-02-29" in page.locator("[data-applied]").inner_text()
    page.get_by_label("Time zone").select_option("America/New_York")
    assert "America/New_York" in page.evaluate("reports.at(-1)")
    for day, hours in [("2024-03-10", 23), ("2024-11-03", 25)]:
        start.fill(day)
        end.fill(day)
        button(page, "Apply range").click()
        assert f"{hours} hours" in page.locator("[data-applied]").inner_text()
    page.get_by_label("Time zone").select_option("UTC")
    button(page, "Apply range").click()
    assert "24 hours" in page.locator("[data-applied]").inner_text()
    page.get_by_label("Time zone").select_option("Asia/Tokyo")
    button(page, "Apply range").click()
    assert "2024-11-02 15:00 to 2024-11-03 15:00 UTC" in page.locator("[data-applied]").inner_text()
    start.fill("<b>2024-12-31</b>")
    button(page, "Apply range").click()
    assert page.locator("main b").count() == 0
    button(page, "Discard edits").click()
    assert start.input_value() == "2024-11-03"


def test_series_endpoints_and_interruption(page, enhanced):
    page.emulate_media(reduced_motion="no-preference")
    page.evaluate("mount", ["series-change", enhanced])
    button(page, "Full year").press("Enter")
    assert (page.evaluate("animationCount") > 0) == enhanced
    button(page, "First half").press("Enter")
    page.emulate_media(reduced_motion="reduce")
    page.wait_for_function("document.getAnimations().length === 0")
    assert page.locator("tbody td").all_inner_texts() == ["8", "0", "Missing", "12", "14", "9"]
    points = page.locator("svg circle").evaluate_all(
        "els => els.map(el => [el.dataset.month, Number(el.getAttribute('cy'))])"
    )
    assert points == [["Jan", 76], ["Feb", 116], ["Apr", 56], ["May", 46], ["Jun", 71]]
    assert page.locator("svg polyline").count() == 2
    assert "kWh" in page.locator("caption").inner_text()
    page.emulate_media(reduced_motion="no-preference")
    page.evaluate("document.documentElement.dataset.reduced = 'true'")
    button(page, "Full year").tap()
    assert page.evaluate("document.getAnimations().length") == 0
    expected = [8, 0, None, 12, 14, 9, 25, 32, 26, 18, 14, 7]
    assert page.locator("tbody td").all_inner_texts() == [
        "Missing" if value is None else str(value) for value in expected
    ]
    assert page.locator("svg circle").evaluate_all(
        "points => points.map(point => (116 - Number(point.getAttribute('cy'))) / 2.5)"
    ) == [value for value in expected if value is not None]
    assert "0–40 kWh" in page.locator("figcaption").inner_text()


def test_import_reversal_and_text_alternatives(page, enhanced):
    page.evaluate("mount", ["show-consequence", enhanced])
    if enhanced:
        assert page.locator("svg[role=img]:visible").count() == 3
        assert all(page.locator("svg").evaluate_all("els => els.map(el => el.getAttribute('aria-label'))"))
        diagrams = page.locator("svg")
        assert diagrams.nth(0).locator("text").all_text_contents() == [
            "North", "South", "South", "Add", "Replace"
        ]
        assert diagrams.nth(1).locator("text").all_text_contents() == ["0 of 2 visible", "0 sheets"]
        assert diagrams.nth(2).locator("text").all_text_contents()[:7] == [
            "Alder", "✓ Birch", "Cedar", "Dune", "Alder", "✓ Birch", "Cedar"
        ]
        anchored = diagrams.nth(2).locator("text").filter(has_text="Birch")
        assert anchored.count() == 2
        assert anchored.nth(0).bounding_box()["y"] == anchored.nth(1).bounding_box()["y"]
    button(page, "Text only").click()
    button(page, "Enlarge text").click()
    assert not page.locator("svg:visible").count()
    button(page, "Add sheet").tap()
    assert page.evaluate("demo.snapshot().sheets") == ["North", "South"]
    assert "North + South" in page.locator("[data-sheets]").inner_text()
    button(page, "Add sheet").tap()
    assert page.evaluate("demo.snapshot().imports") == 1
    button(page, "Undo import").click()
    button(page, "Replace sheet").press("Enter")
    assert page.evaluate("demo.snapshot().sheets") == ["South"]
    button(page, "Undo import").click()
    assert page.evaluate("demo.snapshot().sheets") == ["North"]
    text = page.locator("main").inner_text()
    for answer in ("Clear the filter", "Import a sheet", "Birch stays selected"):
        assert answer in text


def test_live_preserves_selection_and_scroll(page, enhanced):
    page.evaluate("mount", ["live-reading", enhanced])
    button(page, "Pause following").press("Enter")
    transcript = page.get_by_role("region", name="Transcript")
    original = transcript.evaluate("""el => {
      el.scrollTop = 20;
      window.getSelection().selectAllChildren(el.querySelector('p'));
      return window.getSelection().toString();
    }""")
    assert original and transcript.evaluate("el => el.scrollTop") == 20
    button(page, "Append update").click()
    button(page, "Complete update").click()
    assert page.evaluate("getSelection().toString()") == original
    assert transcript.evaluate("el => el.scrollTop") == 20
    assert page.evaluate("reports.length") == 3
    assert "18 crates" not in transcript.inner_text()
    button(page, "Resume following").press("Enter")
    assert "18 crates" in transcript.inner_text()
    assert transcript.evaluate("el => el.scrollHeight - el.clientHeight - el.scrollTop") <= 1
    page.evaluate("getSelection().removeAllRanges()")
    button(page, "Append update").press("Enter")
    assert ("1… counting" in transcript.inner_text()) == enhanced
    button(page, "Refresh").click()
    assert "1… counting" in transcript.inner_text()
    button(page, "Complete update").click()
    assert ("19 crates" in transcript.inner_text()) == enhanced
    button(page, "Refresh").click()
    assert "19 crates" in transcript.inner_text() and "counting" not in transcript.locator("p").last.inner_text()


def test_silent_seek_cancel_unknown_length_and_captions(page, enhanced):
    page.evaluate("mount", ["media-seek", enhanced])
    button(page, "Unknown duration").click()
    button(page, "Bridge").press("Enter")
    assert "00:30" in page.locator("[data-position]").inner_text()
    seek = page.get_by_role("slider")
    seek.press("ArrowRight")
    assert "00:35" in page.locator("[data-preview]").inner_text()
    assert "00:30" in page.locator("[data-position]").inner_text()
    seek.press("Escape")
    assert seek.input_value() == "30"
    button(page, "Captions").click()
    assert "river" in page.locator("[data-caption]").inner_text()
    seek.press("End")
    button(page, "Confirm seek").click()
    assert "01:00" in page.locator("[data-position]").inner_text()
    assert "summit" in page.locator("[data-caption]").inner_text()
    button(page, "Unknown duration").click()
    seek.press("Home")
    assert "summit" in page.locator("[data-caption]").inner_text()
    assert ("trees" in page.locator("[data-preview]").inner_text()) == enhanced
    seek.press("Enter")
    assert "00:00" in page.locator("[data-position]").inner_text()
    assert "trees" in page.locator("[data-caption]").inner_text()
    assert page.locator("audio,video").count() == 0
