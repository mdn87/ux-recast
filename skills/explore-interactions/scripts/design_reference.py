"""Read a design reference as data. Python 3.11+, no installs or credentials."""

import argparse
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
import re
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener
import zipfile

GUIDE = ("https://raw.githubusercontent.com/nextlevelbuilder/ui-ux-pro-max-skill/"
         "713eef51b04efc98d6fa565323b495f7c9c89fd4/src/ui-ux-pro-max/data/ux-guidelines.csv")
GUIDE_HASH = "ff81ec613f70ba9fc3fcce52dbe4ae35d44b2079dbe6dc066d2d6e38c28facd5"
REGISTRIES = {
    "magicui": "https://magicui.design/r/{}.json",
    "21st": "https://21st.dev/r/{}",
    "tweakcn": "https://tweakcn.com/r/themes/{}.json",
}
MIB = 1024 * 1024


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def public_url(provider, item):
    if provider == "guidance":
        return GUIDE  # Query words stay on this machine.
    if provider == "penpot":
        raise ValueError("use --file with a local Penpot v3 export")
    slug = r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,99}"
    if not re.fullmatch(f"{slug}/{slug}" if provider == "21st" else slug, item or ""):
        raise ValueError("give a public registry slug (author/slug for 21st)")
    return REGISTRIES[provider].format(item)


def fetch(provider, url):
    try:
        response = build_opener(NoRedirect).open(Request(url), timeout=12)
    except HTTPError as error:
        if provider != "21st" or error.code not in (401, 403):
            raise
        with error:
            data = error.read(65536)
        if json.loads(data).get("reason") != "authentication_required":
            raise
        return data
    with response:
        data = response.read(2 * MIB + 1)
    if len(data) > 2 * MIB:
        raise ValueError("registry response exceeds 2 MiB")
    if provider == "guidance" and sha256(data).hexdigest() != GUIDE_HASH:
        raise ValueError("pinned guidance checksum mismatch")
    return data


def guidance(data, query):
    rows = csv.DictReader(io.StringIO(data.decode("utf-8-sig")))
    columns = ["Category", "Issue", "Platform", "Do", "Don't", "Severity"]
    if not set(columns).issubset(rows.fieldnames or ()):
        raise ValueError("expected UI UX Pro Max ux-guidelines.csv")
    terms = set(re.findall(r"\w+", query.casefold()))
    if not terms:
        raise ValueError("supply guidance search words")
    hits = []
    for row in rows:
        selected = {key: row[key] for key in columns}
        words = set(re.findall(r"\w+", " ".join(selected.values()).casefold()))
        if terms & words:
            hits.append((len(terms & words), selected))
    hits.sort(key=lambda pair: pair[0], reverse=True)
    return {"total": len(hits), "matches": [row for _, row in hits[:5]]}


def penpot(data):
    # Never extract assets. An export may put a destination after its trigger.
    names, actions, flows = {}, [], []
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        remaining = 64 * MIB
        for member in archive.infolist():
            path = member.filename
            if path != "manifest.json" and not re.fullmatch(r"files/[^/]+/pages/[^/]+(?:/[^/]+)?\.json", path):
                continue
            remaining -= member.file_size
            if remaining < 0 or member.file_size > 4 * MIB:
                raise ValueError("Penpot page data exceeds inspection limits")
            obj = json.loads(archive.read(member))
            if path == "manifest.json":
                if obj["type"] != "penpot/export-files" or obj["version"] != 1:
                    raise ValueError("unsupported Penpot manifest")
                continue
            parts = path.split("/")
            key = (parts[1], obj["id"])
            names[key] = obj.get("name") or obj["id"]
            if len(parts) == 4:
                for flow in (obj.get("flows") or obj.get("options", {}).get("flows") or {}).values():
                    flows.append((key, flow))
                continue
            for event in obj.get("interactions") or []:
                actions.append((key, parts[3], obj.get("frameId"), event))
        if "manifest.json" not in archive.namelist():
            raise ValueError("missing Penpot manifest")
    starts = [
        {"page": names[key], "flow": flow["name"], "frame": names.get((key[0], flow["startingFrame"]))}
        for key, flow in flows
    ]
    links = []
    for key, page, frame, event in actions:
        file_id = key[0]
        dest = event.get("destination")
        link = {"page": names.get((file_id, page)), "frame": names.get((file_id, frame)),
                "control": names[key], "trigger": event["eventType"], "action": event["actionType"],
                "to": names.get((file_id, dest))}
        if dest and not link["to"]:
            link["unresolved"] = dest
        links.append(link)
    return {"starts": starts, "total": len(links), "links": links}


def registry(provider, item):
    if provider == "tweakcn":
        modes = item["cssVars"]
        light, dark = modes["light"], modes["dark"]
        keys = sorted(light.keys() | dark.keys())
        if not keys:
            raise ValueError("empty theme")
        return {"name": item["name"], "tokens": {
            key: {"light": light.get(key), "dark": dark.get(key)} for key in keys}}
    if provider == "21st" and item.get("reason") == "authentication_required":
        comp = item["component"]
        return {"status": "authentication_required", "name": comp["name"],
                "author": comp.get("author"), "description": comp.get("description")}
    if not isinstance(item.get("files"), list) or not item["files"]:
        raise ValueError("expected a component registry item with files")
    return {"status": "manifest", "name": item["name"], "description": item.get("description"),
            "dependencies": item.get("dependencies", []),
            "registryDependencies": item.get("registryDependencies", []),
            "files": [entry["path"] for entry in item["files"]]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("provider", choices=["guidance", "penpot", *REGISTRIES])
    parser.add_argument("item", nargs="?", help="guidance search words or public registry slug")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--file", type=Path, help="read a local export without network access")
    source.add_argument("--live", action="store_true", help="read one public CSV or registry entry")
    args = parser.parse_args()
    if args.provider == "guidance" and not args.item:
        parser.error("supply guidance search words")
    try:
        if args.file:
            if args.provider != "guidance" and args.item:
                parser.error("omit the registry slug with --file")
            limit = (64 if args.provider == "penpot" else 2) * MIB
            if not args.file.is_file() or args.file.stat().st_size > limit:
                parser.error("expected a regular file within the size limit")
            data, origin = args.file.read_bytes(), "file"
        else:
            origin = public_url(args.provider, args.item)
            data = fetch(args.provider, origin)
        if args.provider == "guidance":
            result = guidance(data, args.item or "")
        elif args.provider == "penpot":
            result = penpot(data)
        else:
            result = registry(args.provider, json.loads(data))
        print(json.dumps({"provider": args.provider, "source": origin, "sha256": sha256(data).hexdigest(),
                          **result}, indent=2))
    except (OSError, ValueError, zipfile.BadZipFile, KeyError, TypeError, AttributeError, csv.Error,
            RuntimeError) as error:
        parser.error(f"cannot read {args.provider} reference ({error})")


if __name__ == "__main__":
    main()
