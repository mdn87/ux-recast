"""Build or verify ``src/ux_recast/skill_data/`` from the canonical repo sources.

Run ``python scripts/sync_skill_data.py`` to refresh packaged skill resources,
or ``python scripts/sync_skill_data.py --check`` in CI/tests to guarantee zero drift.
"""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from ux_recast.scenarios import BATU_NOTICE, uses_batu, validate
from ux_recast.toolkit_artifacts import ASSET_NAMES
from ux_recast.toolkit_maintenance import parse_json

DEST = ROOT / "src" / "ux_recast" / "skill_data"
TOOL_FORMAT = 1
GITHUB_BASE = "https://github.com/mdn87/ux-recast/blob/main/docs/"


def _lf(path: Path) -> bytes:
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"expected a regular source file: {path}")
    return path.read_bytes().replace(b"\r\n", b"\n")


def compatibility_view(patterns: dict, catalog: dict) -> bytes:
    """Keep original recipe text and stable order, but share IDs, titles and families."""
    by_id = {entry["id"]: entry["legacy"] for entry in catalog["entries"] if "legacy" in entry}
    projected = []
    for pattern in patterns["patterns"]:
        legacy = by_id.pop(pattern["id"], None)
        if not legacy:
            raise ValueError(f"missing or duplicate comparison for {pattern['id']}")
        projected.append({**pattern, "name": legacy["title"], "family": legacy["family"]})
    if by_id:
        raise ValueError("missing legacy recipe: " + ", ".join(sorted(by_id)))
    view = {**patterns, "patterns": projected}
    return (json.dumps(view, ensure_ascii=False, indent=2) + "\n").encode()


def _extract_redesign_references(text: str) -> str:
    start = text.index("## Redesign method references")
    rest = text[start:]
    match = re.search(r"\n## (?!Redesign method references)", rest)
    section = rest[:match.start()].rstrip() if match else rest.rstrip()
    section = section.replace(
        "(plans/redesign-first.md)",
        f"({GITHUB_BASE}plans/redesign-first.md)",
    )
    return "# Redesign method references\n\n" + section + "\n"


def _adapt_improve_ux(text: str) -> str:
    text = text.replace("`docs/playbook-improve-ux.md`", "`references/playbook-improve-ux.md`")
    text = text.replace("`docs/REFERENCES.md`", "`references/redesign-references.md`")
    text = text.replace("`skills/improve-ux/references/surfaces.md`", "`references/surfaces.md`")
    return text


def _adapt_playbook(text: str) -> str:
    replacements = [
        ("](plans/redesign-first.md)", f"]({GITHUB_BASE}plans/redesign-first.md)"),
        ("](evidence/interaction-experiments.md)", f"]({GITHUB_BASE}evidence/interaction-experiments.md)"),
        ("](../skills/improve-ux/SKILL.md)", "](../SKILL.md)"),
        ("](../skills/improve-ux/references/surfaces.md)", "](surfaces.md)"),
        ("](../skills/explore-interactions/SKILL.md)", "](../../explore-interactions/SKILL.md)"),
        ("](../skills/explore-interactions/references/tools.md)", "](../../explore-interactions/references/tools.md)"),
        ("](REFERENCES.md#redesign-method-references)", "](redesign-references.md)"),
    ]
    for old, new in replacements:
        text = text.replace(old, new)
    return text


def _adapt_tools(text: str) -> str:
    text = text.replace(
        "The [reader](../scripts/design_reference.py) uses Python 3.11+ and the standard library. Run commands from the skill directory.",
        "Run the bundled Python 3.11+ standard-library reader from your target project directory via `ux-recast skills tool reference -- ...`.",
    )
    text = text.replace("python scripts/design_reference.py ", "ux-recast skills tool reference -- ")
    return text


def _adapt_examples(text: str) -> str:
    text = text.replace(
        "Use the [coverage sketch](../scripts/coverage_sketch.py) with [its HTML template](../assets/coverage.html) when comparing independent choices that remove one resource for a slot. From the skill directory run `python scripts/coverage_sketch.py cases.json --out study.html`.",
        "Use the bundled coverage sketch helper when comparing independent choices that remove one resource for a slot. From your target project directory run `ux-recast skills tool coverage -- cases.json --out study.html`.",
    )
    return text


def expected_files(root: Path = ROOT) -> dict[str, bytes]:
    """Return {logical_posix_path: exact_lf_bytes} for the allowlisted skill bundle."""
    improve_md = _adapt_improve_ux(_lf(root / "skills/improve-ux/SKILL.md").decode("utf-8"))
    playbook_md = _adapt_playbook(_lf(root / "docs/playbook-improve-ux.md").decode("utf-8"))
    refs_md = _extract_redesign_references(_lf(root / "docs/REFERENCES.md").decode("utf-8"))
    tools_md = _adapt_tools(_lf(root / "skills/explore-interactions/references/tools.md").decode("utf-8"))
    examples_md = _adapt_examples(_lf(root / "skills/explore-interactions/references/examples.md").decode("utf-8"))

    files: dict[str, bytes] = {
        "explore-interactions/SKILL.md": _lf(root / "skills/explore-interactions/SKILL.md"),
        "explore-interactions/agents/openai.yaml": _lf(root / "skills/explore-interactions/agents/openai.yaml"),
        "explore-interactions/references/examples.md": examples_md.encode("utf-8"),
        "explore-interactions/references/tools.md": tools_md.encode("utf-8"),
        "improve-ux/SKILL.md": improve_md.encode("utf-8"),
        "improve-ux/references/playbook-improve-ux.md": playbook_md.encode("utf-8"),
        "improve-ux/references/redesign-references.md": refs_md.encode("utf-8"),
        "improve-ux/references/surfaces.md": _lf(root / "skills/improve-ux/references/surfaces.md"),
        "improve-ux/templates/brief.md": _lf(root / "templates/brief.md"),
        "improve-ux/templates/comparison.example.json": _lf(root / "templates/comparison.example.json"),
        "improve-ux/templates/comparison-cli.example.json": _lf(root / "templates/comparison-cli.example.json"),
        "improve-ux/templates/flows.md": _lf(root / "templates/flows.md"),
        "tools/assets/coverage.html": _lf(root / "skills/explore-interactions/assets/coverage.html"),
        "tools/scripts/coverage_sketch.py": _lf(root / "skills/explore-interactions/scripts/coverage_sketch.py"),
        "tools/scripts/design_reference.py": _lf(root / "skills/explore-interactions/scripts/design_reference.py"),
    }
    # Only named, first-party examples enter the executable preview.
    source = root / "skills/explore-interactions"
    catalog = _lf(source / "references/toolkit.json")
    files["tools/assets/gallery.html"] = _lf(source / "assets/gallery.html")
    references = "explore-interactions/references/"
    files[references + "scenarios.json"] = _lf(source / "references/scenarios.json")
    scenarios = parse_json(files[references + "scenarios.json"], "scenarios.json")
    validate(scenarios)
    if uses_batu(scenarios):
        license_text = _lf(source / "references" / BATU_NOTICE)
        pin = scenarios["provenance"]["license_pin"]
        if len(license_text) != pin["bytes"] or sha256(license_text).hexdigest() != pin["sha256"]:
            raise ValueError("Batu license does not match the reviewed source")
        files[references + BATU_NOTICE] = license_text
    projected = compatibility_view(json.loads(catalog), scenarios)
    if projected != catalog:
        raise ValueError("legacy titles or families drifted from the scenario catalog")
    files[references + "toolkit.json"] = projected
    comparisons = source / "assets/comparisons"
    if comparisons.is_symlink() or {p.name for p in comparisons.iterdir()} != set(ASSET_NAMES):
        raise ValueError("comparison assets differ from the first-party inventory")
    for name in ASSET_NAMES:
        path = comparisons / name
        if not path.is_file() or path.is_symlink() or not path.resolve().is_relative_to(source.resolve()):
            raise ValueError(f"unsafe comparison asset: {name}")
        files[f"tools/assets/comparisons/{name}"] = _lf(path)
    for entry in json.loads(catalog)["patterns"]:
        key = entry["id"]
        if not re.fullmatch(r"[a-z][a-z0-9-]*", key) or f"tools/assets/toolkit/{key}.html" in files:
            raise ValueError(f"invalid or duplicate toolkit ID: {key!r}")
        rel = f"assets/toolkit/{key}.html"
        files[f"tools/{rel}"] = _lf(source / rel)
    _check_links(files)
    return files


def _check_links(files: dict[str, bytes]) -> None:
    keys = set(files.keys())
    broken = []
    for rel, raw in sorted(files.items()):
        if not rel.endswith(".md"):
            continue
        text = raw.decode("utf-8")
        base = Path(rel).parent
        for m in re.finditer(r"\[[^\]]+\]\(([^)]+)\)", text):
            target = m.group(1)
            if target.startswith(("http://", "https://", "#")):
                continue
            target_path = target.split("#", 1)[0]
            # Normalize relative POSIX path safely without hitting disk.
            parts: list[str] = []
            for part in (base / target_path).parts:
                if part in ("", "."):
                    continue
                if part == "..":
                    if not parts:
                        broken.append((rel, target))
                        parts = ["__ESCAPE__"]
                        break
                    parts.pop()
                else:
                    parts.append(part)
            resolved = "/".join(parts)
            if resolved not in keys:
                broken.append((rel, target))
    if broken:
        details = ", ".join(f"{src} -> {dst}" for src, dst in broken)
        raise ValueError(f"unresolved relative links in skill_data: {details}")


def build_manifest(files: dict[str, bytes]) -> bytes:
    manifest = {
        "files": {
            rel: {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}
            for rel, raw in sorted(files.items())
        },
        "schema": "ux-recast/skill-bundle@1",
        "tool_format": TOOL_FORMAT,
    }
    return json.dumps(manifest, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def sync(dest: Path = DEST, *, check: bool = False) -> bool:
    files = expected_files()
    all_files = {
        **files,
        "manifest.json": build_manifest(files),
        "__init__.py": b'"""Packaged self-contained skill files and helper tools (#7)."""\n',
    }
    if check:
        if not dest.is_dir():
            print(f"MISSING: {dest}", file=sys.stderr)
            return False
        actual_rel = {
            p.relative_to(dest).as_posix()
            for p in dest.rglob("*")
            if p.is_file() and "__pycache__" not in p.parts and not p.name.endswith(".pyc")
        }
        expected_rel = set(all_files.keys())
        if actual_rel != expected_rel:
            print(f"FILE SET MISMATCH: extra={sorted(actual_rel - expected_rel)} missing={sorted(expected_rel - actual_rel)}", file=sys.stderr)
            return False
        for rel, expected_raw in sorted(all_files.items()):
            actual_raw = (dest / rel).read_bytes().replace(b"\r\n", b"\n")
            if actual_raw != expected_raw:
                print(f"DRIFT: {rel}", file=sys.stderr)
                return False
        return True

    # Remove stale files inside dest (except __pycache__) before writing fresh allowlist.
    if dest.exists():
        for existing in sorted(dest.rglob("*"), reverse=True):
            if existing.is_file() and "__pycache__" not in existing.parts:
                rel = existing.relative_to(dest).as_posix()
                if rel not in all_files:
                    existing.unlink()
    for rel, raw in sorted(all_files.items()):
        out = dest / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(raw)
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify src/ux_recast/skill_data matches sources")
    args = parser.parse_args()
    ok = sync(check=args.check)
    if args.check and not ok:
        return 1
    print("skill_data verified" if args.check else "skill_data updated")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
