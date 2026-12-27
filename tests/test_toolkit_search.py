"""Frozen scenario@1 corpus for both the Python and offline gallery matchers."""
from collections import Counter
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import subprocess

import pytest

from ux_recast import scenarios


SKILL = Path(__file__).resolve().parents[1] / "skills/explore-interactions"
JS = SKILL / "assets/comparisons/match.js"


def reference(name):
    return json.loads((SKILL / f"references/{name}.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def catalog():
    return reference("scenarios")


PRIMARY = [
    ("people keep tapping Export twice", "button-to-progress", 7),
    ("export twice", "button-to-progress", 11),
    ("layout jump while loading", "skeleton-handoff", None),
    ("menu trigger focus return", "origin-aware-menu", None),
    ("tap pill glide", "tab-pill-glide", None),
    ("save favorite", "liquid-heart", 5),
    ("keyboard focus returns to same row after insertion", "return-to-record", 8),
    ("restore reading position after navigating back", "route-return", None),
    ("cursor-craft", "cursor-craft", None),
]
NEGATIVE = [
    "filter coffee beans", "camera focus lens calibration", "export tariff policy",
    "zzyzx", "the and to", "focus", "", "pointer replacement", "glass effects",
    "tapping twice", "Export", "people tapping Export", "menu focus return",
    "coffee beans layout jump loading", "camera focus row return insertion",
    "export tariff tap twice", "not tapping Export twice", "retapping Export twice",
    "trigger focus return", "menu trigger", "save", "favorite", "focus focus focus",
]
# Held apart from the primary examples. Each row covers one authored intent.
PARAPHRASES = [
    ("canvas-navigation", "show which tasks block dependencies", "garden gate open"),
    ("inline-preview", "reverse preview mid animation", "cinema evening trailers"),
    ("tree-navigation", "select a range in a tree", "plant a tree"),
    ("responsive-board", "reorder board after resize", "buy a wooden board"),
    ("linked-queue-range", "filter queue jobs by waiting minutes", "queue music downloads"),
    ("specimen-inspection", "which corner was cut away", "zoom a product photo"),
    ("return-to-record", "list loses focus on return", "return to vinyl records"),
    ("return-to-record", "new rows shift my scroll anchor", "insert rows in a garden"),
    ("origin-aware-menu", "dropdown closes on the wrong trigger", "restaurant menu prices"),
    ("origin-aware-menu", "pointer crosses flyout diagonally", "airline flyout schedule"),
    ("route-return", "page scroll lost when I go back", "back pain after traveling"),
    ("breadcrumb-collapse", "expand hidden breadcrumb links", "bread crumbs for stuffing"),
    ("button-to-progress", "users click submit repeatedly", "export customs duty"),
    ("skeleton-handoff", "cards shift when data loads", "loading cargo on a ship"),
    ("recover-notice", "restore archived item after toast disappears", "burnt breakfast toast"),
    ("liquid-heart", "bookmark a favourite", "favorite cardiac exercise"),
    ("data-table", "sort table with equal prices", "sort dining table cutlery"),
    ("data-table", "show exact amounts in different currencies", "amount of rainfall"),
    ("data-table", "price digits move during updates", "stock price prediction"),
    ("date-range", "reject reversed dates in a range", "date palm harvest"),
    ("series-change", "chart changes scale with gaps", "music chart rankings"),
    ("request-fit", "long label clips on narrow screen", "shipping label printer"),
    ("inline-preview", "dismiss floating image preview", "cinema preview tickets"),
    ("split-view", "resize panes with keyboard", "resize window panes for glazing"),
    ("velocity-tilt", "cancel a swipe in a gallery", "drag racing speed"),
    ("draft-commands", "undo command without losing draft", "draft military orders"),
    ("canvas-navigation", "zoom to selected canvas object", "oil on canvas"),
    ("selection-align", "select several shapes by rectangle", "select theater seats"),
    ("selection-align", "snap objects to nearby edges", "snap a wildlife photo"),
    ("live-reading", "pause scrolling during streaming text", "stream water quality"),
    ("media-seek", "seek video with keyboard", "seek legal advice"),
    ("show-consequence", "illustrate replacing a sheet on import", "import cotton sheets"),
    ("ux-writing", "explain unknown delivery status", "package delivery tracking number"),
    ("ui-casing", "inconsistent capitalization of product labels", "market capitalization"),
    ("dimensional-icons", "distinguish similar navigation icons", "religious icons"),
    ("blended-strokes", "borders disappear in forced colors", "cross national borders"),
    ("toggle-squash", "setting reverts after failed save", "light switch wiring"),
    ("hold-to-confirm", "avoid accidental archive action", "archive historical photos"),
    ("tab-pill-glide", "indicator follows selected tab", "pay my bar tab"),
    ("search-expand", "clear hidden search filter", "filter coffee beans"),
    ("magnetic-button", "button responds to pointer proximity", "magnetic shirt button"),
]


@pytest.mark.parametrize("query,expected,score", PRIMARY)
def test_acceptance(catalog, query, expected, score):
    result = scenarios.search(catalog, query)
    top = result["matches"][0]
    assert top["id"] == expected
    if score is not None:
        assert top["score"] == score
    assert top["intent"] and top["reason"] and top["limitations"]
    if expected in ("return-to-record", "route-return"):
        assert {row["id"] for row in result["matches"]} == {expected}


@pytest.mark.parametrize("expected,query,wrong", PARAPHRASES)
def test_paraphrases(catalog, expected, query, wrong):
    assert scenarios.search(catalog, query)["matches"][0]["id"] == expected
    assert not scenarios.search(catalog, wrong)["matches"]


@pytest.mark.parametrize("query", NEGATIVE)
def test_abstentions(catalog, query):
    result = scenarios.search(catalog, query)
    assert result["matches"] == [] and result["total"] == 0
    assert result["reason"] and len(result["families"]) <= 2
    assert not result.get("near_misses")


TIE = "save favorite resize panes sort table zoom canvas clear search select shapes seek video"


def test_order_scope_and_explanations(catalog):
    result = scenarios.search(catalog, TIE)
    assert result["total"] == 7
    assert [m["id"] for m in result["matches"]] == [
        "canvas-navigation", "data-table", "liquid-heart", "media-seek", "search-expand"
    ]
    assert all(m["score"] == 5 for m in result["matches"])
    assert scenarios.search(catalog, TIE, ids=iter(()))["matches"] == []
    assert scenarios.search(catalog, TIE, family="DATA")["total"] == 1
    assert not scenarios.search(catalog, "liquid-glass", family="Data")["matches"]
    assert scenarios.search(catalog, "sort table show exact amounts")["total"] == 1
    assert scenarios.search(catalog, "focus")["families"]
    assert "focus" in scenarios.search(catalog, "focus")["reason"].lower()
    assert "zzyzx" in scenarios.search(catalog, "zzyzx")["reason"]
    assert not scenarios.search(catalog, "camera focus")["families"]
    for surface in ["desktop", "mobile", "tui", "cli", "custom"]:
        transfer = scenarios.search(catalog, "button-to-progress", surface=surface)
        assert transfer["matches"][0]["execution"] == "skipped" and surface in transfer["reason"]
    assert not scenarios.search(catalog, "magnetic-button", surface="cli")["matches"]
    assert scenarios.search(catalog, "ＴＡＰＰＩＮＧ...Export—TWICE")["matches"][0]["score"] == 7
    assert scenarios.search(catalog, "keyboard focus RETURNS to row after insertion")["matches"][0]["score"] == 8


def test_inventory_and_direct_lookup(catalog):
    assert scenarios.validate(catalog) is None
    sources, entries = catalog["sources"], catalog["entries"]
    assert len(sources) == 32 and len(entries) == 36
    # Freeze the independently checked 2026-12-26 source ledger, including the
    # per-file Git and SHA-256 pins, README membership and reviewed destinations.
    ledger = json.dumps(sources, sort_keys=True, separators=(",", ":")).encode()
    assert hashlib.sha256(ledger).hexdigest() == "087763ae2bf08cca3fd8bb1cb25c085322ec6cc2ccec654c6aa0c59257fb32e5"
    assert {s["key"] for s in sources if not s["readme"]} == {"icon-morphs", "breadcrumb-trails"}
    assert len({s["destination"] for s in sources}) == 27
    assert Counter(e["kind"] for e in entries) == {"comparison": 30, "guide": 4, "caution": 2}
    assert {(e["id"], i["name"]) for e in entries
            for i in e["intents"] + [a["intent"] for a in e.get("exercises", [])]} == {
        (key, scenarios.search(catalog, query)["matches"][0]["intent"])
        for key, query, _ in PARAPHRASES
    }
    for source in sources:
        assert scenarios.search(catalog, source["key"])["matches"][0]["id"] == source["destination"]
    for e in entries:
        for term in [e["id"], e["title"]]:
            matches = scenarios.search(catalog, term.upper())["matches"]
            assert len(matches) == 1 and matches[0]["id"] == e["id"]
            assert matches[0]["evidence"]["status"] == "unmeasured"
            assert "source" not in matches[0]
    old = reference("toolkit")["patterns"]
    assert len(old) == 10
    for pattern in old:
        found = scenarios.search(catalog, pattern["name"], family=pattern["family"])
        assert found["matches"][0]["id"] == pattern["id"]


def test_alias_chain_and_independent_scores(catalog):
    candidate = deepcopy(catalog)
    candidate["redirects"] = {"old-save": "older-save", "older-save": "liquid-heart"}
    scenarios.validate(candidate)
    result = scenarios.search(candidate, "Old Save")
    assert result["matches"][0]["id"] == "liquid-heart"
    result["matches"][0]["states"].clear()
    scenarios.validate(candidate)
    # A context term cannot also be the required object. Repetition, overlapping
    # symptom/context words and multiple aliases do not add extra points.
    for query, score in [
        ("zoom object", None),
        ("illustrate sheet", None),
        ("replace sheet illustrate", 8),
        ("click export twice twice repeatedly button keyboard", 9),
        ("press download multiple times", 7),
        ("return menu trigger", 5),
    ]:
        hits = scenarios.search(candidate, query)["matches"]
        assert (hits[0]["score"] if hits else None) == score


@pytest.mark.parametrize("change", [
    lambda c: c.update(schema="future"),
    lambda c: c["entries"].append(c["entries"][0]),
    lambda c: c.update(redirects={"old": "older", "older": "old"}),
    lambda c: c.update(redirects={"old": "missing"}),
    lambda c: c.update(redirects={"liquid-heart": "liquid-glass"}),
    lambda c: c["matching"]["scoring"].update(minimum=0),
    lambda c: c["provenance"].update(license="unknown"),
    lambda c: c["sources"][0].update(license="unknown"),
    lambda c: c["sources"][0].update(sha256=""),
    lambda c: c["sources"][0].update(bytes=True),
    lambda c: c["sources"][0].update(path="../SKILL.md"),
    lambda c: c["sources"][0].update(destination="no-such-id"),
    lambda c: c["entries"][0]["states"][0].pop("focus"),
    lambda c: c["entries"][0]["states"][1].update(previous="unreachable"),
    lambda c: c["entries"][0].update(states=[]),
    lambda c: c["entries"][0].update(checks=[""]),
    lambda c: c["entries"][0].update(variants=["plain", "../bad"]),
    lambda c: c["entries"][0].update(fixture="other"),
    lambda c: c["entries"][0].update(sources=["unknown"]),
    lambda c: c["entries"][0].update(intents=[]),
    lambda c: next(e for e in c["entries"] if e["kind"] == "guide").update(asset="demo"),
    lambda c: next(e for e in c["entries"] if e["kind"] == "caution").update(variants=[]),
])
def test_reject_broken_catalog(catalog, change):
    candidate = deepcopy(catalog)
    change(candidate)
    with pytest.raises(ValueError):
        scenarios.validate(candidate)


def test_gallery_script_matches_python(catalog):
    catalog = {**catalog, "redirects": {"old-save": "older-save", "older-save": "liquid-heart"}}
    old = [p["id"] for p in reference("toolkit")["patterns"]]
    queries = [q for q, *_ in PRIMARY] + NEGATIVE + [TIE, "ＴＡＰＰＩＮＧ…Export—TWICE", "İfocus"]
    queries += [q for _, positive, negative in PARAPHRASES for q in (positive, negative)]
    queries += [s["key"] for s in catalog["sources"]] + [e["title"] for e in catalog["entries"]]
    queries += ["Old Save", "zoom object", "illustrate sheet", "replace sheet illustrate",
                "press download multiple times", "click export twice twice repeatedly button keyboard",
                "return menu trigger", "constructor", "toString", "focus_ＲＥＴＵＲＮ menu trigger"]
    cases = [(q, options) for q in queries for options in ({}, {"ids": old})]
    cases += [(TIE, {"family": "data"}), (TIE, {"ids": []}), ("cursor-craft", {"surface": "cli"})]
    cases += [("save favorite", {"surface": s}) for s in ("mobile", "cli", "tui", "desktop", "custom")]
    script = """
    const fs = require('node:fs');
    const {catalog, cases} = JSON.parse(fs.readFileSync(0, 'utf8'));
    global.window = {};
    require(process.argv[1]);
    process.stdout.write(JSON.stringify(cases.map(([q, opts]) => window.scenarioSearch(catalog, q, opts))));
    """
    result = subprocess.run(
        ["node", "-e", script, str(JS)], capture_output=True, text=True, encoding="utf-8",
        input=json.dumps({"catalog": catalog, "cases": cases}), timeout=20, check=True,
    )
    for (query, options), actual in zip(cases, json.loads(result.stdout), strict=True):
        assert scenarios.search(catalog, query, **options) == actual, (query, options)
