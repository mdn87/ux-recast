"""Try a decision with or without manipulation, keeping the arithmetic constant."""

import json
from pathlib import Path
import runpy

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills/explore-interactions/scripts/coverage_sketch.py"
FIXTURE = ROOT / "fixtures/shift-coverage/cases.json"


def test_original_and_transfer_case_have_known_different_answers():
    compute = runpy.run_path(str(SCRIPT))["options"]
    first, second = json.loads(FIXTURE.read_bytes())
    records = compute(first)
    slot = next(row for row in records if row["label"] == "11:30")
    assert slot["remaining"] == ["Alex", "Cleo"] and slot["margin"] == -1
    assert not any(r["label"] == "11:30" for r in compute(second))
    assert [r["label"] for r in compute(second) if r["margin"] is not None and r["margin"] >= 0] == ["9:30"]


def test_does_not_invent_requirements_or_count_someone_twice():
    compute = runpy.run_path(str(SCRIPT))["options"]
    trial = {"remove": "A", "slots": [{"label": "10:00", "available": ["A", "B"], "need": None}]}
    assert compute(trial)[0]["margin"] is None
    trial["slots"][0]["available"].append("B")
    with pytest.raises(ValueError):
        compute(trial)
    trial["slots"][0]["available"] = ["B"]
    with pytest.raises(ValueError):
        compute(trial)


def test_standalone_sketch_includes_both_paths_and_escapes_input():
    render = runpy.run_path(str(SCRIPT))["render"]
    cases = json.loads(FIXTURE.read_bytes())
    cases[1]["question"] = "</script><script>alert('test')</script>"
    page = render(cases)
    assert "</script><script>alert" not in page
    assert "<table" in page and "11:30" in page and "9:30" in page
    assert "script src=" not in page and "stylesheet" not in page
