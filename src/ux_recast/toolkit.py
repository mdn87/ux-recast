"""Offline, first-party web examples for the design stage of UX Recast."""
import argparse
from html import escape
import json
from pathlib import Path
import sys

from ux_recast import scenarios, toolkit_maintenance, toolkit_suggestions
from ux_recast import toolkit_artifacts as art
from ux_recast.skills import load_bundle

CATALOG = "explore-interactions/references/toolkit.json"
GALLERY = "tools/assets/gallery.html"


def search(patterns, query, catalog=None):
    if catalog is None:
        catalog = json.loads(load_bundle()["files"][art.SCENARIOS])
    by_id = {row["id"]: row for row in patterns}
    results = scenarios.search(catalog, query, ids=list(by_id))
    return {"matches": [by_id[item["id"]] for item in results["matches"]], "total": results["total"]}


def example(files, pattern):
    return files[f"tools/assets/toolkit/{pattern['id']}.html"].decode("utf-8")


def page(title, snippet):
    return f"""<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)}</title>
<style>
body {{ margin: 0; min-height: 100vh; display: grid; place-items: center;
  font: 16px/1.5 system-ui, sans-serif; color: #172136; }}
button, input {{ font: inherit; }}
</style>
<body>
{snippet}
</body>
</html>
"""


def gallery(files, catalog):
    """Embed trusted examples as inert JSON until opened in a sandboxed frame."""
    data = {**catalog, "scenarios": json.loads(files[art.SCENARIOS]),
            "examples": {p["id"]: example(files, p) for p in catalog["patterns"]}}
    payload = json.dumps(data, ensure_ascii=True, separators=(",", ":")).replace("<", r"\u003c")
    template = files[GALLERY].decode("utf-8").replace("/*MATCH*/", files[art.ASSETS + "match.js"].decode())
    return template.replace("<!--TOOLKIT_DATA-->", payload)


def write_html(path, content):
    art.write_new(path, content)
    return 0


def _parse(argv):
    parser = argparse.ArgumentParser(prog="ux-recast toolkit", description=__doc__,
                                     epilog="Start with gallery --view scenarios --out gallery.html")
    commands = parser.add_subparsers(dest="command", required=True)
    for name, text in (
        ("list", "list patterns or scenarios"), ("search", "find up to five relevant local entries"),
        ("show", "inspect an entry"), ("export", "write a new file or standalone pair"),
        ("gallery", "write a self-contained gallery"),
    ):
        cmd = commands.add_parser(name, help=text)
        cmd.add_argument("--view", choices=("patterns", "scenarios"), default="patterns")
        cmd.add_argument("--surface", default="web", choices=art.SURFACES)
        if name in ("list", "show", "export"):
            cmd.add_argument("--by-source", action="store_true")
        if name == "export":
            cmd.add_argument("--destination", help="scenario ID when exporting a shared source")
        if name in ("list", "search"):
            cmd.add_argument("--family")
        if name == "search":
            cmd.add_argument("query")
        if name in ("show", "export"):
            cmd.add_argument("id")
        if name in ("export", "gallery"):
            cmd.add_argument("--out", type=Path, required=True)
    suggest = commands.add_parser("suggest", help="compare up to three local options for a task")
    suggest.set_defaults(view="scenarios")
    suggest.add_argument("query", help="describe what went wrong for the person using the interface")
    suggest.add_argument("--surface", choices=art.SURFACES, default="web")
    suggest.add_argument("--family")
    target = suggest.add_mutually_exclusive_group()
    target.add_argument("--out", type=Path, help="write a new offline gallery and return direct links")
    target.add_argument("--gallery", type=Path, help="link to an existing gallery of this release")
    suggest.add_argument("--autowork", type=Path, metavar="REPO",
                         help="ask Lugos Autowork for one optional comparison in this Git root")
    check = commands.add_parser("verify", help="verify integrity of the bundle or an exported folder")
    check.add_argument("--in", type=Path, dest="folder")
    toolkit_maintenance.add_commands(commands)
    args = parser.parse_args(argv)
    if getattr(args, "destination", None) and not getattr(args, "by_source", False):
        parser.error("--destination requires --by-source")
    if (getattr(args, "view", "") == "patterns" and
            (getattr(args, "by_source", False) or getattr(args, "family", None)
             or (args.command != "search" and args.surface != "web"))):
        parser.error("use --view scenarios for source, family or alternative surface guidance")
    return args


def _legacy(args, files, catalog):
    data = json.loads(files[CATALOG])
    if args.command == "gallery":
        return write_html(args.out, gallery(files, data))
    patterns = data.pop("patterns")
    if args.command == "list":
        result = {"patterns": [{k: p[k] for k in ("id", "name", "family")} for p in patterns]}
    elif args.command == "search":
        if args.surface != data["surface"]:
            result = {"skipped": "surface", "requested": args.surface, "total": 0, "matches": []}
        else:
            result = search(patterns, args.query, catalog)
    else:
        pattern = next((p for p in patterns if p["id"] == args.id), None)
        if pattern is None:
            raise ValueError(f"unknown pattern {args.id!r}. Run 'ux-recast toolkit list' for IDs.")
        snippet = example(files, pattern)
        if args.command == "export":
            return write_html(args.out, page(pattern["name"], snippet))
        result = {"pattern": pattern, "source": snippet}
    print(json.dumps({**data, **result}, indent=2))
    return 0


def _one(entries, key):
    item = next((row for row in entries if row["id"] == key), None)
    if not item:
        raise ValueError(f"unknown scenario {key!r}. Run 'ux-recast toolkit list --view scenarios'.")
    return item


def _run(args, files, cat):
    verb = args.command
    if verb == "verify":
        if args.folder:
            return art.verify(args.folder, files, cat)
        return {"status": "verified", "checked": sorted(files), "behavior": "unmeasured"}
    if not hasattr(args, "view"):
        return toolkit_maintenance.run(args, cat)

    surface = args.surface
    entries, sources = cat["entries"], cat["sources"]
    if verb == "gallery":
        art.write_new(args.out, art.gallery(files, cat, surface))
        return {"out": str(args.out), "surface": surface}
    if verb in ("search", "suggest"):
        result = scenarios.search(cat, args.query, surface=surface, family=args.family)
        advice = toolkit_suggestions.recommend(args, files, cat, result)
        if verb == "suggest":
            return advice
        result["suggestions"] = advice["suggestions"]
        if surface != "web":
            result.update(execution="skipped", execution_reason="Web preview unavailable on this surface.")
        return result
    if verb == "list":
        if args.family:
            family = args.family.casefold()
            entries = [e for e in entries if family in {x.casefold() for x in e["families"]}]
            sources = [s for s in sources if s["family"].casefold() == family]
        if args.by_source:
            return {"sources": sorted(sources, key=lambda s: s["key"]), "total": len(sources)}
        fields = ("id", "title", "kind", "families", "task", "surfaces")
        return {"entries": [{**{k: e[k] for k in fields}, **art.execution(e, surface)}
                            for e in sorted(entries, key=lambda row: row["id"])], "total": len(entries)}
    key = args.id
    if getattr(args, "by_source", False):
        source = next((s for s in sources if s["key"] == key), None)
        if not source:
            raise ValueError(f"unknown source {key!r}")
        targets = scenarios.destinations(source)
        choice = getattr(args, "destination", None)
        if len(targets) > 1 and verb == "show":
            return {"source": source, "entries": [_one(entries, t) for t in targets],
                    "surface": surface, "total": len(targets)}
        if choice is None and len(targets) == 1:
            choice = targets[0]
        if choice not in targets:
            raise ValueError(f"choose --destination from {', '.join(targets)}")
        key = choice
    else:
        aliases = cat.get("redirects", {})
        seen = set()
        while key in aliases:
            if key in seen:
                raise ValueError("cyclic alias")
            seen.add(key)
            key = aliases[key]
    entry = _one(entries, key)
    mode = art.execution(entry, surface)
    if verb == "export":
        art.write_new(args.out, art.build(files, cat, entry, surface))
        return {**mode, "out": str(args.out), "id": key}
    return {**mode, "entry": entry, "surface": surface,
            "sources": [s for s in sources if s["key"] in entry["sources"]]}


def main(argv):
    args = _parse(argv)
    try:
        files = load_bundle()["files"]
        catalog = toolkit_maintenance.parse_json(files[art.SCENARIOS], "scenarios.json")
        scenarios.validate(catalog)
        if getattr(args, "view", None) == "patterns":
            return _legacy(args, files, catalog)
        result = _run(args, files, catalog)
        print(json.dumps({"schema": "ux-recast/toolkit-result@1", "catalog_revision": catalog["revision"],
                          "status": "ok", "warnings": [], **result}, indent=2))
        return 0
    except (OSError, ValueError, KeyError) as error:
        print(f"ux-recast toolkit: {error}", file=sys.stderr)
        return 2
