"""Self-contained comparison artifacts. Verification never executes supplied code."""
from __future__ import annotations

import ctypes
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import tempfile

from .scenarios import BATU_NOTICE, V1

SCENARIOS = "explore-interactions/references/scenarios.json"
CREDITS = "explore-interactions/references/" + BATU_NOTICE
ASSETS = "tools/assets/comparisons/"
GROUPS = ("continuity", "data", "feedback", "tools", "queue", "inspection", "exercises")
ASSET_NAMES = ("library.html", "library.js", "frame.html", "runtime.js", "match.js",
               "verified-v1.json", "verified-v2.json", "verified-v3.json", *(group + ".js" for group in GROUPS))
LEGACY_FORMAT = "ux-recast/scenario-export@1"
FORMAT = "ux-recast/scenario-export@2"
SURFACES = ("web", "desktop", "mobile", "cli", "tui", "custom")


def _json(data):
    return (json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()


def _fingerprints(files):
    return {p: {"bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()}
            for p, b in sorted(files.items())}


def execution(entry, surface):
    if entry["kind"] != "comparison":
        return {"execution": "skipped", "reason": "Written guidance has no executable example."}
    if surface != "web":
        return {"execution": "skipped", "reason": "Only web examples run here. Check native behavior separately."}
    return {"execution": "web"}


def gallery(files, catalog, surface="web", *, entry=None, variant=None):
    """Render a single immutable catalog plus trusted scripts, with no external resources."""
    def asset(name):
        return files[ASSETS + name].decode("utf-8")

    data = {"catalog": catalog, "surface": surface, "variant": variant}
    if entry is not None:
        data["catalog"] = {
            "entries": [entry], "revision": catalog["revision"],
            "sources": [s for s in catalog["sources"] if s["key"] in entry["sources"]],
        }
    runtime = "\n".join(asset(name + ".js") for name in (*GROUPS, "runtime"))
    data["frame"] = asset("frame.html").replace("/*RUNTIME*/", runtime)
    app = asset("library.html").replace("/*APP*/", asset("library.js"))
    if not variant:
        app = app.replace("/*MATCH*/", asset("match.js"))
    payload = json.dumps(data, ensure_ascii=True, separators=(",", ":")).replace("<", r"\u003c")
    return app.replace("<!--DATA-->", payload)


def _payloads(files, catalog, entry, surface):
    mode = execution(entry, surface)
    title = entry["title"]
    sources = [s for s in catalog["sources"] if s["key"] in entry["sources"]]
    credits = [f"{s['key']}  {s['url']}  {s['license']}  {s['attribution']}" for s in sources]
    if catalog["schema"] == V1 and sources:
        credits.append(files[CREDITS].decode("utf-8"))
    for group in catalog.get("ledger", {}).get("references", []):
        if set(group["destinations"]).intersection(entry["sources"]):
            notice = files[CREDITS].decode("utf-8") if group["notice"] == BATU_NOTICE else group["notice"]
            if notice not in credits:
                credits.append(notice)
    details = [f"# {title}", f"Surface · {surface}", entry["task"]]
    if "advice" in entry:
        details += [entry["advice"]["why"], entry["advice"]["skip_when"]]
    if mode["execution"] == "web":
        details.append("Open plain.html or enhanced.html locally. Use Step, Play or the example controls.")
    else:
        details.append(mode["reason"])
    for key in ("baseline", "variation", "costs", "recovery", "limitations"):
        value = entry[key]
        details += ["## " + key.title(), value]
    for extra in entry.get("exercises", []):
        details += ["## " + extra["title"], extra["task"], extra["baseline"], extra["variation"],
                    extra["costs"], extra["recovery"], extra["limitations"]]
        if "advice" in extra:
            details += [extra["advice"]["why"], extra["advice"]["skip_when"]]
        if mode["execution"] == "web":
            details.append(f"Open [Plain](plain.html#{extra['id']}) or [Enhanced](enhanced.html#{extra['id']}).")
    details.append("## Alternative controls")
    for target, advice in entry["alternatives"].items():
        if surface in ("web", target):
            details.append(f"**{target}** · {advice}")
    details += ["## Evidence", entry["evidence"]["reason"]]
    details.append("Verify offline with `ux-recast toolkit verify --in PATH`. User benefit remains unmeasured.")
    result = {
        "README.md": ("\n\n".join(details) + "\n").encode(),
        "checks.json": _json(entry["checks"]),
        "states.json": _json(entry["states"]),
        "NOTICE.txt": (b"UX Recast | Apache-2.0 | https://github.com/mdn87/ux-recast\n"
                       + "\n".join(credits).encode("utf-8") + b"\n"),
    }
    for extra in entry.get("exercises", []):
        for part in ("checks", "states"):
            result[f"{extra['id']}-{part}.json"] = _json(extra[part])
    if mode["execution"] == "web":
        for side in ("plain", "enhanced"):
            result[side + ".html"] = gallery(files, catalog, surface, entry=entry, variant=side).encode()
    return result


def build(files, catalog, entry, surface):
    content = _payloads(files, catalog, entry, surface)
    legacy = catalog["schema"] == V1 or catalog["revision"] in ("1", "2")
    descriptor = {
        "schema": LEGACY_FORMAT if legacy else FORMAT, "catalog_revision": catalog["revision"], "id": entry["id"],
        "surface": surface, "variants": sorted(p[:-5] for p in content if p.endswith(".html")),
        "fixture_revision": hashlib.sha256(_json(entry)).hexdigest(),
        **execution(entry, surface), "files": _fingerprints(content),
    }
    if not legacy:
        assets = {k: files[k] for k in [CREDITS, *(ASSETS + n for n in ASSET_NAMES)] if k in files}
        release = {"catalog": catalog, "assets": _fingerprints(assets)}
        descriptor["release_sha256"] = hashlib.sha256(_json(release)).hexdigest()
        descriptor["sources"] = {s["key"]: hashlib.sha256(_json(s)).hexdigest()
                                 for s in catalog["sources"] if s["key"] in entry["sources"]}
    return {**content, "descriptor.json": _json(descriptor)}


def _check_path(path: Path):
    if ".." in path.parts or any(":" in part for part in path.parts[1 if path.anchor else 0:]):
        raise ValueError("unsafe path")
    for item in (path, *path.absolute().parents):
        try:
            st = item.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(st.st_mode) or getattr(st, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError("link in artifact path")


def _publish(source: Path, dest: Path):
    # POSIX rename can overwrite an empty directory that arrived after our check.
    if sys.platform == "win32":
        os.rename(source, dest)
        return
    libc = ctypes.CDLL(None, use_errno=True)
    if sys.platform.startswith("linux") and hasattr(libc, "renameat2"):
        rc = libc.renameat2(-100, os.fsencode(source), -100, os.fsencode(dest), 1)
    elif sys.platform == "darwin" and hasattr(libc, "renamex_np"):
        rc = libc.renamex_np(os.fsencode(source), os.fsencode(dest), 4)
    else:
        raise OSError("exclusive directory rename unavailable on this system")
    if rc:
        code = ctypes.get_errno()
        raise OSError(code, os.strerror(code), dest)


def write_new(dest, payload):
    """Build in a private sibling directory on the destination filesystem."""
    _check_path(dest)
    if dest.exists():
        raise FileExistsError(f"destination exists: {dest}")
    with tempfile.TemporaryDirectory(prefix=".ux-recast-", dir=dest.parent) as work:
        stage = Path(work) / "output"
        if isinstance(payload, str):
            stage.write_bytes(payload.encode("utf-8"))
        else:
            stage.mkdir()
            for name, body in payload.items():
                if Path(name).name != name or name in ("", ".", ".."):
                    raise ValueError("invalid artifact filename")
                (stage / name).write_bytes(body)
        _check_path(dest)
        _publish(stage, dest)


def _read_regular(path, limit):
    _check_path(path)
    if not stat.S_ISREG(path.lstat().st_mode):
        raise ValueError("expected regular file")
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError("artifact too large")
    return data


def verify(path, files, catalog):
    _check_path(path)
    if not path.is_dir():
        raise ValueError("expected an export directory")
    raw = _read_regular(path / "descriptor.json", 65536)
    desc = json.loads(raw)
    if (not isinstance(desc, dict) or desc.get("schema") not in (LEGACY_FORMAT, FORMAT)
            or desc.get("surface") not in SURFACES or not isinstance(desc.get("files"), dict)
            or not isinstance(desc.get("id"), str) or not desc.get("catalog_revision")):
        raise ValueError("invalid export descriptor")
    names = set(desc["files"])
    required = {"README.md", "checks.json", "states.json", "NOTICE.txt"}
    revision = desc["catalog_revision"]
    current = revision == catalog["revision"]
    trusted = False
    if current:
        for entry in catalog["entries"]:
            if entry["id"] == desc["id"]:
                required.update(f"{e['id']}-{part}.json" for e in entry.get("exercises", [])
                                for part in ("checks", "states"))
    elif revision in ("1", "2", "3") and ASSETS + f"verified-v{revision}.json" in files:
        # A frozen descriptor binds its release's exercise names and every member digest.
        pins = json.loads(files[ASSETS + f"verified-v{revision}.json"])
        if pins.get(desc["id"], {}).get(desc["surface"]) != hashlib.sha256(raw).hexdigest():
            raise ValueError(f"export differs from trusted v{revision} release")
        trusted = True
        required.update(name for name in names if name.endswith(("-checks.json", "-states.json")))
    if (names not in (required, required | {"plain.html", "enhanced.html"})
            or {f.name for f in path.iterdir()} != names | {"descriptor.json"}):
        raise ValueError("unexpected file set")
    payloads = {k: _read_regular(path / k, 8 * 1024 * 1024) for k in names}
    if _fingerprints(payloads) != desc["files"]:
        raise ValueError("export checksum mismatch")
    result = {"checked": sorted(names), "behavior": "unmeasured", "id": desc["id"],
              "internal_consistency": True, "export_revision": desc["catalog_revision"]}
    if trusted:
        return {**result, "status": "verified"}
    if not current:
        return {**result, "status": "unverified", "reason": "Trusted catalog revision unavailable."}
    entry = next((x for x in catalog["entries"] if x["id"] == desc["id"]), None)
    if entry is None:
        raise ValueError("unknown trusted entry")
    expected = build(files, catalog, entry, desc["surface"])
    if raw != expected.pop("descriptor.json") or payloads != expected:
        raise ValueError("export differs from trusted local reproduction")
    return {**result, "status": "verified"}
