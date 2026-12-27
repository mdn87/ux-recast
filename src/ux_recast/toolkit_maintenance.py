"""Maintain the scenario library: gaps, unreviewed leads, refresh proposals, discovery.

``add_commands(subparsers)`` registers four commands and ``run(args, catalog)``
returns a JSON-ready dict. ``ValueError`` and ``OSError`` mean exit code 2. Every
command previews unless ``--out`` names a new path, never replaces a file, and
never changes the catalog it was given. Only ``discover`` can use the network, only
through the removable ``providers.deft`` module, and only with ``--enable`` plus the
code from a preview made within the last five minutes.

Every result has ``schema`` (``ux-recast/maintenance@1``), ``command``, ``status``,
``catalog_revision``, ``warnings`` and ``saved``. ``status`` is ``ok``, ``preview``,
``skipped`` or ``unavailable``, and the last three carry a ``reason``.

Gap, ``ux-recast/gap@1``::

    {"schema", "topic", "surface", "catalog_revision", "notes"?}

``topic`` is a key of ``TOPICS`` or ``other``. Notes stay in the file. No other
command reads a gap.

Leads, ``ux-recast/leads@1``, for both the input and the output of an import::

    {"schema", "review": "unreviewed", "leads": [
      {"name", "url", "query", "retrieved": "YYYY-MM-DDTHH:MM:SSZ" | null, "source_changed"?: true}]}

``url`` is a canonical ``https://usedeft.dev/skills/...`` link and ``query`` is a
query from ``TOPICS``. Other fields are ignored. An import accepts 50 leads. A saved
lookup holds at most five leads and 800 bytes of name, link, query and time text.

Source pack, ``ux-recast/source-pack@1``, a directory prepared by a separate source
review::

    pack.json
    files/<repository path>      complete upstream files, never executed
    baseline/<accepted path>     the accepted text of each changed file

    pack.json = {"schema", "repository": "owner/name", "revision": 40 hex, "retrieved",
      "committed"?: commit time copied into the new pins,
      "source_review": {"status": "reviewed" | "refused", "reason"},
      "license": PIN + {"id"}, "readme": PIN, "notices"?: [PIN],
      "tree": [{"path", "blob"}],                      every file at that revision
      "files": [PIN + {"key", "title"?, "destination"?, "task"?, "baseline"?, "variation"?}],
      "reviews": {key: {"disposition": "accepted" | "adapted" | "deferred" | "rejected", "reason",
                        "sha256": the reviewed text, "acknowledge"?: [...],
                        "behavior"?, "tests"?, "migration"?}}}
    PIN = {"path", "blob", "sha256", "bytes"}

``acknowledge`` can accept ``removed-warning``, ``notice-changed`` and ``relicensed``.
No other problem can be waived. Only MIT text is recognized as reusable.

Proposal, ``ux-recast/refresh-proposal@1``, a new directory::

    proposal.json                changes, reasons, problems, next steps, file digests
    candidate/scenarios.json     only when a reviewed change was staged
    rollback/scenarios.json      the catalog this run started from
    diffs/<key>.diff             accepted text against the new text
    upstream-license.txt         the verified license that covers those diffs

The pack declares which revision its tree belongs to. Blobs are checked against that
tree, but the tree is not proven against the commit.
"""
from __future__ import annotations

from collections import Counter
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from difflib import unified_diff
from hashlib import sha1, sha256
import json
import os
from pathlib import Path
import re
import shutil
import stat
import tempfile
import unicodedata
from urllib.parse import quote

from ux_recast import scenarios

ENDPOINT = "https://usedeft.dev/mcp"
SURFACES = ("web", "desktop", "mobile", "cli", "tui", "custom")
# The reviewed public vocabulary: topic key -> exact query, related local entries.
TOPICS = {
    "action-progress": ("button progress feedback", ("button-to-progress",)),
    "breadcrumbs": ("breadcrumb navigation", ("breadcrumb-collapse",)),
    "chart-update": ("chart data transition", ("series-change",)),
    "consequence-art": ("line illustration", ("show-consequence",)),
    "data-table": ("sortable data table", ("data-table",)),
    "date-range": ("date range input", ("date-range",)),
    "drag-alternative": ("accessible drag alternative", ("velocity-tilt",)),
    "list-return": ("keyboard focus list", ("return-to-record",)),
    "live-text": ("streaming text reading", ("live-reading",)),
    "loading-handoff": ("skeleton loading layout", ("skeleton-handoff",)),
    "media-timeline": ("media player timeline", ("media-seek",)),
    "menu-origin": ("menu trigger focus", ("origin-aware-menu",)),
    "multi-select": ("marquee multi select", ("selection-align",)),
    "responsive-form": ("responsive form layout", ("request-fit",)),
    "route-return": ("page transition focus", ("route-return",)),
    "split-view": ("resizable panels keyboard", ("split-view",)),
    "undo-notice": ("toast notification undo", ("recover-notice",)),
}
QUERIES = frozenset(query for query, _ in TOPICS.values())

CONFIRM_SECONDS = 300
STALE_AFTER = timedelta(days=30)
MAX_NOTES = 2000
MAX_LEADS = 50
MAX_LEAD_FILE = 256 * 1024
MAX_LEAD_TEXT = 800
MAX_MANIFEST = 2 * 1024 * 1024
MAX_FILE = 256 * 1024
MAX_PACK_BYTES = 16 * 1024 * 1024
MAX_PACK_FILES = 2000
MAX_TREE = 20000

LEAD_FIELDS = ("name", "url", "query", "retrieved")
LEAD_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9 ._&+'-]{0,63}")
_SEGMENT = r"[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*"
LEAD_URL = re.compile(rf"https://usedeft\.dev/skills(?:/{_SEGMENT}){{2,4}}")
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
REPOSITORY = re.compile(r"[A-Za-z0-9-]+/[A-Za-z0-9._-]+")
SOURCE_URL = re.compile(r"https://github\.com/([^/]+/[^/]+)/blob/")
UTC = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z")
RESERVED = re.compile(r"(?:con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\..*)?", re.I)
LEGAL_NAME = re.compile(r"(licen[cs]e|copying|notice)(?:[.-].*)?", re.I)
QUALIFIER = re.compile(r"\b(warning|caution|important|limitation|never|avoid|do not|don['’]t|must not|cannot|only (?:if|when))\b", re.I)
# SHA-256 of the MIT permission and warranty text with whitespace collapsed.
MIT_BODY = "fe2a9817987f862eaced948f0468c7f51d2fedfc48c5c505b246a49a3870e9a5"
DISPOSITIONS = ("accepted", "adapted", "deferred", "rejected")
WAIVABLE = frozenset({"removed-warning", "notice-changed", "relicensed"})


# --- shared checks ---------------------------------------------------------------

def parse_json(raw, what):
    """Parse strict UTF-8 JSON. Repeated keys, NaN and extreme nesting are errors."""
    def unique(pairs):
        result = dict(pairs)
        if len(result) != len(pairs):
            raise ValueError("repeated key")
        return result

    def constant(name):
        raise ValueError(f"unsupported number {name}")
    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=unique, parse_constant=constant)
    except (ValueError, RecursionError) as error:
        raise ValueError(f"{what} is not valid JSON ({type(error).__name__})") from None


def _dump(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def _printable(text, allowed="\n\t"):
    return all(c in allowed or unicodedata.category(c) not in ("Cc", "Cf", "Cs", "Zl", "Zp") for c in text)


def _text(value, what, limit=1000):
    if not isinstance(value, str) or not value.strip() or len(value) > limit or not _printable(value):
        raise ValueError(f"{what} must be plain text of 1 to {limit} characters")
    return value


def _time(value, what):
    try:
        if isinstance(value, str) and UTC.fullmatch(value):
            return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError:
        pass
    raise ValueError(f"{what} must be a UTC time such as 2026-12-26T17:00:00Z")


def _is_link(path):
    info = os.lstat(path)
    return stat.S_ISLNK(info.st_mode) or getattr(info, "st_reparse_tag", 0) in (
        getattr(stat, "IO_REPARSE_TAG_SYMLINK", -1), getattr(stat, "IO_REPARSE_TAG_MOUNT_POINT", -1))


def _read(path, limit, what):
    with open(path, "rb") as handle:
        raw = handle.read(limit + 1)
    if len(raw) > limit:
        raise ValueError(f"{what} is too large (limit {limit} bytes)")
    return raw


# --- publishing new files ----------------------------------------------------------

def _new_path(out, *, outside=()):
    """Check a destination before doing any work. Publication checks it again."""
    out = Path(out)
    if not out.name or ":" in out.name:
        raise ValueError(f"unsafe output name: {out}")
    parent = out.parent.resolve(strict=True)
    for root in (Path(__file__).resolve().parent, *outside):
        if parent.is_relative_to(root):
            raise ValueError(f"output cannot be inside {root}")
    target = parent / out.name
    if os.path.lexists(target):
        raise FileExistsError(f"output already exists: {out}")
    return target


def _write_new(path, raw):
    with open(path, "xb") as handle:
        try:
            handle.write(raw)
            handle.flush()
            os.fsync(handle.fileno())
        except BaseException:
            handle.close()
            os.unlink(path)
            raise


def _publish_directory(target, files):
    """Stage beside ``target``, then rename. An existing path is never replaced."""
    stage = Path(tempfile.mkdtemp(prefix=".ux-recast-", dir=target.parent))
    try:
        for name, raw in files.items():
            path = stage / name
            path.parent.mkdir(parents=True, exist_ok=True)
            _write_new(path, raw)
        if os.name == "nt":
            os.rename(stage, target)  # fails if the target exists
        else:
            # POSIX rename replaces an empty directory, so claim that directory first.
            os.mkdir(target)
            try:
                os.rename(stage, target)
            except BaseException:
                os.rmdir(target)
                raise
    except BaseException:
        shutil.rmtree(stage, ignore_errors=True)
        raise


# --- gaps and leads ------------------------------------------------------------------

def _gap(args, catalog, result):
    gap = {"schema": "ux-recast/gap@1", "topic": args.topic, "surface": args.surface,
           "catalog_revision": catalog["revision"]}
    result["gap"] = dict(gap)
    result["notes_included"] = args.notes is not None
    if args.notes is not None:
        gap["notes"] = _text(args.notes, "notes", MAX_NOTES)
    if args.out is None:
        return {**result, "status": "preview", "reason": "no --out was given"}
    _write_new(_new_path(args.out), _dump(gap))
    return {**result, "saved": str(args.out)}


def _source_repository(source):
    match = SOURCE_URL.match(source.get("url") or "")
    return match[1].casefold() if match else None


def _known_source(url, catalog):
    """The accepted source with the same owner and skill name, if there is one."""
    parts = url.casefold().split("/")[4:]
    for source in catalog["sources"]:
        repository = _source_repository(source)
        if repository and repository.split("/")[0] == parts[0] and source["key"] == parts[-1]:
            return source["key"]
    return None


def _lead(record, now):
    """Validate one lead and keep only its four public fields and its freshness."""
    name, url, query, retrieved = (record.get(field) for field in LEAD_FIELDS)
    if not isinstance(name, str) or not LEAD_NAME.fullmatch(name):
        raise ValueError("name must be 1 to 64 plain ASCII characters")
    if not isinstance(url, str) or len(url) > 300 or not LEAD_URL.fullmatch(url):
        raise ValueError("url must be a canonical https://usedeft.dev/skills/ link")
    if not isinstance(query, str) or query not in QUERIES:
        raise ValueError("query must be one of the reviewed public queries")
    if not isinstance(record.get("source_changed", False), bool):
        raise ValueError("source_changed must be true or false")
    freshness = "unknown"
    if retrieved is not None:
        age = now - _time(retrieved, "retrieved")
        if age >= timedelta(0):
            freshness = "stale" if age > STALE_AFTER else "current"
    if record.get("source_changed"):
        freshness = "changed"
    return {"name": name, "url": url, "query": query, "retrieved": retrieved, "freshness": freshness}


def _collect(records, catalog, now, source, *, strict):
    """Validate and deduplicate. ``strict`` raises on a bad record instead of dropping it."""
    leads, dropped = {}, {"invalid": 0, "duplicate": 0, "over_budget": 0}
    for index, record in enumerate(records):
        try:
            if not isinstance(record, dict):
                raise ValueError("expected an object")
            lead = _lead(record, now)
        except ValueError as error:
            if strict:
                raise ValueError(f"lead {index + 1}: {error}") from None
            dropped["invalid"] += 1
            continue
        first = leads.setdefault(lead["url"].casefold(), lead)
        if first is not lead:
            dropped["duplicate"] += 1
            if first["name"] != lead["name"] or lead["freshness"] == "changed":
                first["freshness"] = "changed"
    return [{**{f: lead[f] for f in LEAD_FIELDS}, "source": source, "freshness": lead["freshness"],
             "needs_fresh_check": lead["freshness"] != "current", "duplicate_of": _known_source(lead["url"], catalog)}
            for lead in leads.values()], dropped


def _leads_document(leads):
    rows = [{**{f: lead[f] for f in LEAD_FIELDS}, **({"source_changed": True} if lead["freshness"] == "changed" else {})}
            for lead in leads]
    return _dump({"schema": "ux-recast/leads@1", "review": "unreviewed", "leads": rows})


def _import_leads(args, catalog, result, now):
    document = parse_json(_read(args.source, MAX_LEAD_FILE, "lead file"), "lead file")
    if not isinstance(document, dict) or document.get("schema") != "ux-recast/leads@1":
        raise ValueError("lead file must use schema ux-recast/leads@1")
    records = document.get("leads")
    if not isinstance(records, list) or len(records) > MAX_LEADS:
        raise ValueError(f"leads must be a list of at most {MAX_LEADS} items")
    leads, dropped = _collect(records, catalog, now, "import", strict=True)
    result.update(review="unreviewed", leads=leads, dropped=dropped)
    if args.out is None:
        return {**result, "status": "preview", "reason": "no --out was given"}
    _write_new(_new_path(args.out), _leads_document(leads))
    return {**result, "saved": str(args.out)}


# --- optional discovery ----------------------------------------------------------------

def deft_request(topic):
    """The complete request for a topic. The adapter accepts nothing else."""
    return {"endpoint": ENDPOINT, "tool": "search_skills", "arguments": {"query": TOPICS[topic][0], "limit": 5}}


def _code(request, stamp):
    text = json.dumps([request, stamp], sort_keys=True, separators=(",", ":"))
    return f"{stamp}-{sha256(text.encode()).hexdigest()[:16]}"


def _refusal(args, request, now):
    """Why this invocation must stop at the preview, or None if it was confirmed."""
    if not args.enable:
        return "not-enabled"
    if args.confirm is None:
        return "confirmation-required"
    match = re.fullmatch(r"([0-9]{1,12})-[0-9a-f]{16}", args.confirm)
    if not match or args.confirm != _code(request, int(match[1])):
        return "confirmation-mismatch"
    if not 0 <= int(now.timestamp()) - int(match[1]) <= CONFIRM_SECONDS:
        return "confirmation-expired"
    return None


def _discover(args, catalog, result, now, connect):
    request = deft_request(args.topic)
    related = TOPICS[args.topic][1]
    result.update(
        local=[{k: e.get(k) for k in ("id", "title", "kind", "task", "baseline")}
               for e in catalog["entries"] if e["id"] in related],
        leads=[], review="unreviewed", provider=args.provider, request=request,
        disclosure="Sending contacts usedeft.dev. It receives this query, MCP setup messages and normal "
                   "connection metadata such as your IP address. Nothing from your project is included.")
    refusal = _refusal(args, request, now)
    deft = None
    if refusal is None:
        try:
            from ux_recast.providers import deft
        except ImportError:
            refusal = "adapter-missing"
    if refusal:
        return {**result, "status": "preview", "reason": refusal,
                "confirmation": _code(request, int(now.timestamp())), "confirmation_seconds": CONFIRM_SECONDS}
    target = _new_path(args.out) if args.out is not None else None
    try:
        records = deft.search(request, connect=connect)
    except deft.Unavailable as error:
        return {**result, "status": "unavailable", "reason": error.reason}
    stamped = [{"name": r.get("name"), "url": r.get("url"), "query": request["arguments"]["query"],
                "retrieved": now.strftime("%Y-%m-%dT%H:%M:%SZ")} for r in records]
    leads, dropped = _collect(stamped, catalog, now, "deft", strict=False)
    used = 0
    for lead in leads:
        size = sum(len(lead[field].encode("utf-8")) for field in LEAD_FIELDS)
        if used + size > MAX_LEAD_TEXT:
            dropped["over_budget"] += 1
            continue
        used += size
        result["leads"].append(lead)
    result["dropped"] = dropped
    if not result["leads"]:
        return {**result, "reason": "no-leads"}
    if target is not None:
        _write_new(target, _leads_document(result["leads"]))
        result["saved"] = str(args.out)
    return result


# --- refresh: reading a pack -------------------------------------------------------------

def _pack_path(value):
    parts = value.split("/") if isinstance(value, str) else [""]
    for part in parts:
        if (part in ("", ".", "..") or part[-1] in ". " or RESERVED.fullmatch(part)
                or any(c in '\\:*?"<>|' for c in part) or not _printable(part, "")):
            raise ValueError(f"unsafe path in source pack: {value!r}")
    return value


def _hex(value, length, what):
    if not isinstance(value, str) or not re.fullmatch(rf"[0-9a-f]{{{length}}}", value):
        raise ValueError(f"{what} must be {length} lowercase hexadecimal characters")
    return value


def _object(value, what):
    if not isinstance(value, dict):
        raise ValueError(f"{what} must be an object")
    return value


def _objects(value, what, limit):
    if not isinstance(value, list) or len(value) > limit:
        raise ValueError(f"{what} must be a list of at most {limit} items")
    return [_object(item, f"each item in {what}") for item in value]


def _pin(record, what):
    _object(record, what)
    _pack_path(record.get("path"))
    _hex(record.get("blob"), 40, f"{what} blob")
    _hex(record.get("sha256"), 64, f"{what} sha256")
    if type(record.get("bytes")) is not int or record["bytes"] < 0:
        raise ValueError(f"{what} bytes must be a whole number")
    return record


def _walk(root):
    """Map every file below ``root`` by exact relative path, refusing any link."""
    found, folders = {}, [(root, "")]
    while folders:
        folder, prefix = folders.pop()
        if _is_link(folder):
            raise ValueError(f"source pack contains a link: {prefix or folder}")
        for item in sorted(os.scandir(folder), key=lambda e: e.name):
            name = prefix + item.name
            if _is_link(item.path):
                raise ValueError(f"source pack contains a link: {name}")
            if item.is_dir(follow_symlinks=False):
                folders.append((item.path, name + "/"))
            elif item.is_file(follow_symlinks=False):
                found[name] = item.path
            else:
                raise ValueError(f"source pack contains a special file: {name}")
            if len(found) + len(folders) > MAX_PACK_FILES:
                raise ValueError("source pack has too many files")
    return found


def _review(key, review):
    _object(review, f"review of {key}")
    if review.get("disposition") not in DISPOSITIONS:
        raise ValueError(f"review of {key}: disposition must be one of {', '.join(DISPOSITIONS)}")
    _text(review.get("reason"), f"review of {key}: reason")
    if review["disposition"] in ("accepted", "adapted"):
        _hex(review.get("sha256"), 64, f"review of {key}: sha256")
    waived = review.get("acknowledge", [])
    if not isinstance(waived, list) or not all(isinstance(w, str) and w in WAIVABLE for w in waived):
        raise ValueError(f"review of {key}: acknowledge accepts only {', '.join(sorted(WAIVABLE))}")
    for field in ("behavior", "tests", "migration"):
        if field in review:
            _text(review[field], f"review of {key}: {field}", 2000)


class _Pack:
    """A structurally valid pack. File content is checked lazily and never executed."""

    def __init__(self, root, catalog):
        if not root.is_dir():
            raise ValueError(f"source pack is not a directory: {root}")
        self.present = _walk(root)
        if "pack.json" not in self.present:
            raise ValueError("source pack has no pack.json")
        raw = _read(self.present["pack.json"], MAX_MANIFEST, "pack.json")
        m = _object(parse_json(raw, "pack.json"), "pack.json")
        self.scoped = m.get("schema") == "ux-recast/source-pack@2"
        if not self.scoped and m.get("schema") != "ux-recast/source-pack@1":
            raise ValueError("pack.json must use schema ux-recast/source-pack@1 or ux-recast/source-pack@2")
        self.repository = m.get("repository")
        if not isinstance(self.repository, str) or not REPOSITORY.fullmatch(self.repository):
            raise ValueError("repository must be a GitHub owner/name")
        self.revision = _hex(m.get("revision"), 40, "revision")
        self.retrieved = m.get("retrieved")
        _time(self.retrieved, "retrieved")
        self.committed = _text(m["committed"], "committed", 40) if "committed" in m else None
        review = _object(m.get("source_review"), "source_review")
        if review.get("status") not in ("reviewed", "refused"):
            raise ValueError("source_review status must be reviewed or refused")
        self.source_review = {"status": review["status"], "reason": _text(review.get("reason"), "source_review reason")}
        self.license = _pin(m.get("license"), "license")
        _text(self.license.get("id"), "license id", 100)
        if self.scoped:
            # A submitted tree cannot vouch for its own commit, rights or scope.
            groups = [g for g in catalog.get("ledger", {}).get("references", [])
                      if g["repository"] == self.repository and g["license"] == self.license["id"]
                      and g.get("reviewed_pack", {}).get("manifest_sha256") == sha256(raw).hexdigest()]
            if len(groups) != 1 or catalog["schema"] != scenarios.V2:
                raise ValueError("pack does not match a reviewed local manifest")
            self.group = groups[0]
            grant = self.group["reviewed_pack"]
            if grant["revision"] != self.revision or grant["license_sha256"] != self.license["sha256"]:
                raise ValueError("revision or license differs from reviewed scope")
            self.accepted = {s["key"]: s for s in catalog["sources"] if s["key"] in grant["keys"]}
        else:
            self.accepted = {s["key"]: s for s in catalog["sources"]
                             if _source_repository(s) == self.repository.casefold()}
            if any(len(scenarios.destinations(s)) != 1 for s in self.accepted.values()):
                raise ValueError("shared references require a reviewed source-pack@2")
            self.readme = _pin(m.get("readme"), "readme")
        notices = _objects(m.get("notices", []), "notices", MAX_PACK_FILES)
        self.notices = {_pin(notice, "notice")["path"]: notice for notice in notices}
        self.tree = {}
        tree_paths = set()
        for node in _objects(m.get("tree"), "tree", MAX_TREE):
            path = _pack_path(node.get("path"))
            if path in self.tree:
                raise ValueError(f"tree repeats {path}")
            if path.casefold() in tree_paths:
                raise ValueError(f"tree paths collide at {path}")
            tree_paths.add(path.casefold())
            self.tree[path] = _hex(node.get("blob"), 40, f"tree blob for {path}")
        if not self.tree:
            raise ValueError("tree cannot be empty")
        self.files = _objects(m.get("files"), "files", MAX_PACK_FILES)
        keys, folded = set(), set()
        for record in self.files:
            key = record.get("key")
            if not isinstance(key, str) or not SLUG.fullmatch(key) or len(key) > 80:
                raise ValueError(f"invalid source key {key!r}")
            path = _pin(record, key)["path"]
            if key in keys or path.casefold() in folded:
                raise ValueError(f"source files collide: {key} at {path}")
            keys.add(key)
            folded.add(path.casefold())
            if self.scoped:
                if key not in self.accepted or record.get("destination") != self.accepted[key]["destination"]:
                    raise ValueError("file differs from reviewed destinations")
            elif "destination" in record:
                _text(record["destination"], f"{key} destination")
            for field in ("title", "task", "baseline", "variation"):
                if field in record:
                    _text(record[field], f"{key} {field}")
        if self.scoped:
            paths = [p["path"] for p in (self.license, *notices, *self.files)]
            if (not keys or len(paths) != len(set(paths)) or set(paths) != self.tree.keys()
                    or set(self.accepted) != set(grant["keys"])):
                raise ValueError("inconsistent reviewed file inventory")
        self.reviews = _object(m.get("reviews"), "reviews")
        for key, item in self.reviews.items():
            if key not in keys:
                raise ValueError(f"review for {key!r} has no file in this pack")
            _review(key, item)
        allowed = {"pack.json", *("files/" + p for p in self.tree), *("baseline/" + s["path"] for s in self.accepted.values())}
        if stray := sorted(set(self.present) - allowed):
            raise ValueError(f"source pack contains an undeclared file: {stray[0]}")
        if sum(os.path.getsize(p) for p in self.present.values()) > MAX_PACK_BYTES:
            raise ValueError(f"source pack is too large (limit {MAX_PACK_BYTES} bytes)")

    def content(self, pin, folder="files"):
        """Return ``(text, problems)``. Text is None unless every check passed."""
        location = self.present.get(f"{folder}/{pin['path']}")
        if location is None:
            return None, ["missing"]
        raw = _read(location, MAX_FILE, pin["path"])
        if len(raw) != pin["bytes"]:
            return None, ["truncated" if len(raw) < pin["bytes"] else "size-mismatch"]
        blob = sha1(b"blob %d\0" % len(raw) + raw, usedforsecurity=False).hexdigest()
        if sha256(raw).hexdigest() != pin["sha256"] or blob != pin["blob"]:
            return None, ["digest-mismatch"]
        if folder == "files" and self.tree.get(pin["path"]) != blob:
            return None, ["tree-mismatch"]
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            return None, ["not-plain-text"]
        # Joiners, plain direction marks and a byte order mark are ordinary in published
        # Markdown. Direction overrides and isolates can disguise text and stay refused.
        if not _printable(text, "\n\r\t\u200c\u200d\u200e\u200f\u061c\ufeff"):
            return None, ["not-plain-text"]
        return text, []


# --- refresh: comparing with the accepted pins ---------------------------------------------

def _mit_notice(text):
    """``(copyright line, holder)`` of an unmodified MIT license, or two Nones."""
    head, marker, tail = text.partition("Permission is hereby granted")
    if sha256(" ".join((marker + tail).split()).encode("utf-8")).hexdigest() != MIT_BODY:
        return None, None
    lines = [line.strip() for line in head.splitlines() if line.strip()]
    if lines and re.fullmatch(r"(The )?MIT License( \(MIT\))?", lines[0], re.I):
        lines = lines[1:]
    if not lines or not all(re.match(r"copyright\b", line, re.I) for line in lines):
        return None, None
    holders = (re.sub(r"^copyright\s*(\(c\)|©)?\s*[\d,\s–-]*", "", line, flags=re.I).strip() for line in lines)
    holder = "; ".join(filter(None, holders))
    return ("; ".join(lines), holder) if holder else (None, None)


def _is_mit(value):
    return isinstance(value, str) and re.fullmatch(r"MIT( License)?", value.strip(), re.I) is not None


def _legal_problems(pack, path, text):
    """License statements closer to the file than the repository license."""
    problems = []
    lines = text.splitlines()
    for line in lines[1:] if lines[:1] == ["---"] else []:
        if line == "---":
            break
        name, _, value = line.partition(":")
        if name.lower() == "license" and not _is_mit(value.strip(" \t\"'")):
            problems.append("license-conflict")
    folder = path.rpartition("/")[0]
    for other in pack.tree:
        parent, _, name = other.rpartition("/")
        match = LEGAL_NAME.fullmatch(name)
        if not match or other == pack.license["path"] or not (not parent or f"{folder}/".startswith(f"{parent}/")):
            continue
        notice = pack.content(pack.notices[other])[0] if other in pack.notices else None
        if notice is None:
            problems.append("notice-unverified")
        elif match[1].lower() == "notice":
            problems.append("notice-changed")
        elif _mit_notice(notice)[1] is None:
            problems.append("license-conflict")
    return problems


def _linked_skills(text, repository):
    """Repository paths of the SKILL.md files a README links to."""
    found = set()
    for token in re.split(r"[^\w./:-]+", text):
        if not token.endswith("/SKILL.md"):
            continue
        parts = token.split("/")
        if parts[0] == "https:":
            if parts[2:3] != ["github.com"] or "/".join(parts[3:5]).casefold() != repository.casefold():
                continue
            parts = parts[7:]  # https://github.com/owner/name/blob/revision/<path>
        found.add("/".join(part for part in parts if part not in ("", ".")))
    return found


def _removed_qualifiers(old, new):
    current = " ".join(new.split()).casefold()
    return [number for number, line in enumerate(old.splitlines(), 1)
            if QUALIFIER.search(line) and " ".join(line.split()).casefold() not in current]


def _same_intent(record, entries):
    """An entry whose task, baseline and behavior all match the proposed ones."""
    def normal(item):
        values = [item.get(field) for field in ("task", "baseline", "variation")]
        return [" ".join(v.split()).casefold() for v in values] if all(isinstance(v, str) for v in values) else None
    wanted = normal(record)
    return next((e["id"] for e in entries if wanted and normal(e) == wanted), None)


class _Comparison:
    """Classify every file in a pack against the accepted sources of its repository."""

    def __init__(self, pack, catalog):
        self.pack, self.catalog, self.accepted = pack, catalog, pack.accepted
        self.entries = {entry["id"]: entry for entry in catalog["entries"]}
        self.keys = {source["key"] for source in catalog["sources"]}
        self.digests = {}
        for source in sorted(catalog["sources"], key=lambda item: item["key"]):
            self.digests.setdefault(source["sha256"], source["key"])
        self.blocked = ["source-refused"] if pack.source_review["status"] == "refused" else []
        self.license_text, problems = pack.content(pack.license)
        self.notice = self.holder = None
        if problems:
            self.blocked.append("license-unverified")
        elif not pack.scoped:
            self.notice, self.holder = _mit_notice(self.license_text)
            if self.holder is None or not _is_mit(pack.license["id"]):
                self.blocked.append("license-unsupported")
        if pack.scoped:
            if any(pack.content(pin)[1] for pin in pack.notices.values()):
                self.blocked.append("notice-unverified")
            self.readme_skills = set()
        else:
            self.readme_text, problems = pack.content(pack.readme)
            if problems:
                self.blocked.append("readme-unverified")
            self.readme_skills = _linked_skills(self.readme_text or "", pack.repository)
        self.diffs, self.records, self.units, self.changes = {}, {}, {}, []
        self.candidates = []
        matched = set()
        for record in pack.files:
            matched.add(self._file(record))
        self._deduplicate()
        self._absent(matched)

    def _deduplicate(self):
        """Resolve equal bytes only after checking reviews, pins and acknowledgments."""
        claims = Counter(change["key"] for change, _, _ in self.candidates if change["status"] == "staged")
        # Existing pins win. Review staged changes before classifying pending aliases.
        self.candidates.sort(key=lambda item: (item[0]["status"] != "staged",
                                              item[0]["key"] not in self.accepted, item[0]["key"]))
        for change, record, units in self.candidates:
            key = change["key"]
            if claims[key] > 1 and change["status"] == "staged":
                change["status"] = "quarantined"
                change["problems"].append("ambiguous-rename")
                continue
            if "duplicate_of" in change and not self.pack.scoped:
                owner = self.digests.setdefault(record["sha256"], key)
                if owner != key:
                    change.update(status="duplicate", duplicate_of=owner)
                    continue
            if change["status"] == "staged":
                self.records[key], self.units[key] = record, units

    def _prior(self, record):
        """The accepted source this file continues, following a moved file to its old key."""
        if record["key"] in self.accepted:
            return self.accepted[record["key"]]
        named = {item["key"] for item in self.pack.files}
        return next((s for s in self.accepted.values() if s["sha256"] == record["sha256"]
                     and s["path"] not in self.pack.tree and s["key"] not in named), None)

    def _file(self, record):
        pack, prior = self.pack, self._prior(record)
        key = prior["key"] if prior else record["key"]
        review = pack.reviews.get(record["key"])
        text, problems = pack.content(record)
        problems += self.blocked
        change = {"key": key, "path": record["path"], "kinds": [], "status": "", "problems": problems,
                  "alias": record["key"] if key != record["key"] else None}
        if review:
            change["review"] = {k: review[k] for k in ("disposition", "reason", "acknowledge") if k in review}
        same = prior is not None and prior["sha256"] == record["sha256"]
        if prior is None:
            change["kinds"].append("new")
            destination = record.get("destination")
            if key in self.keys:
                problems.append("key-conflict")
            if destination not in self.entries:
                problems.append("entry-not-written")
            change["same_intent_as"] = _same_intent(record, self.catalog["entries"])
            if change["same_intent_as"] not in (None, destination):
                problems.append("duplicate-intent")
        else:
            destination = prior["destination"]
            if record.get("destination", destination) != destination:
                problems.append("destination-changed")
            if prior["path"] != record["path"]:
                change["kinds"].append("renamed")
                change["previous_path"] = prior["path"]
            if not same:
                change["kinds"].append("changed")
            if _is_mit(prior["license"]) != _is_mit(pack.license["id"]):
                change["kinds"].append("relicensed")
                problems.append("relicensed")
            if self.holder and not self._same_holder(prior["attribution"]):
                problems.append("notice-changed")
            if not change["kinds"]:
                change["kinds"].append("unchanged")
        change["destination"] = destination
        if text is not None:
            if not pack.scoped:
                problems += _legal_problems(pack, record["path"], text)
            if prior is not None and not same:
                self._compare_text(change, prior, text)
        if not same:
            change["duplicate_of"] = None
        if review and review["disposition"] in ("accepted", "adapted") and review["sha256"] != record["sha256"]:
            problems.append("review-mismatch")
        change["problems"] = list(dict.fromkeys(problems))
        change["status"] = self._status(change, review, prior)
        before = ({k: self.entries[k]["variation"] for k in destination} if isinstance(destination, list)
                  else self.entries.get(destination, {}).get("variation"))
        change["behavior"] = {"before": before, "after": (review or {}).get("behavior", "unresolved")}
        change["tests"] = (review or {}).get("tests", "unresolved")
        change["migration"] = (review or {}).get("migration", "unresolved")
        self.changes.append(change)
        if change["status"] in ("staged", "pending"):
            self.candidates.append((change, record, len(text.encode("utf-16-le")) // 2))
        return key

    def _same_holder(self, attribution):
        ours, theirs = " ".join(str(attribution).split()).casefold(), self.holder.casefold()
        return bool(ours) and (theirs in ours or ours in theirs)

    def _compare_text(self, change, prior, text):
        old, problems = self.pack.content({f: prior[f] for f in ("path", "blob", "sha256", "bytes")}, "baseline")
        if problems:
            change["problems"].append("baseline-missing" if problems == ["missing"] else "baseline-mismatch")
            return
        lines = list(unified_diff(old.splitlines(), text.splitlines(), f"accepted/{prior['path']}",
                                  f"proposed/{change['path']}", lineterm=""))
        change["lines"] = {"added": sum(x.startswith("+") for x in lines[2:]), "removed": sum(x.startswith("-") for x in lines[2:])}
        change["removed_warning_lines"] = _removed_qualifiers(old, text)
        if change["removed_warning_lines"]:
            change["problems"].append("removed-warning")
        self.diffs[change["key"]] = "\n".join(lines) + "\n"

    def _status(self, change, review, prior):
        disposition = review["disposition"] if review else None
        if disposition in ("rejected", "deferred"):
            return disposition
        if set(change["problems"]) - set((review or {}).get("acknowledge", [])):
            return "quarantined"
        if change["kinds"] == ["unchanged"] and (not review or prior["revision"] == self.pack.revision):
            return "unchanged"
        return "staged" if review else "pending"

    def _absent(self, matched):
        """Accepted sources and repository skills that the pack has no file for."""
        for key, source in self.accepted.items():
            if key not in matched:
                kind = "missing" if source["path"] in self.pack.tree else "removed"
                self.changes.append({"key": key, "path": source["path"], "kinds": [kind], "status": "retained",
                                     "problems": [kind], "destination": source["destination"]})
        if self.pack.scoped:
            return
        seen = {change["path"] for change in self.changes}
        for path in sorted(self.tree_skills() - seen):
            self.changes.append({"key": None, "path": path, "kinds": ["new"], "status": "quarantined", "problems": ["missing"]})

    def tree_skills(self):
        return {path for path in self.pack.tree if path.rpartition("/")[2] == "SKILL.md"}

    def inventory(self):
        if self.pack.scoped:
            return {"reviewed_sources": sorted(self.accepted), "files": len(self.pack.files)}
        tree = self.tree_skills()
        return {"tree_skills": len(tree), "readme_skills": len(self.readme_skills),
                "readme_only": sorted(self.readme_skills - tree), "tree_only": sorted(tree - self.readme_skills)}

    def candidate(self):
        """A new catalog with the staged pins, or None. The input is not modified."""
        if not self.records:
            return None
        catalog, pack = deepcopy(self.catalog), self.pack
        if pack.scoped:
            for group in catalog["ledger"]["references"]:
                if group == pack.group:
                    del group["reviewed_pack"]
        revision = catalog["revision"]
        catalog["revision"] = str(int(revision) + 1) if re.fullmatch(r"[0-9]{1,9}", revision) else f"{revision}-next"
        # Preserve the old evidence only in the rollback copy. Checks have to be
        # rerun on this exact release, even for otherwise unchanged entries.
        for entry in catalog["entries"]:
            evidence = entry.get("evidence")
            if evidence:
                evidence["revision"] = catalog["revision"]
                evidence["reason"] = "Source revision changed. Verify this candidate before adoption."
                for field in ("status", "implementation", "rendered", "participants", "estimates"):
                    if field in evidence:
                        evidence[field] = "unmeasured"
        sources = {source["key"]: source for source in catalog["sources"]}
        entries = {entry["id"]: entry for entry in catalog["entries"]}
        for key, record in sorted(self.records.items()):
            pins = {"url": f"https://github.com/{pack.repository}/blob/{pack.revision}/{quote(record['path'])}",
                    "revision": pack.revision, **{f: record[f] for f in ("path", "blob", "sha256", "bytes")},
                    "utf16_units": self.units[key], "committed": pack.committed,
                    "retrieved": pack.retrieved[:10], "license": pack.license["id"]}
            listed = record["path"] in self.readme_skills
            if key in sources:
                source = sources[key]
                source.update({f: v for f, v in pins.items() if f in source})
                if source.get("committed", "") is None:
                    del source["committed"]  # unknown for this revision, and the old value is wrong
                if pack.scoped:
                    source.pop("readme", None)
                    continue
                if isinstance(source.get("readme"), bool):
                    source["readme"] = listed
                if not self._same_holder(source["attribution"]):
                    source["attribution"] = self.notice
                continue
            entry = entries[record["destination"]]
            if pack.committed is None:
                del pins["committed"]
            catalog["sources"].append({
                "key": key, "title": record.get("title", key), "destination": entry["id"],
                "family": (entry.get("families") or [None])[0], **pins, "attribution": self.notice,
                "disposition": entry.get("kind"), "readme": listed})
            if isinstance(entry.get("sources"), list):
                entry["sources"].append(key)
            if catalog["schema"] == scenarios.V2:
                groups = [group for group in catalog["ledger"]["references"]
                          if group["repository"] == pack.repository and group["license"] == pack.license["id"]]
                if len(groups) == 1:
                    groups[0]["destinations"][key] = entry["id"]
        return catalog


def _refresh(args, catalog, result):
    root = Path(args.source)
    target = _new_path(args.out, outside=(root.resolve(),)) if args.out is not None else None
    pack = _Pack(root, catalog)
    compared = _Comparison(pack, catalog)
    staged = [change["key"] for change in compared.changes if change["status"] == "staged"]
    report = {"repository": pack.repository, "revision": pack.revision,
              "revision_binding": ("matched the reviewed local manifest, no remote commit check" if pack.scoped else
                                   "declared by the pack; blobs match its tree, the commit was not checked"),
              "source_review": pack.source_review, "inventory": compared.inventory(),
              "changes": compared.changes, "staged": staged}
    result.update(report)
    held = [c["key"] or c["path"] for c in compared.changes if c["status"] in ("quarantined", "retained")]
    if held:
        result["warnings"].append(f"The accepted version stays in use for: {', '.join(held)}")
    unresolved = [c["key"] for c in compared.changes if c["status"] == "staged"
                  and "unresolved" in (c["behavior"]["after"], c["tests"], c["migration"])]
    if unresolved:
        result["warnings"].append(f"Behavior, tests or migration notes are unresolved for: {', '.join(unresolved)}")
    if all(change["status"] == "unchanged" for change in compared.changes):
        return {**result, "status": "skipped", "reason": "no reviewed source changes to propose"}
    candidate = compared.candidate()
    if candidate is not None and (catalog["schema"] == scenarios.V2 or "matching" in catalog):
        try:
            scenarios.validate(candidate)
        except ValueError:
            result["warnings"].append("Incompatible proposal. Review the release inventory and source rights before migration.")
            candidate = None
    if target is None:
        return {**result, "status": "preview", "reason": "no --out was given"}
    previous = _dump(catalog)
    files = {"rollback/scenarios.json": previous}
    if candidate is not None:
        files["candidate/scenarios.json"] = _dump(candidate)
    if compared.holder or (pack.scoped and not compared.blocked):
        files["upstream-license.txt"] = compared.license_text.encode("utf-8")
        files.update({f"diffs/{key}.diff": text.encode("utf-8") for key, text in compared.diffs.items()})
    proposal = {
        "schema": "ux-recast/refresh-proposal@1", "status": "proposed",
        "base": {"revision": catalog["revision"], "sha256": sha256(previous).hexdigest()},
        "candidate_revision": candidate["revision"] if candidate else None, **report,
        "next_steps": [
            "Review each change and its diff. Nothing here has been adopted.",
            "Write or revise original examples, state tables and checks for the staged sources.",
            "Copy the candidate catalog through an ordinary repository change and validate it.",
            "Regenerate skill data, manifests and the wheel together, then verify offline.",
            "Keep the previous release. Restore rollback/scenarios.json with it if a check fails."],
        "files": {name: sha256(raw).hexdigest() for name, raw in sorted(files.items())}}
    files["proposal.json"] = _dump(proposal)
    _publish_directory(target, files)
    return {**result, "saved": str(args.out)}


# --- command line ------------------------------------------------------------------------------

def add_commands(subparsers):
    """Add ``gap``, ``import-leads``, ``refresh`` and ``discover`` to an argparse tree."""
    gap = subparsers.add_parser("gap", help="record an unmet need in a local file")
    gap.add_argument("--topic", required=True, choices=(*TOPICS, "other"), help="public topic key")
    gap.add_argument("--surface", default="web", choices=SURFACES)
    gap.add_argument("--notes", help="optional notes, kept only in the local file")
    leads = subparsers.add_parser("import-leads", help="check an offline list of unreviewed leads")
    leads.add_argument("--in", dest="source", type=Path, required=True, help="leads JSON file")
    refresh = subparsers.add_parser("refresh", help="compare a reviewed source pack with the accepted pins")
    refresh.add_argument("--in", dest="source", type=Path, required=True, help="local source pack directory")
    discover = subparsers.add_parser("discover", help="preview an optional public lookup, offline by default")
    discover.add_argument("--provider", required=True, choices=("deft",))
    discover.add_argument("--topic", required=True, choices=tuple(TOPICS), help="public topic key")
    discover.add_argument("--enable", action="store_true", help="allow this one lookup to use the network")
    discover.add_argument("--confirm", metavar="CODE", help="confirmation code from a recent preview of this request")
    for command, what in ((gap, "new JSON file"), (leads, "new JSON file"), (refresh, "new proposal directory"),
                          (discover, "new JSON file for the returned leads")):
        command.add_argument("--out", type=Path, help=f"{what}; without it nothing is saved")


def run(args, catalog, *, connect=None, now=None):
    """Run one parsed command against a loaded scenario catalog.

    ``connect`` replaces the Deft connection and ``now`` the UTC clock in tests.
    """
    if (not isinstance(catalog, dict) or catalog.get("schema") not in (scenarios.V1, scenarios.V2)
            or not isinstance(catalog.get("revision"), str)
            or not all(isinstance(catalog.get(name), list) for name in ("sources", "entries"))):
        raise ValueError("expected a supported UX Recast scenario catalog")
    now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    result = {"schema": "ux-recast/maintenance@1", "command": args.command, "status": "ok",
              "catalog_revision": catalog["revision"], "warnings": [], "saved": None}
    if args.command == "gap":
        return _gap(args, catalog, result)
    if args.command == "import-leads":
        return _import_leads(args, catalog, result, now)
    if args.command == "refresh":
        return _refresh(args, catalog, result)
    if args.command == "discover":
        return _discover(args, catalog, result, now, connect)
    raise ValueError(f"unknown maintenance command {args.command!r}")
