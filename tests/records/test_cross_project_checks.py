"""Tests for #6: closed check@1 contracts, DOM focus probe + decoy challenge, packetless archive, and qualification."""
import json
from pathlib import Path
import subprocess
import sys

import pytest

from ux_recast import cli
from ux_recast.contracts import ContractError, check_digest, validate_check
from ux_recast.evidence.focus_probe import (
    assess_check_run,
    evaluate_focus_return,
    probe_page,
    run_dom_observer_challenge,
    run_predicate_challenge,
)
from ux_recast.records import checks, evidence_archive, lessons

VALID_CHECK = {
    "roles": ["list", "item", "detail", "return"],
    "setup": ["filtered", "scrolled", "similar_pair", "insert_before_open_item"],
    "predicate": "focus_returns_to_open_item",
}
EXPECTED_DIGEST = "b4d0556a3eb2ae619fa0a01b7c522651b3b84d75c379ed81a2615d5c0e1df196"


def _git(repo: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True, text=True, encoding="utf-8", check=True,
    )
    return proc.stdout.strip()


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


def _pass_trace(opened="key-b"):
    return {
        "filter_active": True,
        "scrolled": True,
        "similar_pair": True,
        "return_complete": True,
        "opened_key": opened,
        "before_keys": ["key-a", opened, "key-c"],
        "after_keys": ["key-new", "key-a", opened, "key-c"],
        "focused_key": opened,
        "on_body": False,
    }


def _fail_trace_body(opened="key-b"):
    return {**_pass_trace(opened), "focused_key": None, "on_body": True}


def _record_outcome(repo: Path, run_id: str, trace: dict, *, result_status="verified", verdict="pass", prior_id=None):
    trace_rel = f"traces/{run_id}.json"
    trace_path = repo / trace_rel
    trace_path.parent.mkdir(parents=True, exist_ok=True)
    trace_path.write_text(json.dumps(trace, indent=2), encoding="utf-8")
    check_meta = {
        "digest": EXPECTED_DIGEST,
        "binding_sha256": "1" * 64,
        "build": "rev-001",
        "challenge": {"predicate": run_predicate_challenge()},
        "result": verdict,
        "reason": "recorded test run",
        "trace": trace_rel,
    }
    if prior_id is not None:
        check_meta["prior_failure_outcome"] = prior_id
    return evidence_archive.record_check(
        repo,
        run_id,
        {"kind": "outcome", "summary": f"Run {run_id}", "result": result_status, "check": check_meta},
        cited=[trace_rel],
    )


def test_check_contract_matches_canonical_digest_and_rejects_leaks():
    validate_check(VALID_CHECK)
    assert check_digest(VALID_CHECK) == EXPECTED_DIGEST
    with pytest.raises(ContractError):
        validate_check({**VALID_CHECK, "remedy": "call row.focus()"})
    with pytest.raises(ContractError):
        validate_check({**VALID_CHECK, "roles": ["list", "list", "detail", "return"]})
    with pytest.raises(ContractError):
        validate_check({**VALID_CHECK, "predicate": "arbitrary_js"})


def test_predicate_evaluator_and_challenge_distinguish_all_verdicts():
    assert evaluate_focus_return(_pass_trace())["result"] == "pass"
    assert evaluate_focus_return(_fail_trace_body())["result"] == "fail"
    assert evaluate_focus_return({**_pass_trace(), "focused_key": "key-a"})["result"] == "fail"
    # Dropped filter or missing index shift is inconclusive, never a pass.
    assert evaluate_focus_return({**_pass_trace(), "filter_active": False})["result"] == "inconclusive"
    assert evaluate_focus_return({**_pass_trace(), "after_keys": ["key-a", "key-b", "key-c"]})["result"] == "inconclusive"

    good = run_predicate_challenge()
    assert good == {"qualified": True, "identity_result": "pass", "position_result": "fail"}

    always_pass = run_predicate_challenge(lambda _: {"result": "pass"})
    assert always_pass["qualified"] is False
    assert assess_check_run(_pass_trace(), predicate_challenge=always_pass)["result"] == "advisory"


def test_dom_observer_decoy_challenge_catches_aria_pressed_confusion():
    pw = pytest.importorskip("playwright.sync_api")
    with pw.sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except Exception as exc:
            pytest.skip(f"Chromium unavailable: {exc}")
        try:
            page = browser.new_page()
            # Trusted focus_probe must read real document.activeElement and ignore decoy aria-pressed.
            good = run_dom_observer_challenge(page, key_attribute="data-trail-key")
            assert good["qualified"] is True
            assert good["identity_focused_key"] == "B"
            assert good["position_focused_key"] == "A"

            # A buggy observer reading [aria-pressed="true"] instead of focus MUST fail the decoy challenge.
            def buggy_pressed_probe(pg, *, list_selector, item_selector, key_attribute):
                return pg.evaluate(
                    """({ listSelector, itemSelector, keyAttr }) => {
                        const list = document.querySelector(listSelector);
                        const keys = [...list.querySelectorAll(itemSelector)].map(el => el.getAttribute(keyAttr));
                        const pressed = list.querySelector('[aria-pressed="true"]')?.closest(itemSelector);
                        return { ordered_keys: keys, focused_key: pressed?.getAttribute(keyAttr) ?? null, on_body: false };
                    }""",
                    {"listSelector": list_selector, "itemSelector": item_selector, "keyAttr": key_attribute},
                )

            bad = run_dom_observer_challenge(page, key_attribute="data-trail-key", probe_fn=buggy_pressed_probe)
            assert bad["qualified"] is False
            assert bad["identity_result"] == "fail"
            assert bad["position_result"] == "pass"
            verdict = assess_check_run(_pass_trace(), predicate_challenge=run_predicate_challenge(), dom_challenge=bad)
            assert verdict["result"] == "advisory"
        finally:
            browser.close()


def test_packetless_archive_works_without_ux_review_and_is_write_once(tmp_path):
    repo = _init_repo(tmp_path / "app", "https://github.com/example/app.git", "app")
    assert not (repo / ".ux-review").exists()
    out = _record_outcome(repo, "check-001", _pass_trace())
    assert out["run"] == "check-001"
    assert any(p.endswith("/manifest.json") for p in out["evidence"])
    # Mutating the cited file and archiving under the same run ID must fail (write-once).
    (repo / "traces/check-001.json").write_text('{"tampered": true}', encoding="utf-8")
    with pytest.raises(ValueError, match="write-once"):
        evidence_archive.archive_check(repo, "check-001", cited=["traces/check-001.json"])


def test_verified_identity_refuses_shallow_clones_and_shared_root_dual_remotes(tmp_path):
    repo_a = _init_repo(tmp_path / "repo_a", "https://github.com/org/alpha.git", "alpha")
    (repo_a / "b.txt").write_text("second commit\n", encoding="utf-8")
    _git(repo_a, "add", "b.txt")
    _git(repo_a, "commit", "-m", "second")

    # Shallow clone must be rejected.
    shallow = tmp_path / "shallow"
    subprocess.run(
        ["git", "clone", "--depth", "1", f"file:///{repo_a.as_posix()}", str(shallow)],
        capture_output=True, text=True, check=True,
    )
    with pytest.raises(ValueError, match="shallow"):
        lessons.verified_identity(shallow)

    # Full clone with a DIFFERENT remote URL still shares the same root commit -> NOT independent.
    fork = tmp_path / "fork"
    subprocess.run(["git", "clone", str(repo_a), str(fork)], capture_output=True, text=True, check=True)
    _git(fork, "remote", "set-url", "origin", "https://github.com/other/fork-of-alpha.git")
    id_a = lessons.verified_identity(repo_a)
    id_fork = lessons.verified_identity(fork)
    assert id_a["origin"] != id_fork["origin"]
    assert lessons.projects_independent(id_a, id_fork) is False

    # Truly unrelated repo IS independent.
    repo_b = _init_repo(tmp_path / "repo_b", "https://github.com/org/beta.git", "beta")
    id_b = lessons.verified_identity(repo_b)
    assert lessons.projects_independent(id_a, id_b) is True


def test_end_to_end_trial_qualify_and_local_catalog_match(tmp_path):
    repo_a = _init_repo(tmp_path / "dias_like", "https://github.com/example/dias.git", "dias")
    repo_b = _init_repo(tmp_path / "unrelated", "https://github.com/example/orders.git", "orders")
    check_file = tmp_path / "check.json"
    check_file.write_text(json.dumps(VALID_CHECK), encoding="utf-8")
    local_cat = tmp_path / "user-catalog"

    # Record a real failure (like Dias Phase A: focus dropped to body), then a passing rerun in repo_a.
    fail_a = _record_outcome(repo_a, "run-fail", _fail_trace_body("key-beta"), result_status="remaining", verdict="fail")
    pass_a_no_prior = _record_outcome(repo_a, "run-pass-1", _pass_trace("key-beta"), verdict="pass")
    pass_a = _record_outcome(repo_a, "run-pass-2", _pass_trace("key-beta"), verdict="pass", prior_id=fail_a["id"])
    pass_b = _record_outcome(repo_b, "run-pass-b", _pass_trace("order-2"), verdict="pass")

    tr_a = checks.trial(repo_a, pass_a["id"], check_file)
    tr_b = checks.trial(repo_b, pass_b["id"], check_file)
    assert tr_a["digest"] == EXPECTED_DIGEST and tr_b["digest"] == EXPECTED_DIGEST

    # Without a linked real prior failure, qualification must be refused.
    with pytest.raises(ValueError, match="prior_failure_outcome"):
        checks.qualify(repo_a, pass_a_no_prior["id"], repo_b, pass_b["id"])

    # With a real prior failure + two independent repos, qualification succeeds and installs to local catalog.
    q = checks.qualify(repo_a, pass_a["id"], repo_b, pass_b["id"], install_local=True, local_catalog=local_cat)
    assert q["qualified"] is True
    assert q["digest"] == EXPECTED_DIGEST
    assert Path(q["qualification_file"]).is_file()

    # Matching roles finds it in the local catalog; partial roles returns empty.
    matched = checks.match(["list", "item", "detail", "return", "filter"], local_catalog=local_cat)
    assert len(matched["matches"]) == 1
    assert matched["matches"][0]["digest"] == EXPECTED_DIGEST
    assert matched["matches"][0]["tier"] == "local"
    assert checks.match(["list", "detail"], local_catalog=local_cat)["matches"] == []

    # Tampering with archived trace causes qualification replay to fail closed.
    archived_trace = repo_b / ".ux-recast/evidence/checks/run-pass-b/cited/traces/run-pass-b.json"
    archived_trace.write_text('{"tampered": true}', encoding="utf-8")
    with pytest.raises(ValueError, match="digest mismatch"):
        checks.qualify(repo_a, pass_a["id"], repo_b, pass_b["id"])

    # CLI validate check works too.
    assert cli.main(["validate", "check", str(check_file)]) == 0
