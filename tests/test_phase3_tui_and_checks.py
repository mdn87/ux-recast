"""Phase 3 acceptance tests (C1-C5): TUI surface, resize/marks in viewer, non-web #6 replay, cells/cols/rows sensitivity."""
import ast
import importlib.util
import json
from pathlib import Path
import subprocess
import sys

import pytest

from ux_recast import cli
from ux_recast.docs import trace
from ux_recast.evidence.focus_probe import (
    assess_check_run,
    evaluate_focus_return,
    replay_non_web_observer_trials,
    run_predicate_challenge,
)
from ux_recast.records import checks, evidence_archive, viewer

ROOT = Path(__file__).resolve().parents[1]
TUI_FIXTURE = ROOT / "fixtures" / "tui-queue"
VALID_CHECK = {
    "roles": ["list", "item", "detail", "return"],
    "setup": ["filtered", "scrolled", "similar_pair", "insert_before_open_item"],
    "predicate": "focus_returns_to_open_item",
}
EXPECTED_DIGEST = "b4d0556a3eb2ae619fa0a01b7c522651b3b84d75c379ed81a2615d5c0e1df196"


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True, text=True, check=True,
    ).stdout.strip()


def _init_repo(path: Path, remote_url: str, marker: str) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    _git(path, "init", "-b", "main")
    _git(path, "config", "user.email", "test@example.com")
    _git(path, "config", "user.name", "Test")
    (path / "README.md").write_text(f"# {marker}\n", encoding="utf-8")
    _git(path, "add", "README.md")
    _git(path, "commit", "-m", f"init {marker}")
    _git(path, "remote", "add", "origin", remote_url)
    return path


def _run_return_journey(app_mod, observer_fn, *, preserve_identity: bool):
    st = app_mod.QueueState(cols=120, rows=36, color="256", preserve_identity_on_return=preserve_identity)
    st = app_mod.reduce_event(st, ("scroll_to", 1))
    st = app_mod.reduce_event(st, ("down",))  # Q-102
    before_keys = list(st.ordered_keys)
    f_wide = app_mod.frame(st, step="wide-list", action="focus Q-102 at 120x36")
    # Explicit resize step between 120x36 and 80x24 NO_COLOR=1 preserving selection.
    st_narrow = app_mod.reduce_event(st, ("resize", 80, 24, "none"))
    assert st_narrow.focused_key == "Q-102" and st_narrow.selected_key == "Q-102"
    f_narrow = app_mod.frame(st_narrow, step="narrow-resize", action="resize 120x36 -> 80x24 NO_COLOR")

    st_det = app_mod.reduce_event(st_narrow, ("open",))
    st_ins = app_mod.reduce_event(st_det, ("insert_top", ("Q-099", "pending", "Urgent top arrival")))
    st_ret = app_mod.reduce_event(st_ins, ("return",))
    f_ret = app_mod.frame(st_ret, step="return", action="Esc return after Q-099 insert")
    obs = observer_fn(st_ret)
    trace_doc = {
        "surface": "tui",
        "filter_active": st_ret.filter_active,
        "scrolled": True,
        "similar_pair": True,
        "return_complete": st_ret.view == "list",
        "opened_key": "Q-102",
        "before_keys": before_keys,
        "after_keys": obs["ordered_keys"],
        "focused_key": obs["focused_key"],
        "focus_lost": obs["focus_lost"],
    }
    return [f_wide, f_narrow, f_ret], trace_doc


def test_c1_tui_frames_resize_marks_and_no_ansi_regex_in_viewer(tmp_path):
    app_mod = _load_module("tui_queue_app", TUI_FIXTURE / "app.py")
    obs_mod = _load_module("tui_queue_observers", TUI_FIXTURE / "observers.py")

    before_frames, _ = _run_return_journey(app_mod, obs_mod.honest_focus_observer, preserve_identity=False)
    after_frames, _ = _run_return_journey(app_mod, obs_mod.honest_focus_observer, preserve_identity=True)

    comp = {
        "schema": "ux-recast/comparison@3",
        "kind": "product",
        "task": "tui-queue-return",
        "baseline": "position-only return",
        "candidate": "identity-preserving return",
        "criteria": {
            "frozen_at": "2026-12-22T00:00:00Z",
            "items": [
                "Resize 120x36 -> 80x24 NO_COLOR preserves focused item and key hints",
                "Return after top insertion restores real focus to opened item Q-102",
            ],
        },
        "conditions": {
            "content": "10-item pending queue with Q-099 inserted while Q-102 detail is open",
            "surface": "tui",
            "environments": {
                "target": "120x36, colour",
                "stress": "80x24 with NO_COLOR=1, including resize between sizes",
            },
            "revision_before": "before",
            "revision_after": "after",
        },
        "before": {"flow": "flows.md#before", "evidence": ["before.json"]},
        "after": {"flow": "flows.md#after", "evidence": ["after.json"]},
        "structural_changes": [
            {"change": "Track opened item by key instead of list index on return", "reason": "Top insertion shifts indices."},
        ],
        "improvements": [
            {
                "claim": "Keyboard focus returns to Q-102 instead of landing on Q-101",
                "evidence_before": "before return frame: focus mark on Q-101, selection on Q-102",
                "evidence_after": "after return frame: focus mark and cursor on Q-102",
                "kind": "observed",
            },
        ],
        "findings_disposition": [],
        "verification": {"checks": [{"name": "focus_returns_to_open_item", "before": "FAIL", "after": "ok"}], "failure_paths": ["top insert while in detail"]},
        "evidence": ["before.json", "after.json"],
        "assumptions": ["Virtual cell grid fixture."],
        "limitations": ["No live PTY driver exercised."],
        "effort": {"review_passes": 1, "retries": 0, "false_findings": 0, "user_interventions": 0, "wall_time_seconds": 1.0},
        "decision": "pending",
    }
    comp_path = tmp_path / "comparison.json"
    comp_path.write_text(json.dumps(comp, indent=2), encoding="utf-8")

    # Pair resize frame + return frame with structured cursor & marks and lines scroll_unit.
    moments = [
        {
            "label": "Resize 120x36 -> 80x24 (NO_COLOR=1)",
            "before": {
                "note": "Narrow grid preserves Q-102",
                "text": "\n".join(before_frames[1]["lines"]),
                "cursor": before_frames[1]["cursor"],
                "marks": before_frames[1]["marks"],
                "scroll": 1,
                "scroll_unit": "rows",
                "meta": {"terminal": "80x24", "color": "none"},
            },
            "after": {
                "note": "Narrow grid preserves Q-102",
                "text": "\n".join(after_frames[1]["lines"]),
                "cursor": after_frames[1]["cursor"],
                "marks": after_frames[1]["marks"],
                "scroll": 1,
                "scroll_unit": "rows",
                "meta": {"terminal": "80x24", "color": "none"},
            },
        },
        {
            "label": "Return after Q-099 inserted above Q-102",
            "before": {
                "note": "Focus drifted to Q-101 while selection stayed on Q-102",
                "text": "\n".join(before_frames[2]["lines"]),
                "cursor": before_frames[2]["cursor"],
                "marks": before_frames[2]["marks"],
                "meta": {"focused": "Q-101", "selected": "Q-102"},
            },
            "after": {
                "note": "Focus followed Q-102",
                "text": "\n".join(after_frames[2]["lines"]),
                "cursor": after_frames[2]["cursor"],
                "marks": after_frames[2]["marks"],
                "meta": {"focused": "Q-102", "selected": "Q-102"},
            },
        },
    ]
    moments_path = tmp_path / "moments.json"
    moments_path.write_text(json.dumps(moments, indent=2), encoding="utf-8")
    out_html = tmp_path / "comparison.html"
    assert cli.main(["compare", str(comp_path), "--moments", str(moments_path), "--out", str(out_html)]) == 0
    html = out_html.read_text(encoding="utf-8")
    assert '<mark data-kind="focus">' in html
    assert '<mark data-kind="selection">' in html
    assert '<mark data-kind="cursor">' in html
    assert "Scroll · 1 rows" in html
    assert "Keys: j/k Move" in html

    # Verify viewer.py imports no regex engine and contains no ANSI SGR parser.
    viewer_src = (ROOT / "src" / "ux_recast" / "records" / "viewer.py").read_text(encoding="utf-8")
    viewer_ast = ast.parse(viewer_src)
    imported = {
        alias.name.split(".")[0]
        for node in ast.walk(viewer_ast)
        if isinstance(node, ast.Import)
        for alias in node.names
    } | {
        node.module.split(".")[0]
        for node in ast.walk(viewer_ast)
        if isinstance(node, ast.ImportFrom) and node.module
    }
    assert "re" not in imported


def test_c2_c3_non_web_observer_replay_rejects_broken_and_self_certified(tmp_path):
    app_mod = _load_module("tui_queue_app_c2", TUI_FIXTURE / "app.py")
    obs_mod = _load_module("tui_queue_observers_c2", TUI_FIXTURE / "observers.py")

    # 1. All 3 broken observers MUST fail raw-trial replay; honest observer MUST pass.
    for broken in (
        obs_mod.broken_selection_observer,
        obs_mod.broken_fixed_index_observer,
        obs_mod.broken_missing_observer,
    ):
        raw = obs_mod.run_three_trials(broken, reduce_event=app_mod.reduce_event, QueueState=app_mod.QueueState)
        # Even if an adapter attaches self-certified booleans, replay ignores them!
        raw["qualified"] = True
        raw["verified"] = True
        rep = replay_non_web_observer_trials(raw)
        assert rep["qualified"] is False, (broken.__name__, rep)

    honest_trials = obs_mod.run_three_trials(
        obs_mod.honest_focus_observer, reduce_event=app_mod.reduce_event, QueueState=app_mod.QueueState,
    )
    honest_sha = obs_mod.observer_digest(obs_mod.honest_focus_observer)
    assert replay_non_web_observer_trials(honest_trials, expected_observer_build_sha256=honest_sha)["qualified"] is True

    # 2. C3: adapter-supplied qualified=True without raw trials stays advisory; conflict -> inconclusive; cli -> not_applicable.
    _, pass_trace = _run_return_journey(app_mod, obs_mod.honest_focus_observer, preserve_identity=True)
    advisory_no_trials = assess_check_run(
        pass_trace,
        predicate_challenge=run_predicate_challenge(),
        surface="tui",
        non_web_trials=None,
    )
    assert advisory_no_trials["result"] == "advisory"

    # Conflicting focus_lost and on_body yields inconclusive.
    assert evaluate_focus_return({**pass_trace, "focus_lost": False, "on_body": True})["result"] == "inconclusive"
    # CLI is not_applicable.
    assert evaluate_focus_return({**pass_trace, "surface": "cli"})["result"] == "not_applicable"
    assert assess_check_run(pass_trace, predicate_challenge=run_predicate_challenge(), surface="cli")["result"] == "not_applicable"

    # 3. Full two-project qualification replay in records/checks.py (BOTH supporting pass AND prior-failure branch!).
    repo_a = _init_repo(tmp_path / "tui_a", "https://github.com/example/tui-a.git", "tui-a")
    repo_b = _init_repo(tmp_path / "tui_b", "https://github.com/example/tui-b.git", "tui-b")
    check_file = tmp_path / "check.json"
    check_file.write_text(json.dumps(VALID_CHECK), encoding="utf-8")

    _, fail_trace_a = _run_return_journey(app_mod, obs_mod.honest_focus_observer, preserve_identity=False)
    _, pass_trace_a = _run_return_journey(app_mod, obs_mod.honest_focus_observer, preserve_identity=True)
    _, pass_trace_b = _run_return_journey(app_mod, obs_mod.honest_focus_observer, preserve_identity=True)

    def _record(repo: Path, run_id: str, tr: dict, trials_doc: dict | None, *, verdict: str, status: str, obs_sha: str, prior_id=None):
        tr_rel = f"traces/{run_id}.json"
        (repo / tr_rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / tr_rel).write_text(json.dumps(tr, indent=2), encoding="utf-8")
        cited = [tr_rel]
        meta = {
            "digest": EXPECTED_DIGEST,
            "surface": "tui",
            "toolkit": "tui-queue-grid",
            "observer_build_sha256": obs_sha,
            "binding_sha256": "2" * 64,
            "build": "rev-tui-1",
            "challenge": {"predicate": run_predicate_challenge(), "qualified": True},
            "result": verdict,
            "reason": "tui run",
            "trace": tr_rel,
        }
        if trials_doc is not None:
            trials_rel = f"traces/{run_id}.trials.json"
            (repo / trials_rel).write_text(json.dumps(trials_doc, indent=2), encoding="utf-8")
            meta["observer_trials"] = trials_rel
            cited.append(trials_rel)
        if prior_id is not None:
            meta["prior_failure_outcome"] = prior_id
        return evidence_archive.record_check(
            repo, run_id,
            {"kind": "outcome", "summary": f"TUI {run_id}", "result": status, "check": meta},
            cited=cited,
        )

    # Without archived raw trials, qualification MUST fail even with challenge.qualified=True.
    no_trials_a = _record(repo_a, "no-trials-a", pass_trace_a, None, verdict="pass", status="verified", obs_sha=honest_sha)
    pass_b = _record(repo_b, "pass-b", pass_trace_b, honest_trials, verdict="pass", status="verified", obs_sha=honest_sha)
    checks.trial(repo_a, no_trials_a["id"], check_file)
    checks.trial(repo_b, pass_b["id"], check_file)
    with pytest.raises(ValueError, match="observer_trials"):
        checks.qualify(repo_a, no_trials_a["id"], repo_b, pass_b["id"])

    # Broken observer on the PRIOR FAILURE branch MUST ALSO be rejected!
    broken_trials = obs_mod.run_three_trials(
        obs_mod.broken_selection_observer, reduce_event=app_mod.reduce_event, QueueState=app_mod.QueueState,
    )
    broken_sha = obs_mod.observer_digest(obs_mod.broken_selection_observer)
    bad_prior = _record(repo_a, "bad-prior", fail_trace_a, broken_trials, verdict="fail", status="remaining", obs_sha=broken_sha)
    pass_with_bad_prior = _record(
        repo_a, "pass-bad-prior", pass_trace_a, honest_trials,
        verdict="pass", status="verified", obs_sha=honest_sha, prior_id=bad_prior["id"],
    )
    with pytest.raises(ValueError, match="raw-trial replay failed"):
        checks.qualify(repo_a, pass_with_bad_prior["id"], repo_b, pass_b["id"])

    # Honest observer on both supporting pass AND prior failure qualifies cleanly!
    good_prior = _record(repo_a, "good-prior", fail_trace_a, honest_trials, verdict="fail", status="remaining", obs_sha=honest_sha)
    pass_a = _record(
        repo_a, "pass-a", pass_trace_a, honest_trials,
        verdict="pass", status="verified", obs_sha=honest_sha, prior_id=good_prior["id"],
    )
    q = checks.qualify(repo_a, pass_a["id"], repo_b, pass_b["id"])
    assert q["qualified"] is True and q["digest"] == EXPECTED_DIGEST


def test_c4_tui_cells_cols_rows_sensitivity(tmp_path):
    repo = tmp_path / "tui_spec_repo"
    repo.mkdir()
    (repo / "layout.py").write_text(
        "PANEL_COLS = (80) # cols\nLIST_ROWS = (20) # rows\nGUTTER_CELLS = (3) # cells\n",
        encoding="utf-8", newline="\n",
    )
    _git(repo, "init", "-q")
    _git(repo, "-c", "user.name=t", "-c", "user.email=t@example.test", "add", ".")
    _git(repo, "-c", "user.name=t", "-c", "user.email=t@example.test", "commit", "-q", "-m", "tui layout")
    rev = _git(repo, "rev-parse", "HEAD")

    argv_file = tmp_path / "tui-argv.json"
    argv_file.write_text(json.dumps([sys.executable, str(TUI_FIXTURE / "measurer.py")]), encoding="utf-8")
    parts = {"panel": "root", "list": "queue-list", "gutter": "focus-gutter"}
    entries = [
        {
            "code": "C1", "name": "panel-cols-src", "value": 80, "unit": "cols",
            "source": "source-literal", "state": "default", "viewport": "80x24cells",
            "file": "layout.py", "line": 1, "revision": rev,
            "template": "PANEL_COLS = ({}) # cols", "unit_basis": "Terminal width in cols",
        },
        {
            "code": "R1", "name": "list-rows-src", "value": 20, "unit": "rows",
            "source": "source-literal", "state": "default", "viewport": "80x24cells",
            "file": "layout.py", "line": 2, "revision": rev,
            "template": "LIST_ROWS = ({}) # rows", "unit_basis": "Visible list rows",
        },
        {
            "code": "G1", "name": "gutter-cells-src", "value": 3, "unit": "cells",
            "source": "source-literal", "state": "default", "viewport": "80x24cells",
            "file": "layout.py", "line": 3, "revision": rev,
            "template": "GUTTER_CELLS = ({}) # cells", "unit_basis": "Focus prefix gutter in cells",
        },
        {
            "code": "M1", "name": "panel-width", "value": 80, "unit": "cols",
            "source": "rendered", "driver": "command", "state": "default", "viewport": "80x24cells",
            "part": "panel", "property": "width", "revision": rev, "tolerance": 0,
        },
        {
            "code": "M2", "name": "list-height", "value": 20, "unit": "rows",
            "source": "rendered", "driver": "command", "state": "default", "viewport": "80x24cells",
            "part": "list", "property": "height", "revision": rev, "tolerance": 0,
        },
        {
            "code": "M3", "name": "gutter-width", "value": 3, "unit": "cells",
            "source": "rendered", "driver": "command", "state": "default", "viewport": "80x24cells",
            "part": "gutter", "property": "width", "revision": rev, "tolerance": 0,
        },
    ]
    measurer = trace.command_measurer(argv_file, parts, surface="tui", revision=rev)
    sens = trace.sensitivity(entries, 30, reader=trace.SourceReader(repo), measurer=measurer, seed=5)
    assert sens["passed"] is True, sens
    assert sens["caught"] == sens["seeded"] > 0
    assert sens["invalid_reasons"] == []


def test_c5_zero_pty_curses_or_tkinter_imports():
    forbidden = {"pty", "curses", "tkinter", "_tkinter"}
    targets = [
        *sorted((ROOT / "src" / "ux_recast").rglob("*.py")),
        *sorted((ROOT / "fixtures" / "cli-triage").glob("*.py")),
        *sorted((ROOT / "fixtures" / "tui-queue").glob("*.py")),
        *sorted((ROOT / "fixtures" / "native-literals").glob("*.py")),
    ]
    for path in targets:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert alias.name.split(".")[0] not in forbidden, f"{path} imports {alias.name}"
            elif isinstance(node, ast.ImportFrom) and node.module:
                assert node.module.split(".")[0] not in forbidden, f"{path} imports from {node.module}"
