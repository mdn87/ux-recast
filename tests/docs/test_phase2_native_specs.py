"""Phase 2 acceptance tests (B1-B5): source-literal, native units, command measurer, hardened sensitivity."""
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

from ux_recast import cli
from ux_recast.contracts import ContractError
from ux_recast.docs import packet as doc_packet
from ux_recast.docs import sheet, trace, variables
from ux_recast.evidence import command_measure

ROOT = Path(__file__).resolve().parents[2]
NATIVE_FIXTURE = ROOT / "fixtures" / "native-literals"


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True, text=True, check=True,
    ).stdout.strip()


def _make_native_repo(tmp_path: Path) -> tuple[Path, str]:
    repo = tmp_path / "native_repo"
    repo.mkdir()
    for name in ("CardView.swift", "CardRow.kt", "CardControl.xaml", "card_widget.py"):
        shutil.copy(NATIVE_FIXTURE / name, repo / name)
    _git(repo, "init", "-q")
    _git(repo, "-c", "user.name=t", "-c", "user.email=t@example.test", "add", ".")
    _git(repo, "-c", "user.name=t", "-c", "user.email=t@example.test", "commit", "-q", "-m", "native literals")
    return repo, _git(repo, "rev-parse", "HEAD")


def _native_entries(rev: str) -> list[dict]:
    return [
        # SwiftUI (pt with unit_basis; negative & fractional values; adversarial 16 vs 160 neighbor)
        {
            "code": "S1", "name": "swift-pad", "value": 16, "unit": "pt",
            "source": "source-literal", "state": "default", "viewport": "any",
            "file": "CardView.swift", "line": 5, "revision": rev,
            "template": ".padding({}) // adversarial neighbor below",
            "unit_basis": "SwiftUI .padding() argument is in pt",
        },
        {
            "code": "S2", "name": "swift-offset-x", "value": -4, "unit": "pt",
            "source": "source-literal", "state": "default", "viewport": "any",
            "file": "CardView.swift", "line": 7, "revision": rev,
            "template": ".offset(x: {}, y: 1.5)",
            "unit_basis": "SwiftUI .offset() x coordinate is in pt",
        },
        {
            "code": "S3", "name": "swift-offset-y", "value": 1.5, "unit": "pt",
            "source": "source-literal", "state": "default", "viewport": "any",
            "file": "CardView.swift", "line": 7, "revision": rev,
            "template": ".offset(x: -4, y: {})",
            "unit_basis": "SwiftUI .offset() y coordinate is in pt",
        },
        # Jetpack Compose (dp & sp written right after {} via .dp / .sp; siblings on same line)
        {
            "code": "K1", "name": "compose-pad-h", "value": 16, "unit": "dp",
            "source": "source-literal", "state": "default", "viewport": "any",
            "file": "CardRow.kt", "line": 5, "revision": rev,
            "template": "modifier = Modifier.padding(horizontal = {}.dp, vertical = 12.dp),",
        },
        {
            "code": "K2", "name": "compose-pad-v", "value": 12, "unit": "dp",
            "source": "source-literal", "state": "default", "viewport": "any",
            "file": "CardRow.kt", "line": 5, "revision": rev,
            "template": "modifier = Modifier.padding(horizontal = 16.dp, vertical = {}.dp),",
        },
        {
            "code": "K3", "name": "compose-font", "value": 16, "unit": "sp",
            "source": "source-literal", "state": "default", "viewport": "any",
            "file": "CardRow.kt", "line": 8, "revision": rev,
            "template": 'Text(text = "Item", fontSize = {}.sp)',
        },
        # XAML (dip with unit_basis, negative margin, fractional font size)
        {
            "code": "X1", "name": "xaml-pad", "value": 16, "unit": "dip",
            "source": "source-literal", "state": "default", "viewport": "any",
            "file": "CardControl.xaml", "line": 2, "revision": rev,
            "template": '<Border CornerRadius="10" Padding="{}" MinHeight="48">',
            "unit_basis": "XAML Border.Padding is in device-independent pixels (dip)",
        },
        {
            "code": "X2", "name": "xaml-margin", "value": -2, "unit": "dip",
            "source": "source-literal", "state": "default", "viewport": "any",
            "file": "CardControl.xaml", "line": 3, "revision": rev,
            "template": '<StackPanel Spacing="12" Margin="{}">',
            "unit_basis": "XAML StackPanel.Margin is in dip",
        },
        # Tkinter / Textual integer terminal units (cells, cols, rows)
        {
            "code": "T1", "name": "panel-cols", "value": 80, "unit": "cols",
            "source": "source-literal", "state": "default", "viewport": "80cols",
            "file": "card_widget.py", "line": 2, "revision": rev,
            "template": "PANEL_WIDTH = {} # cols",  # will override in test if needed
            "unit_basis": "Terminal column count",
        },
        {
            "code": "T2", "name": "row-rows", "value": 3, "unit": "rows",
            "source": "source-literal", "state": "default", "viewport": "80x24cells",
            "file": "card_widget.py", "line": 3, "revision": rev,
            "template": "ROW_HEIGHT = {}",  # invalid without right context - replaced below!
            "unit_basis": "Terminal row count",
        },
    ]


def _clean_native_entries(rev: str) -> list[dict]:
    # Use clean right-anchored Python/Swift/Compose/XAML lines.
    base = [e for e in _native_entries(rev) if not e["code"].startswith("T")]
    base.extend([
        {
            "code": "T1", "name": "panel-cols", "value": 80, "unit": "cols",
            "source": "rendered", "driver": "command", "state": "default", "viewport": "80x24cells",
            "part": "panel", "property": "width", "revision": rev, "tolerance": 0,
        },
        {
            "code": "T2", "name": "row-rows", "value": 3, "unit": "rows",
            "source": "rendered", "driver": "command", "state": "default", "viewport": "80x24cells",
            "part": "row", "property": "height", "revision": rev, "tolerance": 0,
        },
        {
            "code": "T3", "name": "gutter-cells", "value": 4, "unit": "cells",
            "source": "rendered", "driver": "command", "state": "default", "viewport": "80x24cells",
            "part": "gutter", "property": "width", "revision": rev, "tolerance": 0,
        },
        {
            "code": "R1", "name": "card-height", "value": 48, "unit": "dp",
            "source": "rendered", "driver": "command", "state": "default", "viewport": "1280x800dp",
            "scale": 1.5, "part": "card", "property": "height", "revision": rev, "tolerance": 0.5,
            "formula": "K1 + K2 + 20",
        },
    ])
    return base


def test_b1_b4_native_literals_command_measurer_and_full_sensitivity(tmp_path):
    repo, rev = _make_native_repo(tmp_path)
    req_log = tmp_path / "adapter-requests.jsonl"
    argv_file = tmp_path / "adapter-argv.json"
    argv_file.write_text(json.dumps([
        sys.executable, str(NATIVE_FIXTURE / "measurer.py"), "--log-request", str(req_log),
    ]), encoding="utf-8")

    parts_file = tmp_path / "parts.json"
    parts = {"card": "CardControl", "panel": "QueuePanel", "row": "QueueRow", "gutter": "Gutter"}
    parts_file.write_text(json.dumps(parts), encoding="utf-8")

    # Test `ux-recast document measure --driver command --adapter-argv FILE`
    meas_out = tmp_path / "measurement.json"
    rc = cli.main([
        "document", "measure", "--driver", "command", "--adapter-argv", str(argv_file),
        "--surface", "desktop", "--state", "default", "--geometry", "1280x800dp", "--scale", "1.5",
        "--parts", str(parts_file), "--property", "card.height", "--property", "card.padding-x",
        "--revision", rev, "--out", str(meas_out),
    ])
    assert rc == 0
    meas_doc = json.loads(meas_out.read_text(encoding="utf-8"))
    assert meas_doc["schema"] == "ux-recast/measurement@2"
    assert meas_doc["values"]["card.height"] == {"value": 48, "unit": "dp"}
    argv_sha = meas_doc["conditions"]["adapter_argv_sha256"]
    assert argv_sha == sha256(argv_file.read_bytes()).hexdigest()

    # Run trace + hardened sensitivity across all 4 native syntaxes + command measurer.
    entries = _clean_native_entries(rev)
    reader = trace.SourceReader(repo)
    measurer_desktop = trace.command_measurer(
        argv_file, parts, surface="desktop", expected_argv_sha256=argv_sha, revision=rev,
    )
    report = trace.trace(entries, reader=reader, measurer=measurer_desktop)
    assert report["passed"] is True, report
    assert report["deltas"] == []

    sens = trace.sensitivity(entries, 60, reader=reader, measurer=measurer_desktop, seed=11)
    assert sens["passed"] is True, sens
    assert sens["caught"] == sens["seeded"] > 0
    assert sens["invalid_reasons"] == []
    assert set(sens["per_class"].keys()) == {
        "value", "line", "literal", "formula", "neighbor-numeric", "unit-swap", "geometry",
    }
    for cls_name, counts in sens["per_class"].items():
        assert counts["seeded"] > 0 and counts["caught"] == counts["seeded"], (cls_name, counts)

    # B4: verify logged adapter requests never carried expected values or tolerances.
    logged = [json.loads(line) for line in req_log.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(logged) >= 2
    for req in logged:
        assert "expected" not in req and "value" not in req and "values" not in req and "tolerance" not in req


def test_b2_adversarial_source_literal_rejections_and_duplicate_anchors(tmp_path):
    repo, rev = _make_native_repo(tmp_path)
    reader = trace.SourceReader(repo)

    # Bare {} template rejected.
    with pytest.raises(ContractError, match="context on both sides"):
        variables.validate_entry({
            "code": "A1", "name": "bare", "value": 16, "unit": "pt",
            "source": "source-literal", "state": "default", "viewport": "any",
            "file": "CardView.swift", "line": 5, "revision": rev,
            "template": "{}", "unit_basis": "pt",
        })

    # Right-missing context rejected.
    with pytest.raises(ContractError, match="context on both sides"):
        variables.validate_entry({
            "code": "A2", "name": "noright", "value": 80, "unit": "cols",
            "source": "source-literal", "state": "default", "viewport": "80cols",
            "file": "card_widget.py", "line": 2, "revision": rev,
            "template": "PANEL_WIDTH = {}", "unit_basis": "cols",
        })

    # Unit suffix mismatch (16.sp vs 16.dp) rejected at validation time.
    with pytest.raises(ContractError, match="conflicts with entry unit"):
        variables.validate_entry({
            "code": "A3", "name": "bad-unit", "value": 16, "unit": "dp",
            "source": "source-literal", "state": "default", "viewport": "any",
            "file": "CardRow.kt", "line": 8, "revision": rev,
            "template": 'Text(text = "Item", fontSize = {}.sp)',
        })

    # Non-integer cells/cols/rows rejected.
    with pytest.raises(ContractError, match="whole integer"):
        variables.validate_entry({
            "code": "A4", "name": "frac-cells", "value": 4.5, "unit": "cells",
            "source": "proposed", "state": "default", "viewport": "80x24cells",
            "proposal": "test",
        })

    # Exact decimal check: 16 rejected against 160, -16, and 16.5.
    tmpl_entry = {"value": 16, "template": ".padding({})"}
    assert variables.source_literal_holds(tmpl_entry, "    .padding(16)") is True
    assert variables.source_literal_holds(tmpl_entry, "    .padding(16.0)") is True
    assert variables.source_literal_holds(tmpl_entry, "    .padding(160)") is False
    assert variables.source_literal_holds(tmpl_entry, "    .padding(-16)") is False
    assert variables.source_literal_holds(tmpl_entry, "    .padding(16.5)") is False

    # Duplicate anchor drift yields `unresolved`, never pass!
    # CardView.swift has `.cornerRadius(8)` on BOTH lines 9 and 10; pin line 8 (which is .frame(minHeight: 44)).
    dup_entry = [{
        "code": "D1", "name": "dup-radius", "value": 8, "unit": "pt",
        "source": "source-literal", "state": "default", "viewport": "any",
        "file": "CardView.swift", "line": 8, "revision": rev,
        "template": ".cornerRadius({})", "unit_basis": "SwiftUI cornerRadius in pt",
    }]
    rep = trace.trace(dup_entry, reader=reader)
    assert rep["passed"] is False
    assert rep["deltas"][0]["kind"] == "unresolved"


def test_b3_crashing_nan_and_stale_argv_fail_closed_never_catch(tmp_path):
    repo, rev = _make_native_repo(tmp_path)
    reader = trace.SourceReader(repo)
    parts = {"card": "CardControl"}
    rendered_entry = [{
        "code": "R1", "name": "card-height", "value": 48, "unit": "dp",
        "source": "rendered", "driver": "command", "state": "default", "viewport": "1280x800dp",
        "scale": 1.5, "part": "card", "property": "height", "revision": rev, "tolerance": 0.5,
    }]

    # 1. Stale adapter argv hash raises stale_adapter.
    argv_ok = tmp_path / "ok.json"
    argv_ok.write_text(json.dumps([sys.executable, str(NATIVE_FIXTURE / "measurer.py")]), encoding="utf-8")
    with pytest.raises(ContractError, match="stale_adapter"):
        trace.command_measurer(argv_ok, parts, surface="desktop", expected_argv_sha256="0" * 64)

    # 2. Crashing measurer fails run and never counts as sensitivity catch.
    argv_crash = tmp_path / "crash.json"
    argv_crash.write_text(json.dumps([sys.executable, str(NATIVE_FIXTURE / "measurer.py"), "--crash"]), encoding="utf-8")
    m_crash = trace.command_measurer(argv_crash, parts, surface="desktop", revision=rev)
    sens_crash = trace.sensitivity(rendered_entry, 5, reader=reader, measurer=m_crash)
    assert sens_crash["passed"] is False and sens_crash["caught"] == 0 and sens_crash["invalid_reasons"]

    # 3. NaN reading fails closed (rejected by validate_measurement_v2 and never counts as catch).
    argv_nan = tmp_path / "nan.json"
    argv_nan.write_text(json.dumps([sys.executable, str(NATIVE_FIXTURE / "measurer.py"), "--nan"]), encoding="utf-8")
    m_nan = trace.command_measurer(argv_nan, parts, surface="desktop", revision=rev)
    sens_nan = trace.sensitivity(rendered_entry, 5, reader=reader, measurer=m_nan)
    assert sens_nan["passed"] is False and sens_nan["caught"] == 0 and sens_nan["invalid_reasons"]

    # 4. --url and --driver command are mutually exclusive.
    parts_file = tmp_path / "parts.json"
    parts_file.write_text(json.dumps(parts), encoding="utf-8")
    assert cli.main([
        "document", "measure", "--url", "http://127.0.0.1:1/", "--driver", "command",
        "--adapter-argv", str(argv_ok), "--surface", "desktop", "--geometry", "1280x800dp",
        "--parts", str(parts_file), "--property", "card.height", "--revision", rev,
        "--out", str(tmp_path / "out.json"),
    ]) == 2


def test_b5_sheet_render_and_document_prepare_accept_measurement_v2(tmp_path):
    repo, rev = _make_native_repo(tmp_path)
    argv_file = tmp_path / "argv.json"
    argv_file.write_text(json.dumps([sys.executable, str(NATIVE_FIXTURE / "measurer.py")]), encoding="utf-8")
    m = command_measure.measure_command(
        argv_file, {"card": "CardControl"}, [("card", "height")],
        surface="desktop", state="default", geometry="1280x800dp", scale=1.5, revision=rev,
    )
    m_path = repo / "meas.json"
    m_path.write_text(json.dumps(m), encoding="utf-8")
    req_path = repo / "doc-req.json"
    req_path.write_text(json.dumps({
        "schema": "ux-recast/documentation-request@1",
        "request_kind": "documentation",
        "project": "native-demo",
        "subject": "Queue card",
        "basis": "observed",
        "outputs": {"guide": False, "sheets": True, "motion": False},
        "components": ["card"],
        "inputs": [{"path": "CardRow.kt", "role": "source"}],
        "out_dir": "ux-design",
    }), encoding="utf-8")
    prepared = doc_packet.prepare(repo, req_path, measurement_path=m_path)
    prompt_text = Path(prepared["prompt"]).read_text(encoding="utf-8")
    assert "Measurement (desktop): native-fixture-stub 1.0.0 at 1280x800dp @1.5x" in prompt_text

    # Sheet render + validate with source-literal + command rendered variables + CLI trace.
    entries = _clean_native_entries(rev)
    spec_doc = {
        "schema": "ux-recast/sheet@1",
        "component": "card",
        "title": "Native Queue Card",
        "scope": "Cross-platform native tokens",
        "dwg_no": "UI-NATIVE-001",
        "rev": "A",
        "date": "2026-12-22",
        "units": "pt / dp / dip / cells",
        "scale": "1:1",
        "basis": "observed",
        "source": "CardView.swift",
        "variables": entries,
        "tables": [{"title": "All", "codes": [e["code"] for e in entries]}],
        "measurement": {
            "surface": "desktop",
            "parts": {"card": "CardControl", "panel": "QueuePanel", "row": "QueueRow", "gutter": "Gutter"},
            "adapter_argv_sha256": m["conditions"]["adapter_argv_sha256"],
        },
        "drawing": {
            "width": 600, "height": 220,
            "views": [{"id": "main", "x": 40, "y": 40, "scale": 1, "ops": [
                {"op": "rect", "x": 0, "y": 0, "w": 200, "h": "R1"},
                {"op": "dim_v", "y1": 0, "y2": "R1", "x": 212, "code": "R1"},
            ]}],
        },
    }
    html = sheet.render(spec_doc)
    validated = sheet.validate(html)
    assert validated["component"] == "card"
    sheet_path = tmp_path / "card.html"
    sheet_path.write_text(html, encoding="utf-8")

    rc = cli.main([
        "document", "trace", "--sheet", str(sheet_path), "--repo", str(repo),
        "--driver", "command", "--adapter-argv", str(argv_file), "--sensitivity", "20", "--seed", "3",
    ])
    assert rc == 0
