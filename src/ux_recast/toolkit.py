"""Offline, first-party web examples for the design stage of UX Recast."""
import argparse
from html import escape
import json
from pathlib import Path
import sys

from ux_recast.skills import load_bundle

CATALOG = "explore-interactions/references/toolkit.json"
GALLERY = "tools/assets/gallery.html"


def search(patterns, query):
    # The reader is mirrored by sync_skill_data.py. Keep its ranking consistent
    # with the CSV library while excluding code, caveats and test instructions.
    from ux_recast.skill_data.tools.scripts.design_reference import rank_rows

    def fields(p):
        return {"Pattern Name": p["name"], "Keywords": p["keywords"], "Use": p["use"], "Family": p["family"]}

    return rank_rows(((fields(p), p) for p in patterns), query)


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
    data = {**catalog, "examples": {p["id"]: example(files, p) for p in catalog["patterns"]}}
    payload = json.dumps(data, ensure_ascii=True, separators=(",", ":")).replace("<", r"\u003c")
    return files[GALLERY].decode("utf-8").replace("<!--TOOLKIT_DATA-->", payload)


def write_html(path, content):
    with path.open("x", encoding="utf-8", newline="\n") as output:
        output.write(content)
    return 0


def main(argv):
    parser = argparse.ArgumentParser(prog="ux-recast toolkit", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list", help="list the built-in patterns")
    find = commands.add_parser("search", help="rank up to five candidates by task or control")
    find.add_argument("query", help="short description of the problem")
    find.add_argument("--surface", default="web", choices=("web", "desktop", "mobile", "cli", "tui", "custom"))
    for verb, help_text in (("show", "print one recipe and its source as JSON"),
                            ("export", "write one standalone example"), ("gallery", "write the offline gallery")):
        cmd = commands.add_parser(verb, help=help_text)
        if verb != "gallery":
            cmd.add_argument("id", help="exact pattern ID from list")
        if verb != "show":
            cmd.add_argument("--out", type=Path, required=True, help="new HTML file")
    args = parser.parse_args(argv)
    try:
        files = load_bundle()["files"]
        catalog = json.loads(files[CATALOG])
        if args.command == "gallery":
            return write_html(args.out, gallery(files, catalog))
        patterns = catalog.pop("patterns")
        if args.command == "list":
            result = {"patterns": [{k: p[k] for k in ("id", "name", "family")} for p in patterns]}
        elif args.command == "search":
            if args.surface != catalog["surface"]:
                result = {"skipped": "surface", "requested": args.surface, "total": 0, "matches": []}
            else:
                result = search(patterns, args.query)
        else:
            pattern = next((p for p in patterns if p["id"] == args.id), None)
            if pattern is None:
                raise ValueError(f"unknown pattern {args.id!r}. Run 'ux-recast toolkit list' for IDs.")
            snippet = example(files, pattern)
            if args.command == "export":
                return write_html(args.out, page(pattern["name"], snippet))
            result = {"pattern": pattern, "source": snippet}
        print(json.dumps({**catalog, **result}, indent=2))
        return 0
    except (OSError, ValueError, KeyError) as error:
        print(f"ux-recast toolkit: {error}", file=sys.stderr)
        return 2
