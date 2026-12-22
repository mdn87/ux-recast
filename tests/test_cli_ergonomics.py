"""Regression tests for P1 CLI dogfood findings F-01 through F-05."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]


def _run(*args: str, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT / "src")
    return subprocess.run(
        [sys.executable, "-m", "ux_recast.cli", *args],
        cwd=str(cwd or ROOT),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


def test_f02_f03_help_writes_grouped_80col_output_to_stdout():
    proc = _run("--help")
    assert proc.returncode == 0
    assert proc.stderr == ""
    assert proc.stdout.startswith("usage: ux-recast <command> [args...]")
    for line in proc.stdout.splitlines():
        assert len(line) <= 80, f"Help line exceeds 80 columns ({len(line)}): {line!r}"
    # No internal jargon leaked into top-level help.
    for jargon in ("Lugos scripts", "shim", "D-07"):
        assert jargon not in proc.stdout
    for heading in ("Review & walkthroughs", "Comparisons & validation", "Documentation specs", "Evidence capture & setup"):
        assert heading in proc.stdout


def test_f01_unknown_and_missing_command_write_actionable_stderr():
    bad = _run("bogus-verb")
    assert bad.returncode == 2
    assert bad.stdout == ""
    assert "unknown command 'bogus-verb'" in bad.stderr
    assert "Available commands:" in bad.stderr
    assert "ux-recast --help" in bad.stderr

    empty = _run()
    assert empty.returncode == 2
    assert empty.stdout == ""
    assert "missing command" in empty.stderr
    assert "ux-recast --help" in empty.stderr


def test_f04_document_measure_flag_conflict_writes_stderr_with_empty_stdout(tmp_path):
    parts = tmp_path / "parts.json"
    parts.write_text('{"a": "#a"}', encoding="utf-8")
    argv_file = tmp_path / "argv.json"
    argv_file.write_text('["python"]', encoding="utf-8")
    proc = _run(
        "document", "measure",
        "--url", "http://127.0.0.1:1/",
        "--driver", "command",
        "--adapter-argv", str(argv_file),
        "--surface", "desktop",
        "--geometry", "1024x768px",
        "--parts", str(parts),
        "--property", "a.height",
        "--revision", "abc",
        "--out", str(tmp_path / "m.json"),
    )
    assert proc.returncode == 2
    assert proc.stdout == ""
    assert "mutually exclusive" in proc.stderr
    assert "invoke" not in proc.stderr


def test_f05_validate_lists_all_missing_required_fields_with_expected_types(tmp_path):
    bad_task = tmp_path / "bad-task.json"
    bad_task.write_text(json.dumps({"flow": "demo"}), encoding="utf-8")
    proc = _run("validate", "task", str(bad_task))
    assert proc.returncode == 2
    assert proc.stderr == ""
    data = json.loads(proc.stdout)
    assert data["valid"] is False
    assert data["field"] == "task.goal"
    assert "task.goal: missing" in data["error"]
    missing_fields = {item["field"]: item["expected"] for item in data["missing"]}
    assert "task.goal" in missing_fields
    assert "task.acceptance" in missing_fields
    assert "task.source" in missing_fields
    assert "string" in missing_fields["task.goal"]
    assert "array" in missing_fields["task.acceptance"]
    assert "missing" in data["hint"]

    # Non-JSON file reports a clean stderr error instead of an unhandled traceback.
    corrupt = tmp_path / "corrupt.json"
    corrupt.write_text("{not json", encoding="utf-8")
    bad_json = _run("validate", "task", str(corrupt))
    assert bad_json.returncode == 2
    assert bad_json.stdout == ""
    assert "Traceback" not in bad_json.stderr
    assert "cannot read JSON" in bad_json.stderr
