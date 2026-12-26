"""Offline CLI, catalog integrity and standalone example exports."""
from __future__ import annotations

import json
from pathlib import Path
import re
import subprocess
import sys

import pytest

from ux_recast import skills, toolkit


ROOT = Path(__file__).resolve().parents[1]


def run(tmp_path, *args, fails=False):
    cmd = [sys.executable, "-m", "ux_recast.cli", "toolkit", *args]
    result = subprocess.run(cmd, cwd=tmp_path, capture_output=True, text=True, encoding="utf-8", timeout=15)
    if fails:
        assert result.returncode == 2 and not result.stdout and "Traceback" not in result.stderr
        return result.stderr
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout) if result.stdout else None


def test_search_by_task_without_promoting_or_copying_code(tmp_path):
    for term, first in (
        ("people keep tapping Export twice", "button-to-progress"),
        ("layout jump while loading", "skeleton-handoff"),
        ("menu trigger focus return", "origin-aware-menu"),
        ("tap pill glide", "tab-pill-glide"),
        ("save favorite", "liquid-heart"),
    ):
        result = run(tmp_path, "search", term)
        assert result["status"] == "proposed" and result["surface"] == "web"
        assert result["matches"][0]["id"] == first and len(result["matches"]) <= 5
        assert all(p["baseline"] and p["avoid"] and "source" not in p for p in result["matches"])
    assert run(tmp_path, "search", "zzyzx")["matches"] == []
    assert run(tmp_path, "search", "the and to")["matches"] == []
    skipped = run(tmp_path, "search", "progress", "--surface", "tui")
    assert skipped["matches"] == [] and skipped["skipped"] == "surface"
    assert list(tmp_path.iterdir()) == []


def test_catalog_and_standalone_examples(tmp_path):
    summary = run(tmp_path, "list")
    ids = [p["id"] for p in summary["patterns"]]
    source = ROOT / "skills/explore-interactions/assets/toolkit"
    assert sorted(ids) == sorted(file.stem for file in source.glob("*.html"))
    assert len(set(ids)) == len(ids) >= 10
    for key in ids:
        assert re.fullmatch("[a-z][a-z0-9-]*", key)
        row = run(tmp_path, "show", key)
        assert row["pattern"]["id"] == key
        for field in ("name", "family", "keywords", "use", "avoid", "baseline", "access", "reduced", "check", "try"):
            assert row["pattern"][field].strip()
        snippet = row["source"]
        assert snippet == (source / f"{key}.html").read_text(encoding="utf-8")
        assert "prefers-reduced-motion" in snippet
        assert not re.search(r"https?://|\bfetch\(|<script[^>]*src=", snippet)
    out = "my example.html"
    run(tmp_path, "export", key, "--out", out)
    assert snippet in (tmp_path / out).read_text(encoding="utf-8")


def test_bad_id_and_overwrite_protection(tmp_path):
    for cmd in ("show", "export"):
        tail = ("--out", "out.html") if cmd == "export" else ()
        assert "unknown pattern" in run(tmp_path, cmd, "../coverage", *tail, fails=True)
    target = tmp_path / "out.html"
    assert not target.exists()
    target.write_text("preserve", encoding="utf-8")
    for args in (("gallery",), ("export", "toggle-squash")):
        run(tmp_path, *args, "--out", target.name, fails=True)
        assert target.read_bytes() == b"preserve"


def test_gallery_payload_is_inert_and_matches_show(tmp_path):
    run(tmp_path, "gallery", "--out", "patterns.html")
    page = (tmp_path / "patterns.html").read_text(encoding="utf-8")
    assert 'sandbox="allow-scripts"' in page and "allow-same-origin" not in page
    payload = page.split('id="data">', 1)[1].split("</script>", 1)[0]
    assert "<" not in payload
    data = json.loads(payload)
    assert set(data["examples"]) == {item["id"] for item in data["patterns"]}
    for key, source in data["examples"].items():
        assert source == toolkit.example(skills.load_bundle()["files"], {"id": key})
