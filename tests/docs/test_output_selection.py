"""Exercise selection through the real prepare and record boundaries."""
from itertools import product
import json

import pytest

from tests.docs import helpers
from tests.docs.test_documentation_contract import request
from ux_recast.contracts import ContractError
from ux_recast.docs import guide, packet, sheet


def prepare(root, flags, existing=()):
    selection = request(outputs=flags, components=["card"] if flags.get("sheets") else [],
                        existing_sheets=list(existing))
    (root / "DESIGN.md").write_text(helpers.DESIGN, encoding="utf-8")
    path = root / "request.json"
    path.write_text(json.dumps(selection), encoding="utf-8")
    return packet.prepare(root, path)


@pytest.mark.parametrize("want_guide,want_sheet,want_motion,available", product([False, True], repeat=4))
def test_independent_outputs(tmp_path, want_guide, want_sheet, want_motion, available):
    flags = {"guide": want_guide, "sheets": want_sheet, "motion": want_motion}
    spec = helpers.spec("0123456789abcdef", variant="compact")
    if available:
        (tmp_path / "existing.html").write_text(sheet.render(spec), encoding="utf-8")
    prepared = prepare(tmp_path, flags, ["existing.html"] if available else [])
    assert prepared["outputs"] == flags
    expected = set()
    returns = {}
    if want_guide:
        meta = dict(subject="Card", basis="accepted", basis_reference="D-1", sources="DESIGN.md", sheets="none")
        returns["guide_path"] = tmp_path / "returned.md"
        returns["guide_path"].write_text(guide.render(meta, {"content-behavior": "Wraps."}), encoding="utf-8")
        expected.add("docs/design/guide.md")
    if want_sheet:
        returned = tmp_path / "card.json"
        returned.write_text(json.dumps(spec), encoding="utf-8")
        returns["sheet_paths"] = [returned]
        expected.update(["docs/design/sheets/card.json", "docs/design/sheets/card.html"])
    result = packet.record(tmp_path, prepared["id"], **returns)
    if want_motion and available:
        expected.add("docs/design/motion/card.html")
        motion = (tmp_path / "docs/design/motion/card.html").read_text(encoding="utf-8")
        for fragment in ("Start", "End", "Play", "Pause", "prefers-reduced-motion", "card-pad-y", "unresolved"):
            assert fragment in motion
    elif want_motion:
        assert "existing_sheets" in result["motion"]
    else:
        assert not result.get("motion")
    if want_sheet:
        html = (tmp_path / "docs/design/sheets/card.html").read_text(encoding="utf-8")
        visible = html.split('<script type="application/json"')[0]
        for fragment in ("Schematic", "compact", "unresolved", "[TBD]", "390x844", "css-literal", "rendered"):
            assert fragment in visible
        assert sheet.validate(html)["component"] == "card"
    assert set(result["written"]) == expected
    assert {p.relative_to(tmp_path).as_posix() for p in (tmp_path / "docs").rglob("*") if p.is_file()} == expected


@pytest.mark.parametrize("fault", ["missing", "tampered", "changed", "wrong-basis", "malformed"])
def test_unverified_motion_source_preserves_requested_sheet(tmp_path, fault):
    spec = helpers.spec("0123456789abcdef")
    returned = tmp_path / "card.json"
    returned.write_text(json.dumps(spec), encoding="utf-8")
    source = tmp_path / "existing.html"
    html = sheet.render(dict(spec, basis="proposed") if fault == "wrong-basis" else spec)
    if fault != "missing":
        source.write_text({"tampered": html + "edited", "malformed": "invalid"}.get(fault, html), encoding="utf-8")
    prepared = prepare(tmp_path, {"sheets": True, "motion": True}, [source.name])
    if fault == "changed":
        source.write_text(sheet.render(dict(spec, rev="B")), encoding="utf-8")
    result = packet.record(tmp_path, prepared["id"], sheet_paths=[returned])
    assert result["written"] == ["docs/design/sheets/card.html", "docs/design/sheets/card.json"]
    assert "existing.html" in result["motion"] and "unavailable" in result["motion"]
    assert not (tmp_path / "docs/design/motion").exists()


def test_motion_only_accepts_supplied_spec_and_reports_missing_peer(tmp_path):
    spec = helpers.spec("0123456789abcdef")
    (tmp_path / "card.json").write_text(json.dumps(spec), encoding="utf-8")
    prepared = prepare(tmp_path, {"motion": True}, ["card.json", "other.html"])
    result = packet.record(tmp_path, prepared["id"])
    assert result["written"] == ["docs/design/motion/card.html"]
    assert "other.html" in result["motion"]
    assert "card" in result["motion"]


def test_local_selection_still_requires_boolean_flags(tmp_path):
    with pytest.raises(ContractError, match="outputs.motion"):
        prepare(tmp_path, {"motion": "yes"})


def test_verified_sheet_from_before_schematic_caption_still_works(tmp_path):
    spec = helpers.spec("0123456789abcdef")
    previous = sheet.render(spec, _legacy=True)
    (tmp_path / "previous.html").write_text(previous, encoding="utf-8")
    prepared = prepare(tmp_path, {"motion": True}, ["previous.html"])
    result = packet.record(tmp_path, prepared["id"])
    assert result["written"] == ["docs/design/motion/card.html"]
    assert "Schematic" in (tmp_path / result["written"][0]).read_text(encoding="utf-8")


def test_motion_controls_in_browser(tmp_path):
    playwright = pytest.importorskip("playwright.sync_api")
    (tmp_path / "existing.html").write_text(sheet.render(helpers.spec("0123456789abcdef")), encoding="utf-8")
    prepared = prepare(tmp_path, {"motion": True}, ["existing.html"])
    result = packet.record(tmp_path, prepared["id"])
    with playwright.sync_playwright() as pw:
        try:
            browser = pw.chromium.launch()
        except playwright.Error as error:
            pytest.skip(str(error))
        page = browser.new_page(offline=True, reduced_motion="no-preference")
        page.goto((tmp_path / result["written"][0]).as_uri())
        dimension = page.locator("text[data-code]").first
        page.check("#start")
        assert dimension.evaluate("el => getComputedStyle(el).opacity") == "0"
        page.check("#play")
        page.check("#pause")
        assert dimension.evaluate("el => getComputedStyle(el).animationPlayState") == "paused"
        page.emulate_media(reduced_motion="reduce")
        assert dimension.evaluate("el => getComputedStyle(el).animationName") == "none"
        assert dimension.evaluate("el => getComputedStyle(el).opacity") == "1"
        page.check("#end")
        assert dimension.evaluate("el => getComputedStyle(el).opacity") == "1"
        browser.close()
