"""Compatibility with PR #9 and the reviewed release inventory."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path

import pytest

from ux_recast import scenarios, toolkit, toolkit_artifacts as art


def shipped():
    return json.loads(Path("skills/explore-interactions/references/scenarios.json").read_bytes())


def shared_source():
    cat = shipped()
    key = "table-behaviors"
    links = ["data-table", "linked-queue-range"]
    next(s for s in cat["sources"] if s["key"] == key)["destination"] = links
    cat["ledger"]["references"][0]["destinations"][key] = links.copy()
    next(e for e in cat["entries"] if e["id"] == links[1])["sources"].append(key)
    return cat


def test_shared_source_requires_an_explicit_export_destination(tmp_path):
    cat = shared_source()
    scenarios.validate(cat)
    key = "table-behaviors"
    expected = ["data-table", "linked-queue-range"]
    files = toolkit.load_bundle()["files"]

    def run(*args):
        return toolkit._run(toolkit._parse([*args, "--view", "scenarios", "--by-source"]), files, cat)

    assert [e["id"] for e in scenarios.search(cat, key)["matches"]] == expected
    assert [e["id"] for e in run("show", key)["entries"]] == expected
    assert next(s for s in run("list")["sources"] if s["key"] == key)["destination"] == expected
    out = tmp_path / "shared"
    for choice in ([], ["--destination", "date-range"]):
        with pytest.raises(ValueError, match="destination"):
            run("export", key, "--out", str(out), *choice)
        assert not out.exists()
    run("export", key, "--destination", expected[1], "--out", str(out))
    assert art.verify(out, files, cat)["id"] == expected[1]
    for bad in ([], expected[::-1], expected * 2, [*expected, "missing"]):
        broken = deepcopy(cat)
        next(s for s in broken["sources"] if s["key"] == key)["destination"] = bad
        broken["ledger"]["references"][0]["destinations"][key] = bad
        with pytest.raises(ValueError):
            scenarios.validate(broken)


def test_offline_lookup_has_all_shared_destinations(browser, tmp_path):
    cat = shared_source()
    page = browser.new_page()
    try:
        path = tmp_path / "multi.html"
        path.write_text(art.gallery(toolkit.load_bundle()["files"], cat), encoding="utf-8")
        page.context.set_offline(True)
        page.goto(path.as_uri())
        page.locator("#query").fill("table-behaviors")
        ids = page.locator("#results button").evaluate_all("bs=>bs.map(b=>b.dataset.id)")
        assert ids == ["data-table", "linked-queue-range"]
    finally:
        page.close()


def test_release_manifest_binds_runtime_ledger_and_scoped_sources(tmp_path):
    cat = shipped()
    files = toolkit.load_bundle()["files"]
    entry = next(e for e in cat["entries"] if e["id"] == "inline-preview")
    dest = tmp_path / "release"
    art.write_new(dest, art.build(files, cat, entry, "cli"))
    desc = json.loads((dest / "descriptor.json").read_bytes())
    assert desc["schema"] == "ux-recast/scenario-export@2"
    assert list(desc["sources"]) == entry["sources"]
    assert len(desc["release_sha256"]) == 64
    assert art.verify(dest, files, cat)["status"] == "verified"
    for name in ("match.js", "exercises.js", "frame.html"):
        with pytest.raises(ValueError, match="trusted"):
            art.verify(dest, {**files, art.ASSETS + name: b"changed"}, cat)
    cat["ledger"]["references"][0]["notice"] = "different"
    assert json.loads(art.build(files, cat, entry, "cli")["descriptor.json"])["release_sha256"] != desc["release_sha256"]


def test_legacy_projection_is_the_unchanged_first_release():
    current = shipped()
    assert current["schema"] == "ux-recast/scenarios@2"
    old = deepcopy(current)
    old.pop("ledger")
    old.update(schema="ux-recast/scenarios@1", revision="1", entries=old["entries"][:32])
    for entry in old["entries"]:
        entry.pop("exercises", None)
        entry.pop("advice", None)
        entry["evidence"]["revision"] = "1"
    assert sha256(art._json(old)).hexdigest() == "012162fc3faa2255ce3c9a5047f62887657aee21f61dc29a82765e73aa3f4d2d"
    scenarios.validate(old)
    old["entries"].pop()
    with pytest.raises(ValueError):
        scenarios.validate(old)


def test_v2_expands_only_with_reviewed_inventory_and_matching_external_pins():
    catalog = shipped()
    assert "ledger" in catalog
    example = deepcopy(catalog["entries"][0])
    key = "local-trial"
    example.update(id=key, title="Local trial", fixture=key, sources=[])
    for side in example["variants"]:
        side["id"] = key
    example["evidence"].update(fixture=key, check_ids=[f"{key}-{n+1}" for n in range(len(example["checks"]))])
    catalog["entries"].append(example)
    with pytest.raises(ValueError):
        scenarios.validate(catalog)
    catalog["ledger"]["authored"][key] = "comparison"
    scenarios.validate(catalog)
    reference = {"repository": "example/design", "license": "Apache-2.0",
                 "notice": "Example authors, licensed under Apache-2.0.", "destinations": {}}
    catalog["ledger"]["references"].append(reference)
    for name in ["queue-filter", "queue-list"]:
        pin = deepcopy(catalog["sources"][0])
        path = f"src/{name}.ts"
        pin.update(key=name, path=path, destination=key, license="Apache-2.0", attribution="Example authors",
                   url=f"https://github.com/example/design/blob/{pin['revision']}/{path}")
        example["sources"].append(name)
        catalog["sources"].append(pin)
        reference["destinations"][name] = key
    scenarios.validate(catalog)
    for changes in ({"url": pin["url"] + "?private"}, {"license": "unknown"}, {"sha256": "invalid"},
                    {"path": "../outside", "url": pin["url"].replace(path, "../outside")}):
        bad = deepcopy(catalog)
        bad["sources"][-1].update(changes)
        with pytest.raises(ValueError):
            scenarios.validate(bad)
    catalog["sources"].pop()
    with pytest.raises(ValueError):
        scenarios.validate(catalog)


def test_original_only_release_has_no_upstream_license_or_inventory_dependency():
    catalog = shipped()
    entry = next(e for e in catalog["entries"] if e["id"] == "linked-queue-range")
    catalog.update(entries=[entry], families=["Data"], sources=[], redirects={})
    catalog["ledger"].update(authored={entry["id"]: "comparison"}, references=[])
    for key in ("license_pin", "license_url", "legacy_revision"):
        del catalog["provenance"][key]
    scenarios.validate(catalog)
    notice = art.build({}, catalog, entry, "cli")["NOTICE.txt"]
    assert b"UX Recast" in notice and b"Batuhan" not in notice


def test_notice_is_scoped_to_the_reviewed_repository():
    catalog = shipped()
    catalog["ledger"]["references"][0]["notice"] = "unrelated license"
    with pytest.raises(ValueError):
        scenarios.validate(catalog)
