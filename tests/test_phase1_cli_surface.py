"""Phase 1 acceptance tests (A1-A8) for #9 all-apps support: CLI surface, contracts, viewer, capture, isolation."""
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

from ux_recast import cli
from ux_recast.contracts import COMPARISON_SCHEMA_V2, ContractError, validate, validate_comparison
from ux_recast.evidence import cli_capture
from ux_recast.providers import local_agent, lugos_autowork
from ux_recast.records import comparisons, evidence_archive, viewer

ROOT = Path(__file__).resolve().parents[1]
CLI_FIXTURE = ROOT / "fixtures" / "cli-triage"


def _copy_fixture_project(tmp_path: Path) -> Path:
    proj = tmp_path / "cli_proj"
    proj.mkdir()
    for name in ("before.py", "after.py", "task.json"):
        shutil.copy(CLI_FIXTURE / name, proj / name)
    # Create an uncurated log with a sentinel that must never enter walkthrough packets.
    (proj / "debug.log").write_text("UXR_UNCURATED_LOG_SENTINEL_CLI_9\n", encoding="utf-8")
    return proj


def _write_steps(path: Path, script: Path, *, mode: str) -> Path:
    if mode == "before":
        steps = [
            {
                "id": "happy",
                "argv": [sys.executable, str(script), "-m", "l", "-p", "u"],
                "env": {"COLUMNS": "80", "NO_COLOR": "1"},
                "timeout_s": 5,
            },
            {
                "id": "invalid",
                "argv": [sys.executable, str(script), "-m", "l", "-p", "bogus"],
                "env": {"COLUMNS": "80", "NO_COLOR": "1"},
                "timeout_s": 5,
            },
            {
                "id": "hang",
                "argv": [sys.executable, str(script), "-m", "t"],
                "env": {"COLUMNS": "80", "NO_COLOR": "1"},
                "timeout_s": 1.0,
            },
        ]
    else:
        steps = [
            {
                "id": "happy",
                "argv": [sys.executable, str(script), "list", "--priority", "urgent"],
                "env": {"COLUMNS": "80", "NO_COLOR": "1"},
                "timeout_s": 5,
            },
            {
                "id": "invalid",
                "argv": [sys.executable, str(script), "list", "--priority", "bogus"],
                "env": {"COLUMNS": "80", "NO_COLOR": "1"},
                "timeout_s": 5,
            },
            {
                "id": "next",
                "argv": [sys.executable, str(script), "next"],
                "env": {"COLUMNS": "80", "NO_COLOR": "1"},
                "timeout_s": 5,
            },
        ]
    path.write_text(json.dumps({"schema": "ux-recast/cli-steps@1", "steps": steps}, indent=2), encoding="utf-8")
    return path


def test_a1_a2_a4_a5_a6_full_cli_cycle_without_playwright(tmp_path, monkeypatch):
    # Enforce browserless execution: simulate Playwright absent even on dev machines that have it installed.
    orig_find_spec = importlib.util.find_spec

    def _no_playwright(name, package=None):
        if name == "playwright" or name.startswith("playwright."):
            return None
        return orig_find_spec(name, package)

    monkeypatch.setattr(importlib.util, "find_spec", _no_playwright)
    assert importlib.util.find_spec("playwright") is None

    proj = _copy_fixture_project(tmp_path)
    app_file = proj / "app.py"
    shutil.copy(proj / "before.py", app_file)

    # 1. Capture 'before' via built-in stdlib `ux-recast capture cli`.
    steps_before = _write_steps(proj / "steps-before.json", app_file, mode="before")
    before_dir = proj / "ux" / "cli-triage" / "before"
    assert cli.main(["capture", "cli", "--steps", str(steps_before), "--out", str(before_dir), "--workspace", str(proj)]) == 0
    before_tr = json.loads((before_dir / "transcript.json").read_text(encoding="utf-8"))
    assert before_tr["schema"] == "ux-recast/transcript@1" and before_tr["kind"] == "cli"
    steps_by_id = {s["id"]: s for s in before_tr["steps"]}
    assert steps_by_id["happy"]["stdout_has_control_bytes"] is True
    assert steps_by_id["happy"]["isatty"] == {"stdin": False, "stdout": False, "stderr": False}
    assert steps_by_id["invalid"]["exit_code"] == 0 and "Traceback" in steps_by_id["invalid"]["stderr"]
    assert steps_by_id["hang"]["timed_out"] is True and steps_by_id["hang"]["exit_code"] is None

    # 2. Control -> enable -> checkpoint -> walkthrough review packet with transcripts only (no screenshots).
    session = "sess-cli-phase1"
    assert cli.main(["control", "--project", str(proj), "--session", session, "mode", "once", "--scope", "cli-triage"]) == 0
    from ux_recast.cycle import control
    cp = control.execute(proj, session, [
        "checkpoint", "--id", "cli-b1", "--stage", "implementation",
        "--affected", "cli-triage", "--task", "task.json",
        "--input", "app.py", "--origin", "checkpoint",
    ])
    assert cp["invoke"] is True
    run_id = cp["run_id"]

    ev_path = proj / "ux" / "cli-triage" / "evidence-before.json"
    ev_path.write_text(json.dumps({
        "transcripts": [
            {"label": "piped happy path", "path": "ux/cli-triage/before/happy.txt"},
            {"label": "invalid priority", "path": "ux/cli-triage/before/invalid.txt"},
            {"label": "piped interactive hang", "path": "ux/cli-triage/before/hang.txt"},
        ]
    }, indent=2), encoding="utf-8")

    prep = local_agent.prepare(proj, session, run_id, ev_path, mode="walkthrough")
    pkt = prep["packet"]

    # A4: validates against schema_version 1 with text-only modality and dropped repository_read (H1).
    validate("packet", pkt)
    assert pkt["schema_version"] == 1
    assert pkt["request"]["input_modalities"] == ["text"]
    assert "visual_inputs" not in pkt["request"]
    assert pkt["request"]["required_capabilities"] == []
    # A2: all three transcripts are hashed in packet["sources"].
    for name in ("happy.txt", "invalid.txt", "hang.txt"):
        assert str((before_dir / name).resolve()) in pkt["sources"]

    # A5: structural walkthrough isolation — zero sentinels in packet.json or prompt text.
    prompt_out = lugos_autowork.prompt(proj, session, run_id)
    pkt_text = json.dumps(pkt, ensure_ascii=False)
    for sentinel in (
        "UXR_SOURCE_SENTINEL_CLI_9",
        "UXR_RATIONALE_SENTINEL_CLI_9",
        "UXR_ASSUMPTION_SENTINEL_CLI_9",
        "UXR_EXTRA_TASK_SENTINEL_CLI_9",
        "UXR_UNCURATED_LOG_SENTINEL_CLI_9",
    ):
        assert sentinel not in pkt_text
        assert sentinel not in prompt_out["task"]
    # File paths do not leak into the prompt either.
    assert "ux/cli-triage/before/happy.txt" not in prompt_out["task"]

    # Record findings -> consume current -> check stale detection (A2) -> repair -> verify -> finish.
    findings_file = proj / "ux" / "cli-triage" / "findings.json"
    findings_file.write_text(json.dumps({
        "schema": "ux-recast/findings@1",
        "provider": "local-agent",
        "task_sha256": pkt["task_sha256"],
        "reviewer": "fixture-fresh-evaluator",
        "findings": [{
            "id": "F1",
            "category": "observed failure",
            "task_step": "invalid priority",
            "observed": "Command printed raw ValueError traceback on stderr and exited 0.",
            "evidence": "invalid priority transcript",
            "principle": "Error prevention and recovery",
            "likely_consequence": "Scripts treat failed commands as success and users cannot tell valid values.",
            "severity": "High",
            "confidence": "high",
            "confidence_reason": "Directly observed in captured transcript.",
            "proposed_correction": "Exit 2 with valid priority options on stderr and empty stdout.",
            "verification": "Re-run capture cli on invalid priority and verify exit_code 2 and clean stdout.",
            "element": "invalid / stderr",
            "kind": "implementation",
        }],
        "remaining_uncertainty": "Automated fixture inspection.",
    }, indent=2), encoding="utf-8")
    rec = local_agent.record(proj, session, run_id, findings_file)
    assert rec["accepted"] is True

    consumed = lugos_autowork.consume(proj, session, run_id)
    assert consumed["applicable"] is True and consumed["findings"] == "current"

    # A1 repair + recheck: switch to after.py, capture after, verify.
    assert control.execute(proj, session, ["phase", run_id, "repair"])["allowed"] is True
    shutil.copy(proj / "after.py", app_file)
    assert control.execute(proj, session, [
        "checkpoint", "--id", "cli-b1", "--stage", "implementation",
        "--affected", "cli-triage", "--task", "task.json",
        "--input", "app.py", "--origin", "repair",
    ])["invoke"] is False
    assert control.execute(proj, session, ["phase", run_id, "verify"])["allowed"] is True

    steps_after = _write_steps(proj / "steps-after.json", app_file, mode="after")
    after_dir = proj / "ux" / "cli-triage" / "after"
    assert cli.main(["capture", "cli", "--steps", str(steps_after), "--out", str(after_dir), "--workspace", str(proj)]) == 0
    after_tr = json.loads((after_dir / "transcript.json").read_text(encoding="utf-8"))
    after_by_id = {s["id"]: s for s in after_tr["steps"]}
    assert after_by_id["happy"]["stdout_has_control_bytes"] is False
    assert after_by_id["invalid"]["exit_code"] == 2 and after_by_id["invalid"]["stdout"] == ""
    assert after_by_id["next"]["timed_out"] is False and after_by_id["next"]["exit_code"] == 0

    # A1 + A6: comparison@3 and compare --moments with escaping, visible controls, and empty-output distinction.
    comp = json.loads((ROOT / "templates/comparison-cli.example.json").read_text(encoding="utf-8"))
    comp_path = proj / "ux" / "cli-triage" / "comparison.json"
    comp_path.write_text(json.dumps(comp, indent=2), encoding="utf-8")
    assert cli.main(["validate", "comparison", str(comp_path)]) == 0
    appended = comparisons.append(proj, comp)
    assert appended["schema"] == "ux-recast/comparison@3"

    moments_path = proj / "ux" / "cli-triage" / "moments.json"
    moments_path.write_text(json.dumps([
        {
            "label": "Piped happy path",
            "before": {
                "note": "Leaks spinner and ANSI into pipe",
                "text": steps_by_id["happy"]["stdout"] + "<script>alert(1)</script>",
                "meta": {"exit_code": 0, "isatty": False, "has_control_bytes": True},
            },
            "after": {
                "note": "Clean piped stdout",
                "text": after_by_id["happy"]["stdout"],
                "meta": {"exit_code": 0, "isatty": False, "has_control_bytes": False},
            },
        },
        {
            "label": "Invalid priority stdout",
            "before": {
                "note": "No stdout recorded",
                "meta": {"exit_code": 0},
            },
            "after": {
                "note": "Stdout intentionally empty on error",
                "text": after_by_id["invalid"]["stdout"],
                "meta": {"exit_code": 2},
            },
        },
    ], indent=2), encoding="utf-8")

    report_html = proj / "ux" / "cli-triage" / "comparison.html"
    assert cli.main(["compare", str(comp_path), "--moments", str(moments_path), "--out", str(report_html)]) == 0
    html = report_html.read_text(encoding="utf-8")
    assert 'content="default-src \'none\'; img-src data:; style-src \'unsafe-inline\'"' in html
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html
    assert r"\r" in html and r"\x1b" in html
    assert "(empty output)" in html
    for sentinel in (
        "UXR_SOURCE_SENTINEL_CLI_9",
        "UXR_RATIONALE_SENTINEL_CLI_9",
        "UXR_ASSUMPTION_SENTINEL_CLI_9",
        "UXR_EXTRA_TASK_SENTINEL_CLI_9",
        "UXR_UNCURATED_LOG_SENTINEL_CLI_9",
    ):
        assert sentinel not in html

    assert control.execute(proj, session, [
        "finish", run_id, "--result", "verified", "--report", "ux/cli-triage/comparison.json",
    ])["allowed"] is True

    # A2: editing a hashed transcript makes consume report stale.
    (before_dir / "happy.txt").write_text("edited after packet\n", encoding="utf-8")
    stale = lugos_autowork.consume(proj, session, run_id)
    assert stale["applicable"] is False and stale["findings"] == "stale"


def test_a3_transcript_containment_extension_count_and_expanded_cap(tmp_path):
    ws = (tmp_path / "ws").resolve()
    ws.mkdir()
    outside = tmp_path / "outside.txt"
    outside.write_text("secret\n", encoding="utf-8")
    (ws / "code.py").write_text("print(1)\n", encoding="utf-8")
    for i in range(6):
        (ws / f"t{i}.txt").write_text(f"step {i}\n", encoding="utf-8")
    # Escape-heavy file: 30 KiB of quotes -> fits raw evidence.json, expands > 64 KiB after JSON escaping.
    (ws / "quotes.txt").write_text('"' * 34000, encoding="utf-8")

    task = json.loads((CLI_FIXTURE / "task.json").read_text(encoding="utf-8"))
    state = {"mode": "once", "scope": ["cli-triage"]}
    run = {
        "run_id": "run1",
        "checkpoint": ["b1", "implementation", "cli-triage"],
        "task": task,
        "budget": {"review_passes": 1, "repair_batches": 1, "verification_passes": 1, "max_actionable_findings": 5},
    }

    def _try(transcripts):
        ev = ws / "ev.json"
        ev.write_text(json.dumps({"transcripts": transcripts}), encoding="utf-8")
        return lugos_autowork.build_packet(ws, state, run, ev, mode="walkthrough", detect_target=None)

    with pytest.raises(ValueError, match="inside the selected workspace"):
        _try([{"label": "escape", "path": "../outside.txt"}])
    with pytest.raises(ValueError, match="must use one of"):
        _try([{"label": "source", "path": "code.py"}])
    with pytest.raises(ValueError, match="up to five"):
        _try([{"label": f"t{i}", "path": f"t{i}.txt"} for i in range(6)])
    with pytest.raises(ValueError, match="supply a smaller explicit excerpt"):
        _try([{"label": "quotes", "path": "quotes.txt"}])


def test_a7_comparison_v3_and_ux_context_contract_rules():
    # comparison@3 fails through @2-only reader with unsupported schema error (not missing viewports).
    v3 = json.loads((ROOT / "templates/comparison-cli.example.json").read_text(encoding="utf-8"))
    validate_comparison(v3)
    with pytest.raises(ContractError) as exc:
        validate_comparison(v3, allowed_schemas=(COMPARISON_SCHEMA_V2,))
    assert exc.value.field == "comparison.schema"
    assert "unsupported comparison schema" in str(exc.value)

    # @3 rejects viewports; @2 still requires viewports.
    bad_v3 = json.loads(json.dumps(v3))
    bad_v3["conditions"]["viewports"] = ["80x24"]
    with pytest.raises(ContractError, match="viewports"):
        validate_comparison(bad_v3)

    # ux_context validation rules: closed object, distinct target/stress, custom requires note.
    task = json.loads((CLI_FIXTURE / "task.json").read_text(encoding="utf-8"))
    validate("task", task)

    dup = json.loads(json.dumps(task))
    dup["ux_context"]["stress"] = dup["ux_context"]["target"]
    with pytest.raises(ContractError, match="distinct"):
        validate("task", dup)

    custom_no_note = json.loads(json.dumps(task))
    custom_no_note["ux_context"]["surface"] = "custom"
    with pytest.raises(ContractError, match="note"):
        validate("task", custom_no_note)

    extra_key = json.loads(json.dumps(task))
    extra_key["ux_context"]["unknown"] = "nope"
    with pytest.raises(ContractError, match="unknown"):
        validate("task", extra_key)


def test_non_web_detect_target_is_skipped_by_surface(tmp_path):
    ws = tmp_path.resolve()
    ev = ws / "ev.json"
    (ws / "out.txt").write_text("ok\n", encoding="utf-8")
    ev.write_text(json.dumps({"transcripts": [{"label": "ok", "path": "out.txt"}]}), encoding="utf-8")
    task = json.loads((CLI_FIXTURE / "task.json").read_text(encoding="utf-8"))
    state = {"mode": "once", "scope": ["cli-triage"]}
    run = {
        "run_id": "run2",
        "checkpoint": ["b1", "implementation", "cli-triage"],
        "task": task,
        "budget": {"review_passes": 1, "repair_batches": 1, "verification_passes": 1, "max_actionable_findings": 5},
    }
    pkt = lugos_autowork.build_packet(ws, state, run, ev, mode="review", detect_target="https://example.test")
    assert '"status": "skipped"' in pkt["request"]["task"]
    assert "skipped: surface (cli) is not web" in pkt["request"]["task"]


def test_cli_capture_normalizes_json_escaped_workspace_paths(tmp_path):
    ws = tmp_path.resolve()
    steps = ws / "steps.json"
    steps.write_text(json.dumps({
        "schema": "ux-recast/cli-steps@1",
        "steps": [{
            "id": "json-path",
            "argv": [sys.executable, "-c", f"import json; print(json.dumps({{'file': {str(ws / 'a.json')!r}}}))"],
            "timeout_s": 5,
        }],
    }), encoding="utf-8")
    out = ws / "out"
    cli_capture.capture_cli(steps, out, workspace=ws)
    tr = json.loads((out / "transcript.json").read_text(encoding="utf-8"))
    assert str(ws) not in tr["steps"][0]["stdout"]
    assert "<WORKSPACE>" in tr["steps"][0]["stdout"]
