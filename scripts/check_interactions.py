"""Optional browser checks for both experiments. Run with the Playwright extra installed."""
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory

from playwright.sync_api import expect, sync_playwright

from ux_recast.records.viewer import render


ROOT = Path(__file__).resolve().parents[1]


def check_size(page, width):
    page.set_viewport_size({"width": width, "height": 812})
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
    for element in page.locator(".grid:visible, table:visible").all():
        assert element.evaluate("e => e.scrollWidth <= e.clientWidth + 1"), width


def check_study(page, url):
    page.goto(url)
    panel = page.locator("section:visible")
    output = panel.locator("output")
    expect(output).to_contain_text("1 short")
    for width in (320, 375, 768, 1024, 1440):
        check_size(page, width)
    for i, expected in enumerate(["1 short", "Covered", "Covered", "1 short", "1 short", "Covered"]):
        panel.get_by_role("radio").nth(i).check()
        expect(output.locator("strong")).to_have_text(expected)
        expect(panel.locator("tbody tr").nth(i).locator("span")).to_have_text(expected)
    page.keyboard.press("ArrowLeft")
    expect(output).to_contain_text("12:00")
    page.get_by_role("button", name="Reset").click()
    expect(output).to_contain_text("11:30")
    page.get_by_role("button", name="Table only").click()
    expect(output).to_be_hidden()
    expect(panel.get_by_role("table")).to_be_visible()
    page.get_by_label("Scenario").select_option(label="Morning prep")
    expect(panel.locator("tbody tr")).to_have_count(3)
    page.get_by_role("button", name="Preview only").click()
    expect(panel.locator("table")).to_be_hidden()
    panel.get_by_role("radio", name="10:30").check()
    expect(output).to_contain_text("Minimum unknown")
    panel.get_by_role("radio", name="9:30").check()
    expect(output).to_contain_text("Covered")
    page.get_by_label("Scenario").select_option(label="Lunch service")
    expect(output).to_contain_text("11:30")
    page.get_by_role("button", name="Both").click()
    check_size(page, 375)
    panel.locator(".times").get_by_text("11:00", exact=True).tap()
    expect(output).to_contain_text("11:00")


def check_viewer(page, url):
    page.goto(url)
    assert page.locator("img").evaluate_all("imgs => imgs.map(i=>i.naturalWidth)") == [1100, 1100, 1100]
    expect(page.get_by_text("Step omitted", exact=False)).to_be_visible()
    for width in (320, 375, 768, 1024, 1440):
        check_size(page, width)
    pair = page.locator("article .pair").first
    original = pair.locator("img").first.bounding_box()["width"]
    page.get_by_role("checkbox").check()
    assert pair.locator("img").first.bounding_box()["width"] > original
    page.get_by_text("Conditions and limitations").click()
    expect(page.get_by_text("The reviewer,", exact=False)).to_be_visible()


def main():
    sketch = runpy.run_path(str(ROOT / "skills/explore-interactions/scripts/coverage_sketch.py"))
    cases = json.loads((ROOT / "fixtures/shift-coverage/cases.json").read_bytes())
    evidence = ROOT / "docs/evidence"
    with TemporaryDirectory() as temp, sync_playwright() as playwright:
        index = Path(temp) / "coverage.html"
        index.write_text(sketch["render"](cases), encoding="utf-8")
        viewer = Path(temp) / "report.html"
        viewer.write_text(render(evidence / "fixture-cycle-002/comparison.json",
                                 evidence / "contact-recovery.moments.json"), encoding="utf-8")
        browser = playwright.chromium.launch()
        issues = []
        for enabled in (True, False):
            page = browser.new_page(java_script_enabled=enabled, has_touch=True)
            page.set_default_timeout(3000)
            page.on("pageerror", lambda error: issues.append(str(error)))
            page.on("request", lambda r: issues.append(r.url) if r.url.startswith(("http:", "https:")) else None)
            if enabled:
                check_study(page, index.as_uri())
                check_viewer(page, viewer.as_uri())
            else:
                page.goto(index.as_uri())
                expect(page.get_by_role("table")).to_have_count(2)
                expect(page.get_by_role("navigation")).to_have_count(0)
                check_size(page, 320)
            page.close()
        browser.close()
        assert not issues, issues
        print("Coverage study and comparison passed in Chromium, including the static fallback.")


if __name__ == "__main__":
    main()
