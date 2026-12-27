"""End-to-end offline contracts, independent of browser-rendering checks."""
import hashlib
import json
from pathlib import Path

import pytest

from ux_recast import toolkit


def call(capsys, *args, error=None):
    assert toolkit.main(list(args)) == (2 if error else 0)
    out, err = capsys.readouterr()
    if error:
        assert not out and error in err
        return
    assert not err
    return json.loads(out)


def test_catalog_contract(capsys):
    view = ["--view", "scenarios"]
    entries = call(capsys, "list", *view)["entries"]
    assert len(entries) == len({e["id"] for e in entries}) == 36
    assert sum(e["kind"] == "comparison" for e in entries) == 30
    sources = call(capsys, "list", *view, "--by-source")["sources"]
    assert len(sources) == 32 and sum(s["readme"] for s in sources) == 30
    item = call(capsys, "show", "focus-flow", "--by-source", *view)["entry"]
    assert item["id"] == "return-to-record" and item["states"]
    assert call(capsys, "verify")["status"] == "verified"
    call(capsys, "show", "../../foo", *view, error="unknown")
    assert not call(capsys, "search", "filter coffee beans")["matches"]
    for query, key in [("people keep tapping Export twice", "button-to-progress"),
                       ("filter queue jobs by waiting minutes", "linked-queue-range"),
                       ("which corner was cut away", "specimen-inspection"),
                       ("keyboard focus returns to same row after insertion", "return-to-record")]:
        found = call(capsys, "search", query, *view)
        assert found["matches"][0]["id"] == key
        assert "source" not in found["matches"][0]


@pytest.mark.parametrize("key,surface,web", [
    ("button-to-progress", "web", True), ("return-to-record", "web", True),
    ("linked-queue-range", "web", True), ("specimen-inspection", "web", True),
    ("tree-navigation", "web", True), ("responsive-board", "web", True),
    ("canvas-navigation", "web", True), ("inline-preview", "web", True),
    ("ui-casing", "web", False), ("cursor-craft", "web", False),
    ("return-to-record", "mobile", False),
])
def test_portable_export(capsys, tmp_path, key, surface, web):
    folder = tmp_path / "pair"
    args = ["export", key, "--view", "scenarios", "--surface", surface, "--out", str(folder)]
    out = call(capsys, *args)
    assert (out["execution"] == "web") is web
    names = {"README.md", "states.json", "checks.json", "NOTICE.txt", "descriptor.json"}
    if web:
        names |= {"plain.html", "enhanced.html"}
    extra = {"canvas-navigation": "dependencies", "inline-preview": "retarget"}.get(key)
    if extra:
        names.update({f"{extra}-states.json", f"{extra}-checks.json"})
    assert {x.name for x in folder.iterdir()} == names
    verify = ["verify", "--in", str(folder)]
    assert call(capsys, *verify)["status"] == "verified"
    call(capsys, *args, error="exists")
    extra = folder / "unlisted"
    extra.write_text("preserve")
    call(capsys, *verify, error="file set")
    extra.unlink()
    # The attacker can change both the payload and its local checksum.
    readme = folder / "README.md"
    readme.write_bytes(b"new unchecked content")
    desc = folder / "descriptor.json"
    d = json.loads(desc.read_bytes())
    d["files"]["README.md"] = {"bytes": readme.stat().st_size,
                                 "sha256": hashlib.sha256(readme.read_bytes()).hexdigest()}
    desc.write_text(json.dumps(d))
    call(capsys, *verify, error="trusted")


def test_unsafe_destination_and_invalid_input(capsys, tmp_path):
    target = tmp_path / "data"
    target.mkdir()
    (target / "descriptor.json").write_text("[]")
    call(capsys, "verify", "--in", str(target), error="descriptor")
    link = tmp_path / "alias"
    try:
        link.symlink_to(target, target_is_directory=True)
    except OSError:
        pytest.skip("link creation unavailable")
    call(capsys, "export", "data-table", "--view", "scenarios", "--out", str(link / "out"), error="link")
    assert not (target / "out").exists()


def test_different_release_never_implies_trusted_provenance(tmp_path, capsys):
    dest = tmp_path / "text"
    call(capsys, "export", "ux-writing", "--view", "scenarios", "--out", str(dest))
    descriptor = dest / "descriptor.json"
    data = json.loads(descriptor.read_bytes())
    data["catalog_revision"] = "999"
    descriptor.write_text(json.dumps(data), encoding="utf-8")
    result = call(capsys, "verify", "--in", str(dest))
    assert result["status"] == "unverified" and result["internal_consistency"] is True
    assert result["behavior"] == "unmeasured"


def test_public_preview_is_disconnected(tmp_path, capsys, monkeypatch):
    import socket
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(socket, "create_connection", lambda *a, **k: pytest.fail("unexpected connection"))
    result = call(capsys, "discover", "--provider", "deft", "--topic", "list-return")
    assert result["status"] == "preview" and result["leads"] == []
    assert result["request"]["arguments"]["query"] == "keyboard focus list"
    assert not list(tmp_path.iterdir())
