"""Task-based options for redesign. Only an explicit --autowork requests outside advice."""
import asyncio
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess

from . import toolkit_artifacts as art
from .toolkit_maintenance import parse_json


def _card(hit, surface, base):
    extra = next((x for x in hit.get("exercises", []) if x["title"] == hit["intent"]), None)
    example = extra or hit
    key, exercise = hit["id"], extra["id"] if extra else None
    suffix = "/" + exercise if exercise else ""
    links = {side: f"{base}#{key}/{side}{suffix}" for side in ("plain", "enhanced")} if base else {}
    return {
        "id": key, "exercise": exercise, "title": example["title"], "task": example["task"],
        "plain": example["baseline"], "enhanced": example["variation"],
        **example.get("advice", {"why": hit["reason"], "skip_when": hit["inapplicable"]}),
        "acceptance_check": example["checks"][0], "recovery": example["recovery"],
        "previews": links, "alternative": hit["alternatives"].get(surface),
        "evidence": "unmeasured",
    }


def _delegate(request):
    """Use the installed Lugos server and its supported read-only delegation adapter."""
    from .providers import lugos_autowork as provider

    server = shutil.which("lugos-mcp")
    if not server:
        return {"status": "unavailable"}
    command, args, env = provider.server_parameters([server])
    progress = {"sent": False}
    try:
        outcome = asyncio.run(provider.dispatch(command, args, env, request, 210, progress))
    except Exception:
        # A failed connection after submission may still have started a run.
        return {"status": "unknown" if progress["sent"] else "unavailable"}
    result, _ = provider.parse_result(outcome)
    return result if result and not outcome.isError else {"status": "unknown"}


def _compare(repo, cards):
    root = repo.resolve(strict=True)
    git = subprocess.run(["git", "-C", str(root), "rev-parse", "--show-toplevel"],
                         capture_output=True, text=True, encoding="utf-8")
    if git.returncode or Path(git.stdout.strip()).resolve() != root:
        raise ValueError("--autowork requires an existing Git repository root")
    # The model can select a row and side. It cannot invent advice, links or checks.
    options = [{k: card[k] for k in ("task", "plain", "enhanced", "why", "skip_when", "acceptance_check")}
               for card in cards]
    task = ("Choose the most useful first comparison for this redesign exercise. "
            "Compare the options in order, starting at 1. Prefer plain when it answers the task. "
            "Use only these synthetic catalog examples. No tools, file access, builds or further delegation. "
            'Reply only with JSON {"choice":1,"variant":"plain"} or use "enhanced" and a valid option number.\n'
            + json.dumps(options, ensure_ascii=False))
    request = {"action": "delegate", "workspace": str(root), "role": "explorer",
               "task_class_hint": "review", "required_capabilities": ["repository_read"],
               "input_modalities": ["text"],
               "task": task, "timeout_seconds": 180}
    try:
        result = _delegate(request)
    except (OSError, ValueError, TimeoutError):
        result = {"status": "unknown"}
    receipt = {k: result[k] for k in ("run_id", "selected_route", "model", "artifact_dir",
                                      "branch", "worktree", "changed_paths") if k in result}
    receipt.update(status=result.get("status") or "unknown", applied=False,
                   task_sha256=sha256(task.encode()).hexdigest())
    if (receipt["status"] != "completed" or not receipt.get("run_id") or receipt.get("worktree")
            or receipt.get("changed_paths") or not isinstance(result.get("answer"), str)):
        return receipt
    try:
        vote = parse_json(result["answer"].encode("utf-8"), "comparison")
    except ValueError:
        return receipt
    if (isinstance(vote, dict) and set(vote) == {"choice", "variant"} and type(vote["choice"]) is int
            and 1 <= vote["choice"] <= len(cards) and vote["variant"] in ("plain", "enhanced")):
        cards.insert(0, cards.pop(vote["choice"] - 1))
        receipt.update(applied=True, variant=vote["variant"])
    return receipt


def recommend(args, files, catalog, result):
    surface = args.surface
    destination = getattr(args, "out", None)
    existing = getattr(args, "gallery", None)
    repo = getattr(args, "autowork", None)
    hits = [e for e in result["matches"] if e["kind"] == "comparison"][:3]
    response = {"suggestions": [], "surface": surface, "reason": result["reason"], "warnings": []}
    if not hits:
        if result["matches"]:
            response["reason"] = "This is written guidance. Read the entry with toolkit show --view scenarios."
        return response
    base = None
    if surface == "web":
        if destination or existing:
            html = art.gallery(files, catalog)
            if destination:
                art.write_new(destination, html)
            elif art._read_regular(existing, 8 * 1024 * 1024) != html.encode():
                raise ValueError("gallery does not match this release. Use --out with a new filename.")
            base = (destination or existing).resolve().as_uri()
        else:
            base = "gallery.html"
            response["create_gallery"] = ["ux-recast", "toolkit", "gallery", "--view", "scenarios", "--out", base]
    elif destination or existing:
        raise ValueError("interactive previews require the web surface")
    cards = response["suggestions"] = [_card(e, surface, base) for e in hits]
    if repo:
        receipt = response["autowork"] = _compare(repo, cards)
        if not receipt["applied"]:
            response["warnings"].append("Kept the local order. No usable Autowork choice was confirmed.")
        if receipt["status"] == "unknown":
            response["warnings"].append("Check the Autowork run before submitting another request.")
    return response
