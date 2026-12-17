"""The comparison viewer is read-only. A missing capture says nothing about the UI."""
import json
from pathlib import Path
import shutil

import pytest

from ux_recast.cli import main

ROOT = Path(__file__).resolve().parents[2]
ARCHIVE = ROOT / "docs/evidence/fixture-cycle-002"
TEMPLATE = ROOT / "templates/comparison.example.json"


def render(source, output, *options):
    return main(["compare", str(source), "--out", str(output), *map(str, options)])


@pytest.mark.parametrize("source", [TEMPLATE, ARCHIVE / "comparison.json"])
def test_compare_without_a_browser_or_captures(tmp_path, source):
    out = tmp_path / "result.html"
    data = json.loads(source.read_bytes())
    assert render(source, out) == 0
    page = out.read_text(encoding="utf-8")
    assert data["task"] in page and "Not measured" in page
    assert "Observed" in page and "Judgement" in page
    assert data["verification"]["checks"][0]["name"] in page
    assert "src=\"http" not in page and "data:image" not in page
    assert render(source, out) != 0  # don't silently replace a report
    assert out.read_text(encoding="utf-8") == page


def test_named_moments_pair_images_and_explain_a_gap(tmp_path):
    source = tmp_path / "comparison.json"
    data = json.loads(TEMPLATE.read_bytes())
    data["task"] = "<script>alert(1)</script>"
    source.write_text(json.dumps(data), encoding="utf-8")
    shots = tmp_path / "moments.json"
    shutil.copy(next((ARCHIVE / "screenshots").glob("*-rejected.png")), tmp_path / "shot.png")
    shots.write_text(json.dumps([
        {"label": "Open request", "before": {"image": "shot.png", "note": "Name <lost>"},
         "after": {"absent": "Form already open"}},
        {"label": "Focus", "after": {"note": "Email field", "focus": "Email", "scroll": 0}},
    ]), encoding="utf-8")
    out = tmp_path / "out.html"
    assert render(source, out, "--moments", shots) == 0
    page = out.read_text(encoding="utf-8")
    assert page.count("data:image/png;base64,") == 1
    assert "Form already open" in page and "Not measured" in page and "0 px" in page
    assert "<script>alert" not in page and "Name &lt;lost&gt;" in page


@pytest.mark.parametrize("side", [
    {"image": "../outside.png"}, {"image": "fake.png"}, {"image": "https://example.org/x"},
    {"image": "missing.png"}, {"absent": "gone", "note": "also here"},
])
def test_bad_capture_cannot_produce_a_partial_report(tmp_path, side):
    folder = tmp_path / "input"
    folder.mkdir()
    (tmp_path / "outside.png").write_bytes(next((ARCHIVE / "screenshots").glob("*.png")).read_bytes())
    (folder / "fake.png").write_text("private", encoding="utf-8")
    shots = folder / "moments.json"
    shots.write_text(json.dumps([{"label": "Open", "after": side}]), encoding="utf-8")
    out = tmp_path / "out.html"
    assert render(TEMPLATE, out, "--moments", shots) != 0
    assert not out.exists()


def test_capture_paths_are_portable_and_relative(tmp_path):
    photo = tmp_path / "screenshot.png"
    shutil.copy(next((ARCHIVE / "screenshots").glob("*.png")), photo)
    moments = tmp_path / "moments.json"
    moments.write_text(json.dumps([{"label": "Form", "after": {"image": str(photo)}}]), encoding="utf-8")
    assert render(TEMPLATE, tmp_path / "out.html", "--moments", moments) != 0
