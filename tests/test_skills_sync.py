"""Tests for #7: packaged skill bundle parity, self-contained sync, doctor drift/shadows, and tool runner."""
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from ux_recast import cli, skills

ROOT = Path(__file__).resolve().parents[1]


def _init_git_repo(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "-C", str(path), "init", "-b", "main"], capture_output=True, check=True)
    return path


def test_skill_data_matches_canonical_sources_and_links_resolve():
    proc = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "sync_skill_data.py"), "--check"],
        capture_output=True, text=True, encoding="utf-8",
    )
    assert proc.returncode == 0, proc.stderr + proc.stdout
    bundle = skills.load_bundle()
    assert bundle["tool_format"] == 1
    catalog = json.loads(bundle["files"]["explore-interactions/references/toolkit.json"])
    assert "tools/assets/gallery.html" in bundle["files"]
    for pattern in catalog["patterns"]:
        assert f"tools/assets/toolkit/{pattern['id']}.html" in bundle["files"]
    assert len(bundle["bundle_digest"]) == 64


def test_project_sync_writes_self_contained_skills_and_repeat_is_noop(tmp_path):
    repo = _init_git_repo(tmp_path / "app with spaces café")
    home = tmp_path / "isolated_home"
    home.mkdir()

    dry = skills.sync_skills(scope="project", project=repo, home=home, dry_run=True)
    assert dry["exit_code"] == 0 and dry["applied"] is False
    assert not (repo / ".agents").exists() and not (repo / ".ux-recast").exists()

    applied = skills.sync_skills(scope="project", project=repo, home=home)
    assert applied["exit_code"] == 0 and applied["applied"] is True

    # Self-contained files exist in both .agents/skills and .claude/skills with inert provenance marker.
    for dest in (".agents/skills", ".claude/skills"):
        ei = repo / dest / "explore-interactions" / "SKILL.md"
        iu = repo / dest / "improve-ux" / "SKILL.md"
        assert ei.is_file() and iu.is_file()
        assert (repo / dest / "explore-interactions" / "references" / "tools.md").is_file()
        catalog = ei.parent / "references" / "toolkit.json"
        assert json.loads(catalog.read_bytes())["surface"] == "web"
        scenarios = json.loads((catalog.parent / "scenarios.json").read_bytes())
        assert len(scenarios["sources"]) == 32 and len(scenarios["entries"]) == 34
        assert (catalog.parent / "batu-license.txt").is_file()
        assert not list(ei.parent.rglob("*.js"))
        assert not list(ei.parent.rglob("*.html"))
        assert (repo / dest / "improve-ux" / "references" / "playbook-improve-ux.md").is_file()
        assert (repo / dest / "improve-ux" / "templates" / "flows.md").is_file()
        ei_text = ei.read_text(encoding="utf-8")
        assert ei_text.startswith("---\n")
        assert "<!-- ux-recast-managed: skill=explore-interactions " in ei_text
        # Zero CLI-shell-out stub requirement to read instructions.
        assert "ux-recast skills read" not in ei_text

    # Repeat sync leaves files and mtimes untouched.
    target_file = repo / ".agents/skills/explore-interactions/SKILL.md"
    before_mtime = target_file.stat().st_mtime_ns
    repeat = skills.sync_skills(scope="project", project=repo, home=home)
    assert repeat["exit_code"] == 0 and repeat["applied"] is True
    assert all(a["action"] == "unchanged" for a in repeat["actions"])
    assert target_file.stat().st_mtime_ns == before_mtime

    # Doctor is read-only and reports files_ok + discovery: unverified.
    doc = skills.doctor(scope="project", project=repo, home=home)
    assert doc["exit_code"] == 0
    assert sum(1 for c in doc["checks"] if c["code"] == "files_ok") == 2
    assert all(c["discovery"] == "unverified" for c in doc["clients"])


def test_patch_upgrade_stays_usable_while_tool_format_break_errors(tmp_path):
    repo = _init_git_repo(tmp_path / "repo")
    home = tmp_path / "home"
    home.mkdir()
    assert skills.sync_skills(scope="project", project=repo, home=home)["exit_code"] == 0

    # Simulate an older synced release with the same tool_format -> advisory drift, NOT bricked.
    lock_path = repo / ".ux-recast" / "skills.lock.json"
    lock = json.loads(lock_path.read_text(encoding="utf-8"))
    lock["version"] = "0.1.0.dev2"
    lock["bundle_digest"] = "0" * 64
    lock_path.write_text(json.dumps(lock, indent=2) + "\n", encoding="utf-8")

    # Non-strict doctor warns (advisory) and exits 0; --strict exits 1.
    doc = skills.doctor(scope="project", project=repo, home=home, strict=False)
    assert doc["exit_code"] == 0
    drift = [c for c in doc["checks"] if c["code"] == "version_drift"]
    assert len(drift) == 1 and drift[0]["severity"] == "advisory"

    doc_strict = skills.doctor(scope="project", project=repo, home=home, strict=True)
    assert doc_strict["exit_code"] == 1

    # Updating requires explicit --update; without it, sync refuses if content differs.
    # Simulate an actual bundle content difference on one managed file while keeping lock consistent with old bytes.
    ei_path = repo / ".agents/skills/explore-interactions/SKILL.md"
    old_bytes = b"---\nname: explore-interactions\ndescription: old\n---\nold body\n"
    ei_path.write_bytes(old_bytes)
    lock["files"][".agents/skills/explore-interactions/SKILL.md"] = skills._sha256_bytes(old_bytes)
    lock_path.write_text(json.dumps(lock, indent=2) + "\n", encoding="utf-8")

    refused = skills.sync_skills(scope="project", project=repo, home=home, update=False)
    assert refused["exit_code"] == 1 and refused["applied"] is False
    assert ei_path.read_bytes() == old_bytes

    updated = skills.sync_skills(scope="project", project=repo, home=home, update=True)
    assert updated["exit_code"] == 0 and updated["applied"] is True
    assert skills.doctor(scope="project", project=repo, home=home, strict=True)["exit_code"] == 0

    # Incompatible tool_format must error even without --strict.
    lock2 = json.loads(lock_path.read_text(encoding="utf-8"))
    lock2["tool_format"] = 99
    lock_path.write_text(json.dumps(lock2, indent=2) + "\n", encoding="utf-8")
    doc_incompat = skills.doctor(scope="project", project=repo, home=home, strict=False)
    assert doc_incompat["exit_code"] == 1
    assert any(c["code"] == "incompatible_tool" for c in doc_incompat["checks"])


def test_conflicts_and_real_host_shadow_roots_are_detected_safely(tmp_path):
    repo = _init_git_repo(tmp_path / "repo")
    home = tmp_path / "home"
    home.mkdir()

    # 1. Unmanaged handwritten file blocks entire sync with zero writes.
    hand = repo / ".agents/skills/explore-interactions/SKILL.md"
    hand.parent.mkdir(parents=True)
    hand.write_text("custom local skill\n", encoding="utf-8")
    res = skills.sync_skills(scope="project", project=repo, home=home)
    assert res["exit_code"] == 1 and not (repo / ".claude").exists()
    assert hand.read_text(encoding="utf-8") == "custom local skill\n"
    hand.unlink()

    # 2. Legacy .claude/commands/<name>.md blocks sync without deleting it.
    cmd = repo / ".claude/commands/explore-interactions.md"
    cmd.parent.mkdir(parents=True)
    cmd.write_text("legacy forwarder\n", encoding="utf-8")
    res2 = skills.sync_skills(scope="project", project=repo, home=home)
    assert res2["exit_code"] == 1 and any("legacy Claude command" in c["reason"] for c in res2["conflicts"])
    cmd.unlink()

    # 3. Clean sync succeeds, then local edit is detected by both doctor and sync --update.
    assert skills.sync_skills(scope="project", project=repo, home=home)["exit_code"] == 0
    managed = repo / ".claude/skills/improve-ux/SKILL.md"
    managed.write_text(managed.read_text(encoding="utf-8") + "\nlocal edit\n", encoding="utf-8")
    doc_mod = skills.doctor(scope="project", project=repo, home=home)
    assert doc_mod["exit_code"] == 1 and any(c["code"] == "modified" for c in doc_mod["checks"])
    assert skills.sync_skills(scope="project", project=repo, home=home, update=True)["exit_code"] == 1

    # 4. Higher-priority global roots (~/.gemini/config/skills & ~/.codex/skills) surface as shadow_risk.
    (home / ".gemini/config/skills/explore-interactions").mkdir(parents=True)
    (home / ".codex/skills/improve-ux").mkdir(parents=True)
    doc_sh = skills.doctor(scope="project", project=repo, home=home)
    shadow_targets = {c["target"] for c in doc_sh["checks"] if c["code"] == "shadow_risk"}
    assert "~/.gemini/config/skills/explore-interactions" in shadow_targets
    assert "~/.codex/skills/improve-ux" in shadow_targets


def test_user_scope_nested_dir_refusal_and_bundled_tools(tmp_path, monkeypatch):
    # Non-git directory refuses --scope project and points to --scope user.
    plain = tmp_path / "not-a-repo"
    plain.mkdir()
    with pytest.raises(ValueError, match="--scope user"):
        skills.resolve_target(scope="project", project=plain)

    # Nested directory without --project refuses cleanly.
    repo = _init_git_repo(tmp_path / "repo")
    nested = repo / "sub" / "dir"
    nested.mkdir(parents=True)
    monkeypatch.chdir(nested)
    with pytest.raises(ValueError, match="--project"):
        skills.resolve_target(scope="project", project=None)

    # User scope installs into isolated HOME cleanly.
    home = tmp_path / "user_home"
    home.mkdir()
    res = skills.sync_skills(scope="user", home=home)
    assert res["exit_code"] == 0 and res["applied"] is True
    assert (home / ".config/ux-recast/skills.lock.json").is_file()
    assert (home / ".agents/skills/explore-interactions/SKILL.md").is_file()
    assert (home / ".claude/skills/improve-ux/SKILL.md").is_file()
    assert skills.doctor(scope="user", home=home)["exit_code"] == 0

    # Bundled tools execute in caller's CWD without a source checkout.
    work = tmp_path / "caller_work"
    work.mkdir()
    monkeypatch.chdir(work)
    cases = work / "cases.json"
    cases.write_text(json.dumps([{
        "name": "Demo", "question": "Which slot?", "context": "Test.", "remove": "B",
        "slots": [{"label": "10:00", "available": ["A", "B"], "need": 1}],
    }]), encoding="utf-8")
    assert cli.main(["skills", "tool", "coverage", "--", "cases.json", "--out", "study.html"]) == 0
    assert (work / "study.html").is_file()
    csv_file = work / "ux-guidelines.csv"
    csv_file.write_text("Category,Issue,Platform,Do,Don't,Severity\nInput,Keyboard focus,Web,Show focus,Hide focus,High\n", encoding="utf-8")
    assert cli.main(["skills", "tool", "reference", "--", "guidance", "keyboard", "--file", "ux-guidelines.csv"]) == 0
