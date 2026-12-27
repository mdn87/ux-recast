"""Offline source refresh: integrity, quarantine, explicit acceptance and rollback."""
from __future__ import annotations

import argparse
from copy import deepcopy
from hashlib import sha1, sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import time

import pytest

from ux_recast import toolkit_maintenance as maintenance

OLD, NEW = "d" * 40, "e" * 40
REPO = "batuhankarasakal/Skills"
HOLDER = "Batuhan Karasakal"
MIT = f"""MIT License

Copyright (c) 2026 {HOLDER}

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
"""
FOCUS = "# Focus flow\n\nReturn focus to the record.\n\nWarning: heuristic scans miss focus handled in another file.\n"
LIST = "# List motion\n\nKeep the reading position.\n"


def digests(text):
    raw = text.encode("utf-8")
    return {"blob": sha1(b"blob %d\0" % len(raw) + raw).hexdigest(), "sha256": sha256(raw).hexdigest(), "bytes": len(raw)}


def skill(key):
    return f"skills/{key}/SKILL.md"


def source(key, text, **extra):
    return {"key": key, "destination": "return-to-record", "family": "Continuity", "revision": OLD,
            "url": f"https://github.com/{REPO}/blob/{OLD}/{skill(key)}", "path": skill(key), **digests(text),
            "license": "MIT", "attribution": HOLDER, "readme": True, **extra}


def entry(key, sources, **extra):
    return {"id": key, "title": key.replace("-", " "), "kind": "comparison", "families": ["Continuity"],
            "task": f"Do {key}.", "baseline": f"Plain {key}.", "variation": f"Enhanced {key}.", "sources": sources, **extra}


@pytest.fixture
def catalog():
    return {"schema": "ux-recast/scenarios@1", "revision": "1",
            "sources": [source("focus-flow", FOCUS), source("list-motion", LIST)],
            "entries": [entry("return-to-record", ["focus-flow", "list-motion"]), entry("route-return", [])]}


class Pack:
    """A valid pack for the accepted state. Tests change one thing at a time."""

    def __init__(self, root):
        self.root = root
        self.texts = {skill("focus-flow"): FOCUS, skill("list-motion"): LIST}
        self.keys = {skill("focus-flow"): "focus-flow", skill("list-motion"): "list-motion"}
        self.baseline, self.extra, self.reviews, self.notices = {}, {}, {}, []
        self.license, self.readme, self.manifest, self.raw = MIT, None, {}, {}

    def add(self, key, text, path=None, **extra):
        path = path or skill(key)
        self.texts[path], self.keys[path], self.extra[path] = text, key, extra
        return self

    def move(self, key, path, new_key=None):
        self.texts[path] = self.texts.pop(skill(key))
        self.keys.pop(skill(key))
        self.keys[path] = new_key or key
        return self

    def drop(self, key):
        self.texts.pop(skill(key))
        self.keys.pop(skill(key))
        return self

    def change(self, key, text, baseline):
        self.texts[skill(key)], self.baseline[skill(key)] = text, baseline
        return self

    def review(self, key, disposition="accepted", acknowledge=(), **extra):
        text = next((self.texts[p] for p, k in self.keys.items() if k == key), "")
        self.reviews[key] = {"disposition": disposition, "reason": f"Reviewed {key}.",
                             "sha256": digests(text)["sha256"], "acknowledge": list(acknowledge), **extra}
        return self

    def write(self):
        shutil.rmtree(self.root, ignore_errors=True)
        readme = self.readme
        if readme is None:
            readme = "# Skills\n" + "".join(f"- [{k}]({p}): text\n" for p, k in self.keys.items())
        docs = {"LICENSE": self.license, "README.md": readme}
        everything = {**docs, **self.texts, **{path: text for path, text in self.notices}}
        manifest = {
            "schema": "ux-recast/source-pack@1", "repository": REPO, "revision": NEW, "retrieved": "2026-12-26T12:00:00Z",
            "source_review": {"status": "reviewed", "reason": "Complete files inspected."},
            "license": {"id": "MIT", "path": "LICENSE", **digests(self.license)},
            "readme": {"path": "README.md", **digests(readme)},
            "notices": [{"path": path, **digests(text)} for path, text in self.notices],
            "tree": [{"path": path, "blob": digests(text)["blob"]} for path, text in everything.items()],
            "files": [{"key": self.keys[path], "path": path, **digests(text), **self.extra.get(path, {})}
                      for path, text in self.texts.items()],
            "reviews": self.reviews, **self.manifest}
        for folder, texts in (("files", everything), ("baseline", self.baseline)):
            for path, text in texts.items():
                target = self.root / folder / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(self.raw.get(path, text.encode("utf-8")) if folder == "files" else text.encode("utf-8"))
        (self.root / "pack.json").write_text(json.dumps(manifest), encoding="utf-8")
        return self.root


@pytest.fixture
def pack(tmp_path):
    return Pack(tmp_path / "pack")


def refresh(pack, catalog, out=None):
    root = pack.write() if isinstance(pack, Pack) else pack
    parser = argparse.ArgumentParser()
    maintenance.add_commands(parser.add_subparsers(dest="command", required=True))
    argv = ["refresh", "--in", str(root)] + (["--out", str(out)] if out else [])
    return maintenance.run(parser.parse_args(argv), catalog)


def changes(result):
    return {c["key"] or c["path"]: c for c in result["changes"]}


def load(path):
    return json.loads(path.read_text("utf-8"))


def reviewed_files(tmp_path, *, review="accepted", remove_warning=False):
    """A reviewed local scope with two source files. Neither is a skill."""
    cat = load(Path("skills/explore-interactions/references/scenarios.json"))
    repo = "example/selection"
    root = tmp_path / "pack"
    ledger = {"repository": repo, "license": "Apache-2.0", "notice": "Example selection authors",
              "destinations": {"selection-list": "data-table", "selection-range": ["data-table", "linked-queue-range"]}}
    cat["ledger"]["references"].append(ledger)
    license_text = "Example Apache-2.0 license fixture"
    license_pin = {"path": "COPYING", "id": ledger["license"], **digests(license_text)}
    manifest = {"schema": "ux-recast/source-pack@2", "repository": repo, "revision": NEW,
                "retrieved": "2026-12-27T12:00:00Z", "license": license_pin, "files": [], "reviews": {},
                "source_review": {"status": "reviewed", "reason": "Offline fixture review."}}
    (root / "files/src").mkdir(parents=True)
    (root / "baseline/src").mkdir(parents=True)
    (root / "files/COPYING").write_bytes(license_text.encode())
    for key, target in ledger["destinations"].items():
        path = f"src/{key}.ts"
        before = f"// {key}\nWarning: check the anchor.\n"
        after = "// Same implementation in two contexts.\n" + ("" if remove_warning else "Warning: check the anchor.\n")
        pin = {"key": key, "path": path, "destination": target}
        cat["sources"].append({**pin, **digests(before), "family": "Data", "revision": OLD, "title": key,
                               "url": f"https://github.com/{repo}/blob/{OLD}/{path}", "retrieved": "2026-12-26",
                               "license": ledger["license"], "attribution": ledger["notice"], "disposition": "comparison"})
        for entry in cat["entries"]:
            if entry["id"] in maintenance.scenarios.destinations(pin):
                entry["sources"].append(key)
        (root / "baseline" / path).write_bytes(before.encode())
        (root / "files" / path).write_bytes(after.encode())
        manifest["files"].append({**pin, **digests(after)})
        manifest["reviews"][key] = {"disposition": review, "reason": "Review fixture", "sha256": digests(after)["sha256"]}
    manifest["tree"] = [{"path": p["path"], "blob": p["blob"]} for p in [license_pin, *manifest["files"]]]
    raw = json.dumps(manifest).encode()
    (root / "pack.json").write_bytes(raw)
    ledger["reviewed_pack"] = {"manifest_sha256": sha256(raw).hexdigest(), "revision": NEW,
                               "keys": sorted(ledger["destinations"]), "license_sha256": license_pin["sha256"]}
    maintenance.scenarios.validate(cat)
    return root, cat


def test_reviewed_pack_keeps_distinct_links_and_leaves_other_scopes_alone(tmp_path):
    root, cat = reviewed_files(tmp_path)
    out = tmp_path / "result"
    result = refresh(root, cat, out)
    assert sorted(result["staged"]) == ["selection-list", "selection-range"]
    assert len(result["changes"]) == 2
    assert "reviewed" in result["revision_binding"]
    candidate = load(out / "candidate/scenarios.json")
    maintenance.scenarios.validate(candidate)
    assert candidate["sources"][:-2] == cat["sources"][:-2]
    assert all(s["revision"] == NEW for s in candidate["sources"][-2:])
    assert "reviewed_pack" not in candidate["ledger"]["references"][-1]
    assert load(out / "rollback/scenarios.json") == cat


@pytest.mark.parametrize("failure", ["tree", "grant", "license", "baseline", "warning", "deferred", "unreviewed"])
def test_reviewed_pack_refuses_untrusted_or_incomplete_changes(tmp_path, failure):
    root, cat = reviewed_files(tmp_path, review="deferred" if failure == "deferred" else "accepted",
                               remove_warning=failure == "warning")
    scope = cat["ledger"]["references"][-1]
    if failure == "tree":
        manifest = load(root / "pack.json")
        manifest["tree"][0]["blob"] = "f" * 40
        (root / "pack.json").write_text(json.dumps(manifest), encoding="utf-8")
    if failure == "grant":
        scope["reviewed_pack"]["revision"] = "f" * 40
    if failure == "unreviewed":
        del scope["reviewed_pack"]
    if failure in ("tree", "grant", "unreviewed"):
        with pytest.raises(ValueError, match="reviewed"):
            refresh(root, cat)
        return
    if failure == "license":
        (root / "files/COPYING").write_bytes(b"changed")
    if failure == "baseline":
        for p in (root / "baseline/src").iterdir():
            p.write_bytes(b"wrong")
    result = refresh(root, cat, tmp_path / "out")
    assert not result["staged"] and not (tmp_path / "out/candidate").exists()
    assert all(c["status"] == ("deferred" if failure == "deferred" else "quarantined")
               for c in result["changes"])


def test_same_content_at_a_new_revision_is_not_adopted_by_itself(pack, catalog, tmp_path):
    before = deepcopy(catalog)
    result = refresh(pack, catalog, tmp_path / "proposal")
    assert result["status"] == "skipped" and "no reviewed source changes" in result["reason"]
    assert {c["status"] for c in result["changes"]} == {"unchanged"}
    assert not (tmp_path / "proposal").exists() and catalog == before


def test_preview_writes_nothing(pack, catalog, tmp_path):
    pack.add("route-notes", "# Notes\n", destination="route-return", title="Route notes").review("route-notes")
    result = refresh(pack, catalog)
    assert result["status"] == "preview" and result["staged"] == ["route-notes"] and result["saved"] is None
    assert sorted(p.name for p in tmp_path.iterdir()) == ["pack"]


def test_accepted_addition_is_staged_with_a_rollback_copy(pack, catalog, tmp_path):
    before, out = deepcopy(catalog), tmp_path / "proposal"
    pack.add("route-notes", "# Notes\n", destination="route-return", title="Route notes")
    pack.review("route-notes", behavior="Adds a focus check.", tests="route-return Back test", migration="None.")
    result = refresh(pack, catalog, out)
    assert result["status"] == "ok" and result["catalog_revision"] == "1" and catalog == before
    candidate = load(out / "candidate/scenarios.json")
    added = candidate["sources"][-1]
    assert added == {
        "key": "route-notes", "title": "Route notes", "destination": "route-return", "family": "Continuity",
        "url": f"https://github.com/{REPO}/blob/{NEW}/{skill('route-notes')}", "revision": NEW, "path": skill("route-notes"),
        **digests("# Notes\n"), "utf16_units": 8, "retrieved": "2026-12-26", "license": "MIT",
        "attribution": f"Copyright (c) 2026 {HOLDER}", "disposition": "comparison", "readme": True}
    assert candidate["entries"][1]["sources"] == ["route-notes"] and candidate["revision"] == "2"
    assert candidate["sources"][:2] == before["sources"]
    assert load(out / "rollback/scenarios.json") == before
    assert (out / "upstream-license.txt").read_bytes() == MIT.encode()
    proposal = load(out / "proposal.json")
    change = changes(proposal)["route-notes"]
    assert change["behavior"]["before"] == "Enhanced route-return." and change["behavior"]["after"] == "Adds a focus check."
    assert change["tests"] == "route-return Back test" and change["review"]["reason"] == "Reviewed route-notes."
    assert proposal["revision_binding"].startswith("declared")
    files = {p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file()} - {"proposal.json"}
    assert files == set(proposal["files"])
    for name, digest in proposal["files"].items():
        assert sha256((out / name).read_bytes()).hexdigest() == digest
    # The upstream body itself is never copied into candidate package inputs.
    assert "# Notes" not in (out / "candidate/scenarios.json").read_text("utf-8")


def test_regeneration_is_deterministic_and_rollback_restores_the_release(pack, catalog, tmp_path):
    pack.add("route-notes", "# Notes\n", destination="route-return", title="Route notes").review("route-notes")
    root = pack.write()
    refresh(root, catalog, tmp_path / "one")
    refresh(root, catalog, tmp_path / "two")
    one, two = ({p.relative_to(b).as_posix(): p.read_bytes() for p in b.rglob("*") if p.is_file()}
                for b in (tmp_path / "one", tmp_path / "two"))
    assert one == two
    # A maintainer applies the candidate, finds a problem, then restores.
    candidate = json.loads(one["candidate/scenarios.json"])
    assert candidate != catalog and json.loads(one["rollback/scenarios.json"]) == catalog
    # The candidate is a valid starting point for the next refresh.
    assert refresh(root, candidate)["status"] == "skipped"


def test_new_source_needs_review_destination_and_no_duplicate_intent(pack, catalog):
    pack.add("pending-one", "# One\n", destination="route-return")
    pack.add("no-entry", "# Two\n", destination="not-written-yet").review("no-entry")
    pack.add("no-target", "# Three\n").review("no-target")
    pack.add("same-intent", "# Four\n", destination="route-return", task="do RETURN-to-record.",
             baseline="Plain  return-to-record.", variation="Enhanced return-to-record.").review("same-intent")
    result = changes(refresh(pack, catalog))
    assert result["pending-one"]["status"] == "pending"
    assert result["no-entry"]["problems"] == result["no-target"]["problems"] == ["entry-not-written"]
    assert result["same-intent"]["problems"] == ["duplicate-intent"]
    assert result["same-intent"]["same_intent_as"] == "return-to-record"


def test_missing_and_removed_skills_keep_the_accepted_version(pack, catalog, tmp_path):
    pack.drop("focus-flow")
    result = refresh(pack, catalog, tmp_path / "out")
    assert changes(result)["focus-flow"]["kinds"] == ["removed"]
    assert changes(result)["focus-flow"]["status"] == "retained"
    assert load(tmp_path / "out/rollback/scenarios.json") == catalog
    assert not (tmp_path / "out/candidate").exists()


def test_skill_in_the_tree_but_not_in_the_pack_is_incomplete(pack, catalog):
    for name in ("focus-flow", "extra"):
        text = pack.texts.get(skill(name), "# Extra\n")
        pack.manifest.setdefault("tree", []).append({"path": skill(name), "blob": digests(text)["blob"]})
    pack.drop("focus-flow")
    readme = f"- [other](https://github.com/acme/x/blob/main/{skill('elsewhere')})\n- [list](./{skill('list-motion')})\n- [gone](https://github.com/{REPO}/blob/main/{skill('ghost')})\n"
    pack.readme = readme
    pack.manifest["tree"] += [{"path": p, "blob": digests(t)["blob"]} for p, t in
                              ((skill("list-motion"), LIST), ("README.md", readme), ("LICENSE", MIT))]
    result = refresh(pack, catalog)
    assert changes(result)["focus-flow"]["kinds"] == ["missing"] and changes(result)["focus-flow"]["status"] == "retained"
    assert changes(result)[skill("extra")]["status"] == "quarantined"
    assert result["inventory"] == {
        "tree_skills": 3, "readme_skills": 2, "readme_only": [skill("ghost")],
        "tree_only": [skill("extra"), skill("focus-flow")]}


@pytest.mark.parametrize("new_key", [None, "focus-navigation"])
@pytest.mark.parametrize("path", ["skills/focus-navigation/SKILL.md", "skills/Focus-Flow/SKILL.md"])
def test_path_change_keeps_the_immutable_key(pack, catalog, tmp_path, path, new_key):
    pack.move("focus-flow", path, new_key).review(new_key or "focus-flow")
    result = refresh(pack, catalog, tmp_path / "out")
    change = changes(result)["focus-flow"]
    assert change["kinds"] == ["renamed"] and change["status"] == "staged" and change["previous_path"] == skill("focus-flow")
    assert change["alias"] == new_key
    record = load(tmp_path / "out/candidate/scenarios.json")["sources"][0]
    assert (record["key"], record["path"], record["revision"]) == ("focus-flow", path, NEW)
    assert len(result["changes"]) == 2


@pytest.mark.parametrize("reverse", [False, True])
def test_competing_moves_cannot_overwrite_the_same_accepted_key(pack, catalog, tmp_path, reverse):
    pack.drop("focus-flow")
    for name in (["beta", "alpha"] if reverse else ["alpha", "beta"]):
        pack.add(name, FOCUS).review(name)
    result = refresh(pack, catalog, tmp_path / "out")
    assert result["staged"] == []
    claims = [row for row in result["changes"] if row.get("alias")]
    assert len(claims) == 2
    assert all(row["status"] == "quarantined" and "ambiguous-rename" in row["problems"] for row in claims)
    assert not (tmp_path / "out/candidate").exists()


@pytest.mark.parametrize("first", ["rejected", "deferred", "unreviewed", "mismatch", "accepted"])
@pytest.mark.parametrize("reverse", [False, True])
def test_only_eligible_reviews_compete_for_equal_bytes(pack, catalog, first, reverse):
    for key in (["beta", "alpha"] if reverse else ["alpha", "beta"]):
        pack.add(key, "# Shared\n", destination="route-return")
    pack.review("beta")
    if first == "mismatch":
        pack.review("alpha", sha256="0" * 64)
    elif first != "unreviewed":
        pack.review("alpha", first)
    result = refresh(pack, catalog)
    winner = "alpha" if first == "accepted" else "beta"
    assert result["staged"] == [winner]
    rows = changes(result)
    assert rows[winner]["duplicate_of"] is None
    if first in ("rejected", "deferred"):
        assert rows["alpha"]["status"] == first
    elif first == "mismatch":
        assert rows["alpha"]["status"] == "quarantined"
    else:
        other = "beta" if winner == "alpha" else "alpha"
        assert rows[other]["duplicate_of"] == winner


def test_aliases_with_identical_content_are_not_added_twice(pack, catalog):
    pack.add("focus-alias", FOCUS, destination="route-return").review("focus-alias")
    pack.add("fresh", "# Fresh\n", destination="route-return")
    pack.add("fresh-copy", "# Fresh\n", destination="route-return")
    result = changes(refresh(pack, catalog))
    assert (result["focus-alias"]["status"], result["focus-alias"]["duplicate_of"]) == ("duplicate", "focus-flow")
    assert (result["fresh-copy"]["status"], result["fresh-copy"]["duplicate_of"]) == ("duplicate", "fresh")


def test_new_reviewed_key_produces_a_readable_v2_candidate(pack, tmp_path):
    from ux_recast import scenarios

    current = load(Path("skills/explore-interactions/references/scenarios.json"))
    pack.drop("focus-flow").drop("list-motion")
    pack.add("approved-reference", "# New notes\n", destination="route-return").review("approved-reference")
    result = refresh(pack, current, tmp_path / "proposal")
    assert result["staged"] == ["approved-reference"]
    candidate = load(tmp_path / "proposal/candidate/scenarios.json")
    scenarios.validate(candidate)
    assert candidate["ledger"]["references"][0]["destinations"]["approved-reference"] == "route-return"
    assert load(tmp_path / "proposal/rollback/scenarios.json") == current


def test_changed_content_is_diffed_and_adopted_only_when_that_text_was_reviewed(pack, catalog, tmp_path):
    text = FOCUS + "Prefer the heading.\n"
    pack.change("focus-flow", text, FOCUS)
    assert changes(refresh(pack, catalog))["focus-flow"]["status"] == "pending"
    pack.review("focus-flow")
    pack.reviews["focus-flow"]["sha256"] = "0" * 64
    result = changes(refresh(pack, catalog))["focus-flow"]
    assert result["status"] == "quarantined" and result["problems"] == ["review-mismatch"]
    pack.review("focus-flow", "adapted")
    result = refresh(pack, catalog, tmp_path / "out")
    assert changes(result)["focus-flow"]["status"] == "staged"
    assert changes(result)["focus-flow"]["lines"] == {"added": 1, "removed": 0}
    assert "+Prefer the heading." in (tmp_path / "out/diffs/focus-flow.diff").read_text("utf-8")
    assert "Prefer the heading" not in json.dumps(result)
    record = load(tmp_path / "out/candidate/scenarios.json")["sources"][0]
    assert record["sha256"] == digests(text)["sha256"] and record["revision"] == NEW


def test_candidate_never_inherits_observations_from_the_old_revision(pack, catalog, tmp_path):
    old = {"status": "verified", "revision": catalog["revision"], "rendered": "verified",
           "reason": "Previous experiment", "participants": "observed", "surface": "web"}
    catalog["entries"][0]["evidence"] = dict(old)
    pack.change("focus-flow", FOCUS + "Preserve focus.\n", FOCUS).review("focus-flow")
    refresh(pack, catalog, tmp_path / "out")
    candidate = load(tmp_path / "out/candidate/scenarios.json")
    updated = candidate["entries"][0]["evidence"]
    assert updated["revision"] == candidate["revision"] != old["revision"]
    assert updated["status"] == updated["rendered"] == updated["participants"] == "unmeasured"
    assert updated["surface"] == "web" and updated["reason"] != old["reason"]
    assert catalog["entries"][0]["evidence"] == old
    assert load(tmp_path / "out/rollback/scenarios.json") == catalog


def test_repinning_updates_or_drops_every_revision_specific_field(pack, catalog, tmp_path):
    catalog["sources"][0].update(committed="2026-12-24T05:28:11+03:00", utf16_units=1, retrieved="2026-12-01",
                                 attribution=f"Copyright (c) 2026 {HOLDER}", disposition="comparison")
    text = FOCUS + "Emoji \U0001f600\n"
    pack.change("focus-flow", text, FOCUS).review("focus-flow")
    refresh(pack, catalog, tmp_path / "one")
    record = load(tmp_path / "one/candidate/scenarios.json")["sources"][0]
    assert "committed" not in record and record["utf16_units"] == len(text) + 1 and record["retrieved"] == "2026-12-26"
    assert record["attribution"] == f"Copyright (c) 2026 {HOLDER}" and record["disposition"] == "comparison"
    pack.manifest["committed"] = "2026-12-25T00:00:00Z"
    refresh(pack, catalog, tmp_path / "two")
    assert load(tmp_path / "two/candidate/scenarios.json")["sources"][0]["committed"] == "2026-12-25T00:00:00Z"


def test_ordinary_direction_marks_pass_and_overrides_do_not(pack, catalog):
    pack.add("arabic", "# \u200f\u0661 \u061c+\u0668\n", destination="route-return").review("arabic")
    pack.add("disguised", "# a\u202eb\n", destination="route-return").review("disguised")
    result = changes(refresh(pack, catalog))
    assert result["arabic"]["status"] == "staged" and result["disguised"]["problems"] == ["not-plain-text"]


def test_removed_warning_needs_an_explicit_acknowledgement(pack, catalog):
    text = "\n".join(FOCUS.splitlines()[:3]) + "\n"
    pack.change("focus-flow", text, FOCUS).review("focus-flow")
    change = changes(refresh(pack, catalog))["focus-flow"]
    assert change["status"] == "quarantined" and change["problems"] == ["removed-warning"]
    assert change["removed_warning_lines"] == [5]
    pack.review("focus-flow", acknowledge=["removed-warning"])
    assert changes(refresh(pack, catalog))["focus-flow"]["status"] == "staged"


def test_reflowed_warning_is_not_reported_as_removed(pack, catalog):
    pack.change("focus-flow", FOCUS.replace("scans miss", "scans\nmiss"), FOCUS).review("focus-flow")
    assert changes(refresh(pack, catalog))["focus-flow"]["status"] == "staged"


@pytest.mark.parametrize("baseline, problem", [(None, "baseline-missing"), ("# Other\n", "baseline-mismatch")])
def test_change_without_the_accepted_text_cannot_be_adopted(pack, catalog, baseline, problem):
    pack.change("focus-flow", FOCUS + "More.\n", baseline)
    if baseline is None:
        pack.baseline.clear()
    pack.review("focus-flow", acknowledge=[])
    change = changes(refresh(pack, catalog))["focus-flow"]
    assert change["status"] == "quarantined" and change["problems"] == [problem]


@pytest.mark.parametrize("raw, problem", [
    (b"# New", "truncated"), (b"# New text and more than declared\n", "size-mismatch"), (b"# Mew\n", "digest-mismatch")])
def test_damaged_content_is_quarantined_and_the_rest_continues(pack, catalog, tmp_path, raw, problem):
    pack.add("damaged", "# New\n", destination="route-return").review("damaged")
    pack.add("sound", "# Sound\n", destination="route-return", title="Sound").review("sound")
    pack.raw[skill("damaged")] = raw
    result = refresh(pack, catalog, tmp_path / "out")
    assert problem in changes(result)["damaged"]["problems"] and result["staged"] == ["sound"]
    assert [s["key"] for s in load(tmp_path / "out/candidate/scenarios.json")["sources"]] == ["focus-flow", "list-motion", "sound"]


def test_truncated_body_with_matching_declared_digests_still_fails_the_tree(pack, catalog):
    pack.add("cut", "# Cut short\n", destination="route-return").review("cut")
    root = pack.write()
    manifest = load(root / "pack.json")
    next(n for n in manifest["tree"] if n["path"] == skill("cut"))["blob"] = "9" * 40
    (root / "pack.json").write_text(json.dumps(manifest), encoding="utf-8")
    assert changes(refresh(root, catalog))["cut"]["problems"] == ["tree-mismatch"]


def test_missing_body_and_unsafe_text(pack, catalog):
    pack.add("absent", "# A\n", destination="route-return").review("absent")
    pack.add("binary", "# B\x1b[2J\n", destination="route-return").review("binary")
    root = pack.write()
    (root / "files" / skill("absent")).unlink()
    result = changes(refresh(root, catalog))
    assert result["absent"]["problems"] == ["missing"] and result["binary"]["problems"] == ["not-plain-text"]


@pytest.mark.parametrize("text, declared, problem", [
    (MIT + "\nNon-commercial use only.\n", "MIT", "license-unsupported"),
    ("Copyright (c) 2026 X\n\nAll rights reserved.\n", "MIT", "license-unsupported"),
    (MIT, "Apache-2.0", "license-unsupported"),
    (MIT.replace("MIT License", "MIT License. Evaluation only"), "MIT", "license-unsupported"),
    (MIT.replace(HOLDER, "Somebody Else"), "MIT", "notice-changed")])
def test_changed_license_blocks_adoption_but_not_the_accepted_version(pack, catalog, tmp_path, text, declared, problem):
    pack.license = text
    pack.manifest["license"] = {"id": declared, "path": "LICENSE", **digests(text)}
    pack.change("focus-flow", FOCUS + "More.\n", FOCUS).review("focus-flow")
    result = refresh(pack, catalog, tmp_path / "out")
    change = changes(result)["focus-flow"]
    assert change["status"] == "quarantined" and problem in change["problems"] and result["staged"] == []
    assert ("relicensed" in change["kinds"]) == (declared != "MIT")
    assert load(tmp_path / "out/rollback/scenarios.json") == catalog


def test_relicensing_to_a_supported_license_needs_acknowledgement(pack, catalog):
    catalog["sources"][0]["license"] = "Apache-2.0"
    pack.review("focus-flow")
    change = changes(refresh(pack, catalog))["focus-flow"]
    assert change["kinds"] == ["relicensed"] and change["problems"] == ["relicensed"]
    pack.review("focus-flow", acknowledge=["relicensed"])
    assert changes(refresh(pack, catalog))["focus-flow"]["status"] == "staged"


def test_file_level_license_and_local_notices(pack, catalog):
    pack.add("tagged", "---\nname: tagged\nlicense: Proprietary\n---\n# T\n", destination="route-return").review("tagged")
    pack.add("noticed", "# N\n", destination="route-return").review("noticed")
    pack.notices = [("skills/noticed/LICENSE.md", "All rights reserved.\n")]
    result = changes(refresh(pack, catalog))
    assert result["tagged"]["problems"] == result["noticed"]["problems"] == ["license-conflict"]
    pack.notices = [("skills/noticed/NOTICE", "Third-party artwork by X.\n")]
    pack.manifest["notices"] = []
    assert changes(refresh(pack, catalog))["noticed"]["problems"] == ["notice-unverified"]
    del pack.manifest["notices"]
    assert changes(refresh(pack, catalog))["noticed"]["problems"] == ["notice-changed"]


@pytest.mark.parametrize("name", ["license", "readme"])
def test_damaged_license_or_readme_blocks_every_addition(pack, catalog, name):
    path = {"license": "LICENSE", "readme": "README.md"}[name]
    pack.add("extra", "# E\n", destination="route-return").review("extra")
    pack.raw[path] = b"short"
    result = refresh(pack, catalog)
    assert f"{name}-unverified" in changes(result)["extra"]["problems"] and result["staged"] == []


def test_refused_source_and_rejections_keep_their_reasons(pack, catalog, tmp_path):
    pack.add("no", "# No\n", destination="route-return").review("no", "rejected")
    pack.add("later", "# Later\n", destination="route-return").review("later", "deferred")
    pack.add("yes", "# Yes\n", destination="route-return").review("yes")
    result = changes(refresh(pack, catalog))
    assert [result[k]["status"] for k in ("no", "later", "yes")] == ["rejected", "deferred", "staged"]
    assert result["no"]["review"]["reason"] == "Reviewed no."
    pack.manifest["source_review"] = {"status": "refused", "reason": "Rights are unclear."}
    result = refresh(pack, catalog, tmp_path / "out")
    assert result["staged"] == [] and changes(result)["yes"]["problems"] == ["source-refused"]
    assert load(tmp_path / "out/proposal.json")["source_review"]["reason"] == "Rights are unclear."


def test_other_repositories_are_left_alone(pack, catalog):
    other = source("own-example", "# Own\n", url=f"https://github.com/mdn87/ux-recast/blob/{OLD}/own.html", path="own.html")
    catalog["sources"].append(other)
    pack.add("own-example", "# Different\n", destination="route-return").review("own-example")
    result = changes(refresh(pack, catalog))
    assert result["own-example"]["problems"] == ["key-conflict"] and len(result) == 3


BAD_PATHS = ["../x", "/x", "a/../x", "a\\x", "C:/x", "a//x", "a/./x", "", "a\x00", "a/x:stream", "a/con", "a/x.", "a/x "]


@pytest.mark.parametrize("path", BAD_PATHS)
def test_unsafe_paths_reject_the_pack(pack, catalog, tmp_path, path):
    root = pack.write()
    manifest = load(root / "pack.json")
    manifest["files"][0]["path"] = path
    (root / "pack.json").write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValueError):
        refresh(root, catalog, tmp_path / "out")
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("change", [
    {"schema": "x"}, {"repository": "https://evil.test/a"}, {"revision": "main"}, {"retrieved": "today"}, {"tree": []},
    {"files": {}}, {"files": [4]}, {"license": None}, {"reviews": {"ghost": {}}}, {"source_review": {"status": "yes"}},
    {"reviews": {"focus-flow": {"disposition": "accepted", "reason": "", "sha256": "0" * 64}}},
    {"reviews": {"focus-flow": {"disposition": "accepted", "reason": "ok"}}},
    {"reviews": {"focus-flow": {"disposition": "accepted", "reason": "ok", "sha256": "0" * 64, "acknowledge": ["truncated"]}}},
    {"tree": [{"path": "A/x", "blob": "a" * 40}, {"path": "a/x", "blob": "a" * 40}, {"path": "A/x", "blob": "b" * 40}]}])
def test_malformed_manifests_are_refused(pack, catalog, change):
    pack.manifest = change
    with pytest.raises(ValueError):
        refresh(pack, catalog)


def test_case_colliding_or_repeated_files_are_refused(pack, catalog):
    pack.add("one", "# 1\n", path="skills/one/SKILL.md").add("two", "# 2\n", path="skills/ONE/SKILL.md")
    with pytest.raises(ValueError, match="collide"):
        refresh(pack, catalog)


def test_undeclared_files_and_links_are_refused(pack, catalog, tmp_path):
    root = pack.write()
    stray = root / "files/run.js"
    stray.write_text("x")
    with pytest.raises(ValueError, match="undeclared"):
        refresh(root, catalog)
    stray.unlink()
    outside = tmp_path / "outside"
    outside.mkdir()
    link = root / "files/linked"
    if os.name == "nt":
        made = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(outside)], capture_output=True)
        assert made.returncode == 0
    else:
        link.symlink_to(outside, target_is_directory=True)
    with pytest.raises(ValueError, match="link"):
        refresh(root, catalog)


def test_hostile_text_is_handled_in_linear_time(pack, catalog):
    started = time.monotonic()
    pack.readme = "a/" * 120000
    pack.add("spaces", "---\nlicense: MIT" + " " * 200000 + "x\n---\n", destination="route-return")
    assert changes(refresh(pack, catalog))["spaces"]["problems"] == ["license-conflict"]
    assert time.monotonic() - started < 5


def test_size_limits(pack, catalog, monkeypatch):
    root = pack.write()
    monkeypatch.setattr(maintenance, "MAX_PACK_BYTES", 500)
    with pytest.raises(ValueError, match="large"):
        refresh(root, catalog)


def test_destination_is_never_replaced(pack, catalog, tmp_path):
    pack.add("extra", "# E\n", destination="route-return").review("extra")
    root = pack.write()
    out = tmp_path / "proposal"
    out.mkdir()
    with pytest.raises(FileExistsError):
        refresh(root, catalog, out)
    assert list(out.iterdir()) == []
    out.rmdir()
    out.write_text("mine")
    with pytest.raises(FileExistsError):
        refresh(root, catalog, out)
    assert out.read_text() == "mine"
    for inside in (root / "proposal", Path(maintenance.__file__).parent / "proposal"):
        with pytest.raises(ValueError):
            refresh(root, catalog, inside)
        assert not inside.exists()


@pytest.mark.parametrize("step", ["fsync", "rename"])
def test_failure_or_race_during_publication_leaves_everything_as_it_was(pack, catalog, tmp_path, monkeypatch, step):
    pack.add("extra", "# E\n", destination="route-return").review("extra")
    root, before = pack.write(), deepcopy(catalog)
    snapshot = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}

    def fail(*args, **kwargs):
        raise OSError("interrupted")
    monkeypatch.setattr(maintenance.os, step, fail)
    with pytest.raises(OSError):
        refresh(root, catalog, tmp_path / "proposal")
    assert sorted(p.name for p in tmp_path.iterdir()) == ["pack"] and catalog == before
    assert {p: p.read_bytes() for p in root.rglob("*") if p.is_file()} == snapshot
