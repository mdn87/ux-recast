"""Portable self-contained skill sync, offline diagnostics, and tool runner (#7).

Installs ``improve-ux`` and ``explore-interactions`` directly from the packaged
``ux_recast.skill_data`` resources into Codex/Antigravity (``.agents/skills/``)
and Claude Code (``.claude/skills/``) with zero runtime shell hops for reading
skills, advisory minor/patch drift detection, shadow checking, and safe updates.
"""
from __future__ import annotations

from hashlib import sha256
from importlib import metadata, resources
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

from ux_recast.cycle.control import locked

TOOL_FORMAT = 1
LOCK_SCHEMA = "ux-recast/skills-lock@1"
SUPPORTED_SKILLS = ("improve-ux", "explore-interactions")
CLIENTS = (
    {"id": "codex", "dest_root": ".agents/skills"},
    {"id": "antigravity", "dest_root": ".agents/skills"},
    {"id": "claude-code", "dest_root": ".claude/skills"},
)
DEST_ROOTS = (".agents/skills", ".claude/skills")
ALLOWED_TOOLS = {
    "coverage": "tools/scripts/coverage_sketch.py",
    "reference": "tools/scripts/design_reference.py",
}
TEXT_EXTENSIONS = {".md", ".yaml", ".yml", ".json", ".txt", ".html", ".js"}


def installed_version() -> str:
    try:
        return metadata.version("ux-recast")
    except metadata.PackageNotFoundError:
        return "0.0.0.dev0"


def _sha256_bytes(data: bytes) -> str:
    return sha256(data).hexdigest()


def _normalize_text(data: bytes, rel_path: str) -> bytes:
    if Path(rel_path).suffix.lower() in TEXT_EXTENSIONS:
        return data.replace(b"\r\n", b"\n")
    return data


def _read_resource_bytes(rel: str) -> bytes:
    node = resources.files("ux_recast.skill_data")
    for part in rel.split("/"):
        node = node.joinpath(part)
    if not node.is_file():
        raise ValueError(f"missing packaged skill resource: {rel}")
    return node.read_bytes()


def load_bundle() -> dict:
    """Load and hash-verify the packaged ``ux_recast.skill_data`` bundle."""
    manifest_raw = _read_resource_bytes("manifest.json").replace(b"\r\n", b"\n")
    manifest = json.loads(manifest_raw.decode("utf-8"))
    if manifest.get("schema") != "ux-recast/skill-bundle@1":
        raise ValueError("unsupported skill bundle manifest schema")
    if manifest.get("tool_format") != TOOL_FORMAT:
        raise ValueError(f"unsupported skill bundle tool_format: {manifest.get('tool_format')!r}")
    entries = manifest.get("files")
    if not isinstance(entries, dict) or not entries:
        raise ValueError("empty skill bundle manifest")
    seen_lower: set[str] = set()
    files: dict[str, bytes] = {}
    for rel, info in sorted(entries.items()):
        if not isinstance(rel, str) or rel.startswith("/") or ".." in Path(rel).parts or "\\" in rel:
            raise ValueError(f"invalid logical path in manifest: {rel!r}")
        low = rel.casefold()
        if low in seen_lower:
            raise ValueError(f"case-colliding logical path in manifest: {rel!r}")
        seen_lower.add(low)
        raw = _normalize_text(_read_resource_bytes(rel), rel)
        if len(raw) != info.get("bytes") or _sha256_bytes(raw) != info.get("sha256"):
            raise ValueError(f"packaged skill resource corrupted: {rel}")
        files[rel] = raw
    canonical_manifest = json.dumps(manifest, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return {
        "version": installed_version(),
        "tool_format": TOOL_FORMAT,
        "bundle_digest": _sha256_bytes(canonical_manifest),
        "manifest": manifest,
        "files": files,
    }


def _inject_provenance(skill_md: bytes, *, skill: str, version: str, tool_format: int, digest: str) -> bytes:
    text = skill_md.decode("utf-8").replace("\r\n", "\n")
    marker = f"<!-- ux-recast-managed: skill={skill} version={version} tool_format={tool_format} bundle=sha256:{digest} -->\n"
    match = re.match(r"^---\n.*?\n---\n", text, flags=re.S)
    if not match:
        raise ValueError(f"{skill}/SKILL.md: missing YAML frontmatter")
    end = match.end()
    return (text[:end] + marker + text[end:]).encode("utf-8")


def render_skill_files(bundle: dict) -> dict[str, bytes]:
    """Return all destination-relative file bytes for both managed client roots."""
    rendered: dict[str, bytes] = {}
    for skill in SUPPORTED_SKILLS:
        prefix = f"{skill}/"
        skill_entries = {rel[len(prefix):]: raw for rel, raw in bundle["files"].items() if rel.startswith(prefix)}
        if "SKILL.md" not in skill_entries:
            raise ValueError(f"bundle missing {skill}/SKILL.md")
        skill_entries["SKILL.md"] = _inject_provenance(
            skill_entries["SKILL.md"],
            skill=skill,
            version=bundle["version"],
            tool_format=bundle["tool_format"],
            digest=bundle["bundle_digest"],
        )
        for dest_root in DEST_ROOTS:
            for sub_rel, raw in sorted(skill_entries.items()):
                rendered[f"{dest_root}/{skill}/{sub_rel}"] = raw
    return rendered


def _git_toplevel(path: Path) -> Path | None:
    proc = subprocess.run(
        ["git", "-C", str(path), "rev-parse", "--show-toplevel"],
        capture_output=True, text=True, encoding="utf-8",
    )
    if proc.returncode != 0 or not proc.stdout.strip():
        return None
    return Path(proc.stdout.strip()).resolve()


def resolve_target(*, scope: str = "project", project: Path | None = None, home: Path | None = None) -> dict:
    """Resolve the managed root, lockfile path, and scope metadata without touching disk."""
    if scope not in {"project", "user"}:
        raise ValueError(f"scope: expected 'project' or 'user', got {scope!r}")
    resolved_home = (home if home is not None else Path.home()).resolve()
    if scope == "user":
        if project is not None:
            raise ValueError("--project cannot be combined with --scope user")
        lock_path = resolved_home / ".config" / "ux-recast" / "skills.lock.json"
        sync_lock = resolved_home / ".config" / "ux-recast" / "skills.sync.lock"
        recovery_path = resolved_home / ".config" / "ux-recast" / "skills.recovery.json"
        return {
            "scope": "user",
            "root": resolved_home,
            "home": resolved_home,
            "lock_path": lock_path,
            "sync_lock": sync_lock,
            "recovery_path": recovery_path,
        }
    cwd = Path.cwd().resolve()
    target = project.resolve() if project is not None else cwd
    if not target.is_dir():
        raise ValueError(f"project directory does not exist: {target}")
    git_root = _git_toplevel(target)
    if git_root is None:
        raise ValueError(
            f"{target}: not inside a Git repository; use --scope user for cross-project installation"
        )
    if project is None and cwd != git_root:
        raise ValueError(
            f"nested directory inside Git repository; run from the repo root ({git_root}) or pass --project PATH"
        )
    if project is not None and target != git_root:
        raise ValueError(f"--project must name the Git repository root ({git_root})")
    return {
        "scope": "project",
        "root": git_root,
        "home": resolved_home,
        "lock_path": git_root / ".ux-recast" / "skills.lock.json",
        "sync_lock": git_root / ".ux-recast" / "skills.sync.lock",
        "recovery_path": git_root / ".ux-recast" / "skills.recovery.json",
    }


def _check_safe_path(root: Path, rel: str) -> Path:
    """Verify no component along ``root / rel`` escapes ``root`` via symlink or junction."""
    cur = root
    for part in Path(rel).parts:
        if part in ("", ".", ".."):
            raise ValueError(f"unsafe relative path: {rel!r}")
        cur = cur / part
        if cur.is_symlink():
            raise ValueError(f"symlink or junction refused at target path: {rel}")
        if cur.exists() and not cur.resolve().is_relative_to(root):
            raise ValueError(f"path alias escapes managed root: {rel}")
    return cur


def _load_lock(lock_path: Path) -> tuple[dict | None, str | None]:
    if not lock_path.exists():
        return None, None
    try:
        data = json.loads(lock_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return None, f"corrupt lock record: {exc}"
    if not isinstance(data, dict) or data.get("schema") != LOCK_SCHEMA:
        return None, "unsupported or corrupt lock record schema"
    if not isinstance(data.get("files"), dict):
        return None, "corrupt lock record: missing files map"
    return data, None


def _file_matches_hash(path: Path, expected_sha: str, rel: str) -> bool:
    if not path.is_file():
        return False
    raw = _normalize_text(path.read_bytes(), rel)
    return _sha256_bytes(raw) == expected_sha


def _managed_skill_dirs() -> list[str]:
    return [f"{dest_root}/{skill}" for dest_root in DEST_ROOTS for skill in SUPPORTED_SKILLS]


def detect_shadows(*, scope: str, root: Path, home: Path) -> list[dict]:
    """Check higher-priority and alternate client skill/command roots for same-name shadowing."""
    shadows: list[dict] = []
    if scope == "project":
        candidates = [
            (".agent/skills/{name}", "antigravity", "alternate Antigravity workspace root"),
            ("_agents/skills/{name}", "antigravity", "alternate Antigravity workspace root"),
            ("_agent/skills/{name}", "antigravity", "alternate Antigravity workspace root"),
            (".claude/commands/{name}.md", "claude-code", "legacy Claude command with same name"),
        ]
        for pattern, client, note in candidates:
            for skill in SUPPORTED_SKILLS:
                rel = pattern.format(name=skill)
                if (root / rel).exists():
                    shadows.append({"client": client, "skill": skill, "target": rel, "note": note})
    # Check user-level higher-priority / alternate roots in both scopes.
    user_candidates = [
        (".gemini/config/skills/{name}", "antigravity", "Antigravity global root takes priority over ~/.agents/skills"),
        (".codex/skills/{name}", "codex", "Codex user root alongside ~/.agents/skills"),
        (".claude/commands/{name}.md", "claude-code", "user-level Claude command with same name"),
    ]
    for pattern, client, note in user_candidates:
        for skill in SUPPORTED_SKILLS:
            rel = pattern.format(name=skill)
            if (home / rel).exists():
                shadows.append({"client": client, "skill": skill, "target": f"~/{rel}", "note": note})
    return shadows


def _plan_sync(target: dict, bundle: dict, *, update: bool) -> dict:
    root = target["root"]
    lock_path = target["lock_path"]
    desired = render_skill_files(bundle)
    lock, lock_err = _load_lock(lock_path)
    actions: list[dict] = []
    conflicts: list[dict] = []

    if target["recovery_path"].exists():
        conflicts.append({"target": target["recovery_path"].name, "reason": "interrupted sync recovery record present"})
    if lock_err:
        conflicts.append({"target": lock_path.name, "reason": lock_err})

    # Same-scope legacy Claude commands block sync so prior forwarders are never silently shadowed or overwritten.
    for skill in SUPPORTED_SKILLS:
        cmd_rel = f".claude/commands/{skill}.md"
        if (root / cmd_rel).exists():
            conflicts.append({"target": cmd_rel, "reason": f"same-name legacy Claude command exists ({cmd_rel})"})

    managed_files = (lock or {}).get("files") if isinstance((lock or {}).get("files"), dict) else {}
    lock_bundle = (lock or {}).get("bundle_digest")
    lock_version = (lock or {}).get("version")

    # Detect unexpected extra files inside managed skill directories.
    desired_set = set(desired.keys())
    for dir_rel in _managed_skill_dirs():
        try:
            dpath = _check_safe_path(root, dir_rel)
        except ValueError as exc:
            conflicts.append({"target": dir_rel, "reason": str(exc)})
            continue
        if dpath.exists():
            if not dpath.is_dir():
                conflicts.append({"target": dir_rel, "reason": "non-directory exists at managed skill path"})
                continue
            for item in sorted(dpath.rglob("*")):
                rel = item.relative_to(root).as_posix()
                if item.is_symlink():
                    conflicts.append({"target": rel, "reason": "symlink or junction inside managed skill directory"})
                    continue
                if item.is_file() and rel not in desired_set and rel not in managed_files:
                    conflicts.append({"target": rel, "reason": "unmanaged file inside managed skill directory"})

    # Check stale managed files to remove on update (if a future release drops a file).
    obsolete = sorted(set(managed_files.keys()) - desired_set)
    for rel in obsolete:
        try:
            path = _check_safe_path(root, rel)
        except ValueError as exc:
            conflicts.append({"target": rel, "reason": str(exc)})
            continue
        if path.exists() and not _file_matches_hash(path, managed_files[rel], rel):
            conflicts.append({"target": rel, "reason": "locally modified managed file would be removed"})
        elif path.exists():
            if not update:
                conflicts.append({"target": rel, "reason": "bundle changed; rerun with --update"})
            else:
                actions.append({"action": "remove", "target": rel})

    for rel, expected_raw in sorted(desired.items()):
        try:
            path = _check_safe_path(root, rel)
        except ValueError as exc:
            conflicts.append({"target": rel, "reason": str(exc)})
            continue
        expected_sha = _sha256_bytes(expected_raw)
        if not path.exists():
            if rel in managed_files and not update and lock_bundle != bundle["bundle_digest"]:
                conflicts.append({"target": rel, "reason": "managed file missing and bundle changed; pass --update"})
            else:
                actions.append({"action": "create", "target": rel, "sha256": expected_sha})
            continue
        if not path.is_file():
            conflicts.append({"target": rel, "reason": "non-file exists at target"})
            continue
        if _file_matches_hash(path, expected_sha, rel) and rel in managed_files:
            actions.append({"action": "unchanged", "target": rel, "sha256": expected_sha})
            continue
        if rel not in managed_files:
            conflicts.append({"target": rel, "reason": "unmanaged handwritten file exists at target"})
            continue
        if not _file_matches_hash(path, managed_files[rel], rel):
            conflicts.append({"target": rel, "reason": "locally modified managed file; refusing to overwrite"})
            continue
        # File matches lock hash, differs from new bundle.
        if not update:
            conflicts.append({
                "target": rel,
                "reason": f"installed release ({bundle['version']}) differs from synced lock ({lock_version}); rerun with --update",
            })
        else:
            actions.append({"action": "update", "target": rel, "sha256": expected_sha})

    return {
        "scope": target["scope"],
        "version": bundle["version"],
        "tool_format": bundle["tool_format"],
        "bundle_digest": bundle["bundle_digest"],
        "consumers": CLIENTS,
        "actions": actions,
        "conflicts": conflicts,
        "desired": desired,
        "previous_lock": lock,
    }


def sync_skills(
    *,
    scope: str = "project",
    project: Path | None = None,
    home: Path | None = None,
    dry_run: bool = False,
    update: bool = False,
) -> dict:
    """Plan and optionally apply self-contained skill sync across Codex, Antigravity, and Claude Code."""
    target = resolve_target(scope=scope, project=project, home=home)
    bundle = load_bundle()
    plan = _plan_sync(target, bundle, update=update)
    result = {
        "scope": plan["scope"],
        "version": plan["version"],
        "tool_format": plan["tool_format"],
        "bundle_digest": plan["bundle_digest"],
        "dry_run": dry_run,
        "applied": False,
        "actions": plan["actions"],
        "conflicts": plan["conflicts"],
        "shadows": detect_shadows(scope=target["scope"], root=target["root"], home=target["home"]),
        "exit_code": 1 if plan["conflicts"] else 0,
    }
    if plan["conflicts"] or dry_run:
        return result

    needs_write = any(a["action"] in {"create", "update", "remove"} for a in plan["actions"]) or not target["lock_path"].exists()
    if not needs_write:
        result["applied"] = True
        return result

    root = target["root"]
    target["sync_lock"].parent.mkdir(parents=True, exist_ok=True)
    with locked(target["sync_lock"]):
        # Re-plan inside lock to catch concurrent edits.
        plan2 = _plan_sync(target, bundle, update=update)
        if plan2["conflicts"]:
            result["conflicts"] = plan2["conflicts"]
            result["exit_code"] = 1
            return result
        desired = plan2["desired"]
        recovery = {
            "schema": "ux-recast/skills-recovery@1",
            "previous_lock": plan2["previous_lock"],
            "backups": {},
            "created": [],
        }
        backup_dir = target["recovery_path"].parent / ".skills-recovery-backups"
        staged: list[tuple[Path, Path, str]] = []
        try:
            # Stage all new/updated files beside their destinations first.
            for act in plan2["actions"]:
                if act["action"] not in {"create", "update"}:
                    continue
                rel = act["target"]
                dst = _check_safe_path(root, rel)
                dst.parent.mkdir(parents=True, exist_ok=True)
                tmp = dst.parent / f".{dst.name}.ux-recast.stage"
                tmp.write_bytes(desired[rel])
                staged.append((tmp, dst, rel))
                if act["action"] == "update" and dst.exists():
                    backup_dir.mkdir(parents=True, exist_ok=True)
                    bfile = backup_dir / f"{_sha256_bytes(rel.encode())}.bak"
                    shutil.copyfile(dst, bfile)
                    recovery["backups"][rel] = bfile.name
                elif act["action"] == "create":
                    recovery["created"].append(rel)

            target["recovery_path"].write_bytes((json.dumps(recovery, indent=2, sort_keys=True) + "\n").encode("utf-8"))

            for tmp, dst, _ in staged:
                os.replace(tmp, dst)

            for act in plan2["actions"]:
                if act["action"] == "remove":
                    p = _check_safe_path(root, act["target"])
                    if p.exists():
                        p.unlink()

            lock_doc = {
                "bundle_digest": bundle["bundle_digest"],
                "files": {rel: _sha256_bytes(raw) for rel, raw in sorted(desired.items())},
                "schema": LOCK_SCHEMA,
                "skills": list(SUPPORTED_SKILLS),
                "tool_format": bundle["tool_format"],
                "version": bundle["version"],
            }
            lock_tmp = target["lock_path"].parent / ".skills.lock.json.stage"
            lock_tmp.write_bytes((json.dumps(lock_doc, indent=2, sort_keys=True) + "\n").encode("utf-8"))
            os.replace(lock_tmp, target["lock_path"])
        except Exception:
            for tmp, _, _ in staged:
                if tmp.exists():
                    tmp.unlink()
            raise
        finally:
            if target["lock_path"].exists():
                if target["recovery_path"].exists():
                    target["recovery_path"].unlink()
                if backup_dir.exists():
                    shutil.rmtree(backup_dir, ignore_errors=True)

    result["applied"] = True
    return result


def doctor(
    *,
    scope: str = "project",
    project: Path | None = None,
    home: Path | None = None,
    strict: bool = False,
) -> dict:
    """Offline read-only diagnostics for packaged skill bundle, synced files, and shadows."""
    target = resolve_target(scope=scope, project=project, home=home)
    checks_out: list[dict] = []
    bundle = None
    try:
        bundle = load_bundle()
    except ValueError as exc:
        checks_out.append({
            "code": "bundle_invalid",
            "severity": "error",
            "target": "ux_recast/skill_data",
            "message": str(exc),
            "suggestion": "Reinstall ux-recast from a verified wheel.",
        })

    root = target["root"]
    if target["recovery_path"].exists():
        checks_out.append({
            "code": "recovery_needed",
            "severity": "error",
            "target": target["recovery_path"].name,
            "message": "An interrupted skills sync left a recovery record.",
            "suggestion": "Inspect the managed skill folders and restore or remove the recovery record before re-running sync.",
        })

    lock, lock_err = _load_lock(target["lock_path"])
    if lock_err:
        checks_out.append({
            "code": "unreadable",
            "severity": "error",
            "target": target["lock_path"].name,
            "message": lock_err,
            "suggestion": "Repair or remove the corrupt lock file and re-run ux-recast skills sync.",
        })
    elif lock is None:
        checks_out.append({
            "code": "missing",
            "severity": "error",
            "target": target["lock_path"].name,
            "message": "Skills have not been synced for this scope.",
            "suggestion": f"Run `ux-recast skills sync --scope {scope}`.",
        })
    elif bundle is not None:
        if lock.get("tool_format") != bundle["tool_format"]:
            checks_out.append({
                "code": "incompatible_tool",
                "severity": "error",
                "target": target["lock_path"].name,
                "message": f"Synced tool_format={lock.get('tool_format')} does not match installed tool_format={bundle['tool_format']}.",
                "suggestion": f"Run `ux-recast skills sync --scope {scope} --update`.",
            })
        elif lock.get("version") != bundle["version"] or lock.get("bundle_digest") != bundle["bundle_digest"]:
            checks_out.append({
                "code": "version_drift",
                "severity": "error" if strict else "advisory",
                "target": target["lock_path"].name,
                "message": f"Synced release ({lock.get('version')}) differs from installed release ({bundle['version']}); skills remain usable.",
                "suggestion": f"Run `ux-recast skills sync --scope {scope} --update` when ready.",
            })

        managed_files = lock.get("files") or {}
        per_dest_ok = {dest: True for dest in DEST_ROOTS}
        for rel, expected_sha in sorted(managed_files.items()):
            dest = next((d for d in DEST_ROOTS if rel.startswith(d + "/")), None)
            try:
                path = _check_safe_path(root, rel)
            except ValueError as exc:
                if dest:
                    per_dest_ok[dest] = False
                checks_out.append({
                    "code": "unreadable",
                    "severity": "error",
                    "target": rel,
                    "message": str(exc),
                    "suggestion": "Remove the out-of-scope symlink/junction.",
                })
                continue
            if not path.is_file():
                if dest:
                    per_dest_ok[dest] = False
                checks_out.append({
                    "code": "missing",
                    "severity": "error",
                    "target": rel,
                    "message": "Managed skill file is missing.",
                    "suggestion": f"Run `ux-recast skills sync --scope {scope}`.",
                })
            elif not _file_matches_hash(path, expected_sha, rel):
                if dest:
                    per_dest_ok[dest] = False
                checks_out.append({
                    "code": "modified",
                    "severity": "error",
                    "target": rel,
                    "message": "Managed skill file was modified locally.",
                    "suggestion": "Revert the local edit or replace it intentionally before updating.",
                })

        for dest, ok in per_dest_ok.items():
            if ok:
                checks_out.append({
                    "code": "files_ok",
                    "severity": "ok",
                    "target": dest,
                    "message": "All managed files match the lock record.",
                    "suggestion": "",
                })

    for sh in detect_shadows(scope=target["scope"], root=root, home=target["home"]):
        checks_out.append({
            "code": "shadow_risk",
            "severity": "error" if strict else "advisory",
            "target": sh["target"],
            "message": f"{sh['client']}: {sh['note']} may shadow managed skill {sh['skill']!r}.",
            "suggestion": "Remove or rename the alternate skill/command if you intend to use the synced release.",
        })

    has_error = any(c["severity"] == "error" for c in checks_out)
    clients = [
        {
            "client": c["id"],
            "destination": c["dest_root"],
            "discovery": "unverified",
            "files_status": "ok" if any(
                ch["code"] == "files_ok" and ch["target"] == c["dest_root"] for ch in checks_out
            ) else "action_needed",
        }
        for c in CLIENTS
    ]
    return {
        "scope": target["scope"],
        "installed_version": bundle["version"] if bundle else installed_version(),
        "tool_format": TOOL_FORMAT,
        "bundle_digest": bundle["bundle_digest"] if bundle else None,
        "strict": strict,
        "checks": checks_out,
        "clients": clients,
        "exit_code": 1 if has_error else 0,
    }


def run_tool(tool_name: str, tool_argv: list[str]) -> int:
    """Execute one of the two allowlisted bundled helper scripts in the caller's working directory."""
    if tool_name not in ALLOWED_TOOLS:
        raise ValueError(f"tool: expected one of {', '.join(sorted(ALLOWED_TOOLS))}, got {tool_name!r}")
    bundle = load_bundle()
    # Materialize tools/ into a temp directory if package is zipped, preserving scripts/ + assets/ layout.
    with tempfile.TemporaryDirectory(prefix="ux-recast-tool-") as td:
        base = Path(td)
        for rel, raw in bundle["files"].items():
            if rel.startswith("tools/"):
                out = base / rel
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(raw)
        script = base / ALLOWED_TOOLS[tool_name]
        argv = list(tool_argv)
        if argv and argv[0] == "--":
            argv = argv[1:]
        proc = subprocess.run([sys.executable, "-I", str(script), *argv], cwd=Path.cwd())
        return proc.returncode
