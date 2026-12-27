"""Validate and search the inert scenario catalog. Keep in sync with match.js."""
from __future__ import annotations

from copy import deepcopy
from datetime import date, datetime
from itertools import product
import re
from unicodedata import normalize


_SURFACES = ["web", "desktop", "mobile", "cli", "tui", "custom"]
_STATE = set("previous event precondition next visible focus announcement side_effect recovery".split())
_ENTRY = set(
    "id title kind families surfaces task baseline variation costs recovery limitations inapplicable "
    "alternatives sources intents exclusions states checks evidence".split()
)
_WORD = re.compile(r"[a-z0-9]+")
_SLUG = re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*")
_TERMS = re.compile(r"[a-z0-9]+(?: [a-z0-9]+)*")
_RUNTIME = "ux-recast/comparison@1"
V1 = "ux-recast/scenarios@1"
V2 = "ux-recast/scenarios@2"
BATU = "batuhankarasakal/Skills"
BATU_NOTICE = "batu-license.txt"


def _require(ok, message):
    if not ok:
        raise ValueError(f"Invalid scenario catalog: {message}")


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _strings(items, *, empty=False, pattern=None):
    return (isinstance(items, list) and (empty or bool(items))
            and all(_text(s) and (not pattern or pattern.fullmatch(s)) for s in items)
            and len(set(items)) == len(items))


def _index(rows, field, count=None):
    _require(isinstance(rows, list) and (count is None or len(rows) == count), field)
    keys = [row[field] for row in rows]
    _require(_strings(keys, empty=field == "key", pattern=_SLUG), f"duplicate or malformed {field}")
    return dict(zip(keys, rows))


def destinations(source):
    value = source["destination"]
    if isinstance(value, str):
        return (value,)
    _require(_strings(value, pattern=_SLUG) and len(value) > 1 and value == sorted(value),
             "shared destinations must be distinct and sorted")
    return tuple(value)


def _references(ledger, entries, sources):
    """The release inventory is reviewed separately from the content it describes."""
    _require(ledger["schema"] == "ux-recast/source-ledger@1"
             and ledger["authored"] == {k: e["kind"] for k, e in entries.items()}, "authored inventory")
    references = {}
    _require(isinstance(ledger["references"], list), "references")
    for group in ledger["references"]:
        repo = group["repository"]
        _require(re.fullmatch(r"[A-Za-z0-9][\w.-]*/[A-Za-z0-9][\w.-]*", repo, re.ASCII)
                 and group["license"] in ("MIT", "Apache-2.0") and _text(group["notice"])
                 and isinstance(group["destinations"], dict) and group["destinations"], "reference scope")
        _require((repo == BATU) == (group["notice"] == BATU_NOTICE)
                 and (repo != BATU or group["license"] == "MIT"), "reference notice")
        if "reviewed_pack" in group:
            pin = group["reviewed_pack"]
            _require(_strings(pin["keys"], pattern=_SLUG)
                     and set(pin["keys"]) <= group["destinations"].keys()
                     and re.fullmatch("[0-9a-f]{40}", pin["revision"])
                     and all(re.fullmatch("[0-9a-f]{64}", pin[field])
                             for field in ("manifest_sha256", "license_sha256")), "reviewed pack")
        for key, destination in group["destinations"].items():
            _require(key not in references and key in sources and sources[key]["destination"] == destination
                     and all(target in entries for target in destinations(sources[key])), "source destination")
            references[key] = group
    _require(references.keys() == sources.keys(), "reference inventory")
    return references


def uses_batu(catalog):
    return catalog["schema"] == V1 or any(
        group["repository"] == BATU for group in catalog["ledger"]["references"])


def _validate_source(source, entry, reference=None):
    key = source["key"]
    if reference is None:
        repo, path, license_id = BATU, f"skills/{key}/SKILL.md", "MIT"
    else:
        repo, path, license_id = reference["repository"], source["path"], reference["license"]
        _require(all(re.fullmatch(r"[A-Za-z0-9_.-]+", part) and not part.endswith(".")
                     and not re.fullmatch(r"(?i:con|prn|aux|nul|com[1-9]|lpt[1-9])", part.split(".")[0])
                     for part in path.split("/")), f"{key} path")
    revision = source["revision"]
    _require(source["path"] == path and re.fullmatch("[0-9a-f]{40}", revision)
             and source["url"] == f"https://github.com/{repo}/blob/{revision}/{path}", key)
    _require(re.fullmatch("[0-9a-f]{40}", source["blob"])
             and re.fullmatch("[0-9a-f]{64}", source["sha256"])
             and type(source["bytes"]) is int and source["bytes"] > 0, f"{key} pin")
    _require(source["license"] == license_id and _text(source["attribution"]) and _text(source["title"]), key)
    retrieved = date.fromisoformat(source["retrieved"])
    if "committed" in source:
        _require(retrieved >= datetime.fromisoformat(source["committed"]).date(), key)
    if reference is None or "readme" in source:
        _require(isinstance(source["readme"], bool), f"{key} README")
    _require(source["family"] in entry["families"] and source["disposition"] == entry["kind"], key)
    if reference is None:
        _require(entry["kind"] == "comparison" or key == entry["id"], key)


def _validate_intent(intent, key):
    _require(set(intent) == {"name", "required", "phrases", "symptoms", "context", "qualifier"}, key)
    groups = intent["required"]
    _require(_text(intent["name"]) and isinstance(groups, list) and len(groups) == 2
             and all(_strings(group, pattern=_WORD) for group in groups)
             and not set(groups[0]).intersection(groups[1]), f"{key} required groups")
    _require(_strings(intent["phrases"], empty=True, pattern=_TERMS)
             and all(len(p.split()) == 2 and all(set(g).intersection(p.split()) for g in groups)
                     for p in intent["phrases"]), f"{key} complete phrases")
    _require(isinstance(intent["context"], list) and len(intent["context"]) <= 2
             and all(_strings(g, pattern=_WORD) for g in intent["context"])
             and all(_strings(intent[k], empty=True, pattern=_WORD) for k in ("symptoms", "qualifier")),
             f"{key} ranking terms")


def _validate_states(rows, key):
    _require(isinstance(rows, list) and rows, f"{key} states")
    edges = {}
    for row in rows:
        _require(set(row) == _STATE and all(_text(v) for v in row.values()), f"{key} state")
        edges.setdefault(row["previous"], []).append(row["next"])
    # The first row defines the starting point. Terminal states need no outgoing edge.
    queue = [rows[0]["previous"]]
    while queue:
        queue.extend(edges.pop(queue.pop(), []))
    _require(not edges, f"{key} unreachable transition")


def _validate_entry(entry, catalog):
    key = entry["id"]
    kind = entry["kind"]
    playable = kind == "comparison"
    _require(kind in {"comparison", "guide", "caution"}, key)
    fields = _ENTRY | ({"runtime", "variants", "fixture"} if playable else set())
    def advice_fields(example):
        if "advice" not in example:
            return set()
        advice = example["advice"]
        _require(playable and catalog["schema"] == V2 and isinstance(advice, dict)
                 and set(advice) == {"why", "skip_when"} and all(_text(v) for v in advice.values()),
                 f"{key} advice")
        return {"advice"}

    fields.update(advice_fields(entry))
    if "exercises" in entry:
        _require(playable and catalog["schema"] == V2, "alternate exercises")
        fields.add("exercises")
        for extra in _index(entry["exercises"], "id").values():
            required = {"id", "title", "task", "baseline", "variation", "costs", "recovery", "limitations"}
            _require(set(extra) == required | {"states", "checks", "intent"} | advice_fields(extra)
                     and all(_text(extra[k]) for k in required) and _strings(extra["checks"])
                     and extra["intent"]["name"] == extra["title"], "exercise metadata")
            _validate_states(extra["states"], extra["id"])
            _validate_intent(extra["intent"], extra["id"])
    if "legacy" in entry:
        fields.add("legacy")
        old = entry["legacy"]
        _require(playable and _text(old["title"]) and _text(old["family"])
                 and old["path"] == f"skills/explore-interactions/assets/toolkit/{key}.html", key)
    _require(set(entry) == fields, f"{key} fields")
    for field in ("title", "task", "baseline", "variation", "costs", "recovery", "limitations", "inapplicable"):
        _require(_text(entry[field]), f"{key} {field}")
    for field in ("families", "surfaces"):
        _require(_strings(entry[field]) and set(entry[field]) <= set(catalog[field]), f"{key} {field}")
    _require("web" in entry["surfaces"] and set(entry["alternatives"]) == set(entry["surfaces"]) - {"web"}
             and all(_text(v) for v in entry["alternatives"].values()), f"{key} alternatives")
    mapped = [s["key"] for s in catalog["sources"] if key in destinations(s)]
    _require(_strings(entry["sources"], empty=catalog["schema"] == V2 or "legacy" in entry)
             and set(mapped) == set(entry["sources"]), f"{key} sources")
    _require(_strings(entry["checks"]), key)
    _validate_states(entry["states"], key)
    _require(_strings(entry["exclusions"], empty=True, pattern=_TERMS)
             and isinstance(entry["intents"], list) and bool(entry["intents"]) == (kind != "caution"), key)
    for intent in entry["intents"]:
        _validate_intent(intent, key)
    evidence = entry["evidence"]
    _require(evidence["status"] == "unmeasured" and _text(evidence["reason"])
             and evidence["surface"] == "web" and evidence["revision"] == catalog["revision"]
             and all(evidence[k] == "unmeasured" for k in ("implementation", "rendered", "participants", "estimates"))
             and evidence["check_ids"] == [f"{key}-{i+1}" for i in range(len(entry["checks"]))], f"{key} evidence")
    if playable:
        variants = ["plain", "enhanced"]
        _require(entry["runtime"] == _RUNTIME and entry["fixture"] == evidence["fixture"] == key
                 and entry["variants"] == [{"id": key, "variant": v} for v in variants]
                 and evidence["variants"] == variants, f"{key} runtime")
    else:
        _require(set(evidence) == set("status reason revision surface check_ids implementation rendered "
                                      "participants estimates".split()), f"{key} written evidence")


def _tokens(text, spec):
    # Only the English lexicon has case pairs. Retain other letters as part of
    # their word so that e.g. a mixed-script prefix cannot create a partial hit.
    lower = spec["lowercase"]
    return ["".join(lower.get(c, c) for c in word)
            for word in re.findall(r"[^\W_]+", normalize("NFKC", text))]


def _direct(catalog):
    names = {}
    for entry in catalog["entries"]:
        terms = [entry["id"], entry["title"]]
        if "legacy" in entry:
            terms.append(entry["legacy"]["title"])
        for term in terms:
            name = " ".join(_tokens(term, catalog["matching"]))
            ids = (entry["id"],)
            _require(name and names.setdefault(name, ids) == ids, "ambiguous lookup")
    for source in catalog["sources"]:
        name = " ".join(_tokens(source["key"], catalog["matching"]))
        ids = destinations(source)
        _require(name and names.setdefault(name, ids) == ids, "ambiguous source lookup")
    for old in catalog["redirects"]:
        target = old
        seen = set()
        while target in catalog["redirects"]:
            _require(target not in seen, "redirect cycle")
            seen.add(target)
            target = catalog["redirects"][target]
        _require((target,) in names.values() and old.replace("-", " ") not in names, "invalid redirect")
        names[old.replace("-", " ")] = (target,)
    return names


def validate(catalog):
    """Check the release structure and links. Bundle verification checks actual file bytes."""
    try:
        legacy = catalog["schema"] == V1
        _require(catalog["schema"] in (V1, V2) and
                 re.fullmatch(r"[1-9][0-9]*", catalog["revision"]), "version")
        _require(_strings(catalog["families"]) and (not legacy or len(catalog["families"]) == 8)
                 and catalog["surfaces"] == _SURFACES, "filters")
        entries = _index(catalog["entries"], "id", 32 if legacy else None)
        sources = _index(catalog["sources"], "key", 32 if legacy else None)
        references = {} if legacy else _references(catalog["ledger"], entries, sources)
        provenance = catalog["provenance"]
        _require(provenance["license"] == "Apache-2.0" and _text(provenance["attribution"]), "provenance")
        if legacy or any("legacy" in e for e in entries.values()):
            _require(re.fullmatch("[0-9a-f]{40}", provenance["legacy_revision"]), "legacy provenance")
        if uses_batu(catalog):
            _require(re.fullmatch("[0-9a-f]{64}", provenance["license_pin"]["sha256"]), "license pin")
        for key, source in sources.items():
            targets = destinations(source)
            _require(not legacy or len(targets) == 1, "v1 has one destination per source")
            for target in targets:
                _validate_source(source, entries[target], references.get(key))
        for entry in entries.values():
            _validate_entry(entry, catalog)
        if legacy:
            _require([sum(e["kind"] == kind for e in entries.values())
                      for kind in ("comparison", "guide", "caution")] == [26, 4, 2]
                     and len({s["destination"] for s in sources.values()}) == 27
                     and sum("legacy" in e for e in entries.values()) == 10, "inventory")
        spec = catalog["matching"]
        _require(spec["revision"] == "1"
                 and spec["scoring"] == {"exact": 11, "phrase": 5, "assembled": 4, "symptom": 3,
                                         "context": 1, "minimum": 5, "limit": 5}
                 and all(type(v) is int for v in spec["scoring"].values())
                 and spec["lowercase"] == {chr(i): chr(i + 32) for i in range(65, 91)}
                 and _strings(spec["stopwords"], pattern=_WORD)
                 and _strings(spec["negations"], pattern=_WORD)
                 and _strings(spec["conflicts"], pattern=_TERMS)
                 and spec["aliases"] and all(_TERMS.fullmatch(k) and _WORD.fullmatch(v)
                                             for k, v in spec["aliases"].items()), "matching")
        _require(isinstance(catalog["redirects"], dict)
                 and all(_SLUG.fullmatch(k) for k in catalog["redirects"]), "redirects")
        _direct(catalog)
    except (KeyError, TypeError, AttributeError, IndexError) as error:
        raise ValueError("Malformed scenario catalog") from error


def _concepts(tokens, spec):
    aliases = spec["aliases"]
    longest = max(len(k.split()) for k in aliases)
    words = []
    i = 0
    while i < len(tokens):
        for size in range(min(longest, len(tokens) - i), 0, -1):
            phrase = " ".join(tokens[i:i + size])
            if phrase in aliases or size == 1:
                word = aliases.get(phrase, phrase)
                if word not in spec["stopwords"]:
                    words.append(word)
                i += size
                break
    return words


def _contains(words, phrases):
    padded = " " + " ".join(words) + " "
    return any(f" {p} " in padded for p in phrases)


def _rank(intent, words, present, scoring):
    """Try distinct object/action pairs so synonyms cannot hide a stronger match."""
    if intent["qualifier"] and present.isdisjoint(intent["qualifier"]):
        return 0, ""
    groups = [[w for w in group if w in present] for group in intent["required"]]
    best = (0, "")
    for obj, action in product(*groups):
        if obj == action:
            continue
        pair = {obj, action}
        complete = any(set(p.split()) == pair and _contains(words, [p]) for p in intent["phrases"])
        score = scoring["phrase" if complete else "assembled"]
        detail = [obj, action]
        unused = present - pair
        for index, group in enumerate([intent["symptoms"], *intent["context"][:2]]):
            term = next((w for w in group if w in unused), None)
            if term:
                detail.append(term)
                unused.remove(term)
                score += scoring["context" if index else "symptom"]
        if score > best[0]:
            best = score, f'{intent["name"]} ({", ".join(detail)}).'
    return best


def search(catalog, query, *, surface="web", family=None, ids=None):
    """Rank within the selected view of a trusted catalog, without retaining the query."""
    spec = catalog["matching"]
    scoring = spec["scoring"]
    tokens = _tokens(query, spec)
    direct = _direct(catalog).get(" ".join(tokens))
    words = _concepts(tokens, spec)
    conflict = _contains(tokens, spec["conflicts"]) or _contains(words, spec["conflicts"])
    present = {w for i, w in enumerate(words) if not i or words[i-1] not in spec["negations"]}
    allowed = None if ids is None else set(ids)
    matches = []
    hints = []
    skipped = f"Execution skipped on {surface}. Comparisons run on the web only." if surface != "web" else ""
    for entry in catalog["entries"]:
        key = entry["id"]
        if (allowed is not None and key not in allowed) or surface not in entry["surfaces"]:
            continue
        families = [*entry["families"], entry.get("legacy", {}).get("family", "")]
        if family and family.lower() not in (f.lower() for f in families):
            continue
        if direct:
            if key not in direct:
                continue
            score, intent, reason = scoring["exact"], entry["title"], "Exact catalog lookup."
        else:
            if conflict or entry["kind"] == "caution" or _contains(words, entry["exclusions"]):
                continue
            score = 0
            for rule in entry["intents"] + [e["intent"] for e in entry.get("exercises", [])]:
                if any(not present.isdisjoint(group) for group in rule["required"]):
                    hints.extend(entry["families"])
                points, why = _rank(rule, words, present, scoring)
                if points > score:
                    score, intent, reason = points, rule["name"], why
            if score < scoring["minimum"]:
                continue
        execution = "available" if not skipped and entry["kind"] == "comparison" else "skipped"
        matches.append({**deepcopy(entry), "score": score, "intent": intent,
                        "reason": reason + (" " + skipped if skipped else ""), "execution": execution})
    matches.sort(key=lambda item: (-item["score"], item["id"]))
    if matches:
        reason = "Matched local scenarios."
        hints = []
    elif direct:
        reason = "This entry is outside the selected view. Clear filters or browse another surface."
    elif conflict:
        reason = "The query describes a different domain. Describe a UI task or browse a family."
    elif present == {"focus"}:
        reason = "For focus, name a menu trigger, list row or route and what went wrong."
        hints = ["Continuity", "Layout"]
    elif hints:
        reason = "Add the control, action and a symptom, or browse a related family."
    else:
        unknown = next(iter(words), None)
        reason = (f'No local task recognized for “{unknown}”.' if unknown else "No task terms found.")
        reason += " Clear filters, browse a family or record a gap."
    return {"matches": matches if direct else matches[:scoring["limit"]], "total": len(matches),
            "families": list(dict.fromkeys(hints))[:2],
            "reason": reason + (" " + skipped if skipped else "")}
