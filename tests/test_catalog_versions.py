"""Compatibility with PR #9 and the reviewed release inventory."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path

import pytest

from ux_recast import scenarios, toolkit_artifacts as art


def shipped():
    return json.loads(Path("skills/explore-interactions/references/scenarios.json").read_bytes())


def test_legacy_projection_is_the_unchanged_first_release():
    current = shipped()
    assert current["schema"] == "ux-recast/scenarios@2"
    old = deepcopy(current)
    old.pop("ledger")
    old.update(schema="ux-recast/scenarios@1", revision="1", entries=old["entries"][:32])
    for entry in old["entries"]:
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
