"""Portable cross-project behavioral checks: match, trial, qualify (#6).

Keeps remedies, visuals, selectors, and private evidence local to each project.
Shares only closed ``check@1`` definitions validated against trusted evaluators.
"""
from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
from importlib import resources
import json
from pathlib import Path
import re

from ux_recast.contracts import canonical_check_bytes, check_digest, validate_check
from ux_recast.evidence.focus_probe import (
    evaluate_focus_return,
    replay_non_web_observer_trials,
    run_predicate_challenge,
)
from ux_recast.records import comparisons, decisions, lessons

HEX64 = re.compile(r"^[0-9a-f]{64}$")
BLOCKING_DECISIONS = {
    "pending", "revise", "rejected", "reject", "keep_local", "keep_baseline",
    "insufficient_evidence", "superseded",
}
EVALUATORS = {
    "focus_returns_to_open_item": evaluate_focus_return,
}


def default_local_catalog() -> Path:
    return Path.home() / ".config" / "ux-recast" / "checks" / "v1"


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _load_catalog_dir(catalog_dir: Path, tier: str) -> list[dict]:
    index_path = catalog_dir / "index.json"
    if not index_path.is_file():
        return []
    index = json.loads(index_path.read_text(encoding="utf-8"))
    if index.get("schema") != "ux-recast/checks-index@1":
        raise ValueError(f"{index_path}: unsupported checks index schema")
    retired = set(index.get("retired") or [])
    items = []
    for digest in index.get("active") or []:
        if digest in retired:
            continue
        if not HEX64.match(str(digest)):
            raise ValueError(f"{index_path}: invalid digest {digest!r}")
        entry_path = catalog_dir / f"{digest}.json"
        if not entry_path.is_file():
            raise ValueError(f"{catalog_dir}: missing definition for active digest {digest}")
        raw = entry_path.read_bytes()
        data = json.loads(raw.decode("utf-8"))
        validate_check(data)
        actual = check_digest(data)
        if actual != digest or raw != canonical_check_bytes(data):
            raise ValueError(f"{entry_path}: check bytes do not match digest {digest}")
        items.append({"digest": digest, "tier": tier, "check": data})
    return items


def _load_builtin_catalog() -> list[dict]:
    pkg = resources.files("ux_recast").joinpath("checks", "v1")
    index_res = pkg.joinpath("index.json")
    if not index_res.is_file():
        return []
    index = json.loads(index_res.read_text(encoding="utf-8"))
    if index.get("schema") != "ux-recast/checks-index@1":
        raise ValueError("builtin checks index has unsupported schema")
    retired = set(index.get("retired") or [])
    items = []
    for digest in index.get("active") or []:
        if digest in retired:
            continue
        if not HEX64.match(str(digest)):
            raise ValueError(f"builtin checks index: invalid digest {digest!r}")
        entry_res = pkg.joinpath(f"{digest}.json")
        if not entry_res.is_file():
            raise ValueError(f"builtin checks catalog missing {digest}.json")
        raw = entry_res.read_bytes()
        data = json.loads(raw.decode("utf-8"))
        validate_check(data)
        if check_digest(data) != digest or raw != canonical_check_bytes(data):
            raise ValueError(f"builtin check {digest}.json fails canonical digest check")
        items.append({"digest": digest, "tier": "builtin", "check": data})
    return items


def match(roles, *, local_catalog: Path | None = None, include_local: bool = True) -> dict:
    """Return active built-in and optional local checks whose required roles are present."""
    role_set = {r.strip() for r in roles if isinstance(r, str) and r.strip()}
    if not role_set:
        raise ValueError("roles: supply at least one journey role")
    seen: dict[str, dict] = {}
    for entry in _load_builtin_catalog():
        seen[entry["digest"]] = entry
    if include_local:
        cat = local_catalog if local_catalog is not None else default_local_catalog()
        for entry in _load_catalog_dir(cat, "local"):
            seen.setdefault(entry["digest"], entry)
    matched = [
        entry for entry in seen.values()
        if set(entry["check"]["roles"]).issubset(role_set)
    ]
    matched.sort(key=lambda item: (item["tier"] != "builtin", item["digest"]))
    return {"roles": sorted(role_set), "matches": matched}


def _find_outcome(project: Path, outcome_id: str) -> dict:
    hits = [r for r in decisions.read(project) if r.get("id") == outcome_id and r.get("kind") == "outcome"]
    if len(hits) != 1:
        raise ValueError(f"{project}: expected exactly one Outcome with id {outcome_id!r}")
    return hits[0]


def trial(project, outcome_id: str, check_file) -> dict:
    """Validate a local Outcome and closed check@1 file; write trial artifacts locally (no shared status)."""
    root = Path(project).resolve()
    check_path = Path(check_file)
    check = json.loads(check_path.read_text(encoding="utf-8"))
    validate_check(check)
    outcome = _find_outcome(root, outcome_id)
    digest = check_digest(check)
    dest = root / ".ux-recast" / "checks" / digest
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "definition.json").write_bytes(canonical_check_bytes(check))
    record = {
        "schema": "ux-recast/check-trial@1",
        "digest": digest,
        "outcome": outcome["id"],
        "recorded_at": _now(),
        "check": check,
    }
    (dest / "trial.json").write_bytes((json.dumps(record, indent=2, sort_keys=True) + "\n").encode("utf-8"))
    return {"digest": digest, "outcome": outcome["id"], "check": check, "trial_dir": str(dest)}


def _verify_archived_manifest(root: Path, outcome: dict) -> Path:
    evidence = outcome.get("evidence")
    if not isinstance(evidence, list) or not evidence:
        raise ValueError(f"{root}: outcome {outcome['id']} has no archived evidence")
    manifest_rel = next((e for e in evidence if isinstance(e, str) and e.endswith("/manifest.json")), None)
    if not manifest_rel:
        raise ValueError(f"{root}: outcome {outcome['id']} cites no archive manifest.json")
    manifest_path = (root / manifest_rel).resolve()
    if not manifest_path.is_relative_to(root) or not manifest_path.is_file():
        raise ValueError(f"{root}: archive manifest missing at {manifest_rel}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("schema") not in {"ux-recast/evidence-archive@1", "ux-recast/check-archive@1"}:
        raise ValueError(f"{root}: unsupported archive manifest schema")
    archive_dir = manifest_path.parent
    for rel, info in (manifest.get("files") or {}).items():
        file_path = (archive_dir / rel).resolve()
        if not file_path.is_relative_to(archive_dir) or not file_path.is_file():
            raise ValueError(f"{root}: archived file missing: {rel}")
        actual = sha256(file_path.read_bytes()).hexdigest()
        if actual != info.get("sha256"):
            raise ValueError(f"{root}: archived file digest mismatch for {rel}")
    return archive_dir


def _load_archived_trace(root: Path, archive_dir: Path, outcome: dict) -> dict:
    check_meta = outcome.get("check") or {}
    trace_rel = check_meta.get("trace")
    if not isinstance(trace_rel, str) or not trace_rel.strip():
        raise ValueError(f"{root}: outcome {outcome['id']} missing check.trace path")
    # Prefer the archived copy under cited/<trace_rel> so verification uses immutable archive bytes.
    archived = (archive_dir / "cited" / trace_rel).resolve()
    if not archived.is_relative_to(archive_dir) or not archived.is_file():
        raise ValueError(f"{root}: trace {trace_rel!r} is not present in archived evidence")
    return json.loads(archived.read_text(encoding="utf-8"))


def _check_linked_decisions(root: Path, outcome: dict) -> None:
    comp_id = outcome.get("comparison")
    if comp_id:
        matches = [c for c in comparisons.read(root) if c.get("id") == comp_id]
        if not matches:
            raise ValueError(f"{root}: linked comparison {comp_id!r} not found")
        decision = matches[-1].get("decision")
        if decision in BLOCKING_DECISIONS:
            raise ValueError(f"{root}: linked comparison {comp_id!r} has non-shareable decision {decision!r}")
    dec_id = outcome.get("decision_id")
    if dec_id:
        matches = [d for d in decisions.read(root) if d.get("id") == dec_id and d.get("kind") == "decision"]
        if not matches:
            raise ValueError(f"{root}: linked decision {dec_id!r} not found")
        if matches[-1].get("decision") in BLOCKING_DECISIONS:
            raise ValueError(f"{root}: linked decision {dec_id!r} prevents sharing")


def _load_archived_json(root: Path, archive_dir: Path, rel_path: str, label: str) -> dict:
    if not isinstance(rel_path, str) or not rel_path.strip():
        raise ValueError(f"{root}: missing {label} path")
    archived = (archive_dir / "cited" / rel_path).resolve()
    if not archived.is_relative_to(archive_dir) or not archived.is_file():
        raise ValueError(f"{root}: {label} {rel_path!r} is not present in archived evidence")
    return json.loads(archived.read_text(encoding="utf-8"))


def _verify_non_web_observer_trials(root: Path, archive_dir: Path, outcome_id: str, check_meta: dict) -> dict | None:
    """For non-web outcomes, replay archived raw 3-trial observer evidence; never trust adapter booleans."""
    surface = check_meta.get("surface", "web")
    if surface == "cli":
        raise ValueError(f"{root}: outcome {outcome_id} surface 'cli' is not_applicable for focus qualification")
    if surface == "web":
        return None
    toolkit = check_meta.get("toolkit")
    build_sha = check_meta.get("observer_build_sha256")
    trials_rel = check_meta.get("observer_trials")
    if not isinstance(toolkit, str) or not toolkit.strip():
        raise ValueError(f"{root}: non-web outcome {outcome_id} missing check.toolkit")
    if not isinstance(build_sha, str) or not HEX64.match(build_sha):
        raise ValueError(f"{root}: non-web outcome {outcome_id} missing valid check.observer_build_sha256")
    if not isinstance(trials_rel, str) or not trials_rel.strip():
        raise ValueError(
            f"{root}: non-web outcome {outcome_id} lacks archived check.observer_trials (capped at advisory)"
        )
    raw_trials = _load_archived_json(root, archive_dir, trials_rel, "check.observer_trials")
    replayed = replay_non_web_observer_trials(
        raw_trials,
        expected_observer_build_sha256=build_sha,
        expected_toolkit=toolkit,
    )
    if not replayed["qualified"]:
        detail = "; ".join(replayed.get("failures") or [replayed.get("reason", "unqualified")])
        raise ValueError(f"{root}: non-web observer raw-trial replay failed for {outcome_id}: {detail}")
    return replayed


def _validate_support_outcome(root: Path, outcome_id: str, expected_digest: str | None) -> tuple[dict, str, dict, bool]:
    outcome = _find_outcome(root, outcome_id)
    if outcome.get("result") != "verified":
        raise ValueError(f"{root}: outcome {outcome_id} must have result='verified'")
    check_meta = outcome.get("check")
    if not isinstance(check_meta, dict):
        raise ValueError(f"{root}: outcome {outcome_id} missing check metadata")
    digest = check_meta.get("digest")
    if not isinstance(digest, str) or not HEX64.match(digest):
        raise ValueError(f"{root}: outcome {outcome_id} missing valid check.digest")
    if expected_digest is not None and digest != expected_digest:
        raise ValueError(f"{root}: digest mismatch ({digest} != {expected_digest})")
    for field in ("binding_sha256", "build"):
        if not isinstance(check_meta.get(field), str) or not check_meta[field].strip():
            raise ValueError(f"{root}: outcome {outcome_id} missing check.{field}")
    if check_meta.get("result") != "pass":
        raise ValueError(f"{root}: outcome {outcome_id} check.result must be 'pass'")
    challenge = check_meta.get("challenge") or {}
    pred_ch = challenge.get("predicate") if isinstance(challenge, dict) else None
    if not isinstance(pred_ch, dict) or not pred_ch.get("qualified"):
        raise ValueError(f"{root}: outcome {outcome_id} lacks qualified predicate challenge")
    _check_linked_decisions(root, outcome)
    archive_dir = _verify_archived_manifest(root, outcome)
    _verify_non_web_observer_trials(root, archive_dir, outcome_id, check_meta)
    trace = _load_archived_trace(root, archive_dir, outcome)
    # Replay trusted predicate challenge & recorded trace.
    replay_challenge = run_predicate_challenge()
    if not replay_challenge["qualified"]:
        raise ValueError("trusted predicate challenge failed on replay")
    replayed = evaluate_focus_return(trace)
    if replayed["result"] != "pass":
        raise ValueError(f"{root}: archived trace for {outcome_id} replayed as {replayed['result']!r}, not 'pass'")

    # Load definition from local trial directory and verify canonical bytes.
    def_path = root / ".ux-recast" / "checks" / digest / "definition.json"
    if not def_path.is_file():
        raise ValueError(f"{root}: missing .ux-recast/checks/{digest}/definition.json")
    definition = json.loads(def_path.read_text(encoding="utf-8"))
    validate_check(definition)
    if check_digest(definition) != digest or def_path.read_bytes() != canonical_check_bytes(definition):
        raise ValueError(f"{root}: definition bytes do not match digest {digest}")

    # Check optional linked real prior failure (at least one of the two projects must supply one).
    has_prior_failure = False
    prior_id = check_meta.get("prior_failure_outcome")
    if prior_id:
        if prior_id == outcome_id:
            raise ValueError(f"{root}: prior_failure_outcome cannot equal passing outcome")
        prior = _find_outcome(root, prior_id)
        prior_meta = prior.get("check") or {}
        if prior_meta.get("digest") != digest or prior_meta.get("result") != "fail":
            raise ValueError(f"{root}: prior_failure_outcome {prior_id} must be a 'fail' outcome for digest {digest}")
        prior_archive = _verify_archived_manifest(root, prior)
        # Replay non-web raw trials in the prior-failure branch too (#9).
        _verify_non_web_observer_trials(root, prior_archive, prior_id, prior_meta)
        prior_trace = _load_archived_trace(root, prior_archive, prior)
        if evaluate_focus_return(prior_trace)["result"] != "fail":
            raise ValueError(f"{root}: prior_failure_outcome {prior_id} trace did not replay as 'fail'")
        has_prior_failure = True

    return outcome, digest, definition, has_prior_failure


def install_local_check(definition: dict, *, local_catalog: Path | None = None) -> dict:
    """Install a closed check@1 definition into the user's local catalog without mutating site-packages."""
    validate_check(definition)
    raw = canonical_check_bytes(definition)
    digest = check_digest(definition)
    cat = local_catalog if local_catalog is not None else default_local_catalog()
    cat.mkdir(parents=True, exist_ok=True)
    entry_path = cat / f"{digest}.json"
    entry_path.write_bytes(raw)
    index_path = cat / "index.json"
    if index_path.is_file():
        index = json.loads(index_path.read_text(encoding="utf-8"))
    else:
        index = {"schema": "ux-recast/checks-index@1", "active": [], "retired": []}
    if digest not in index["active"]:
        index["active"].append(digest)
        index["active"].sort()
    index["retired"] = [d for d in index.get("retired", []) if d != digest]
    index_path.write_bytes((json.dumps(index, indent=2, sort_keys=True) + "\n").encode("utf-8"))
    return {"catalog": str(cat), "digest": digest, "path": str(entry_path)}


def qualify(
    project_a,
    outcome_a: str,
    project_b,
    outcome_b: str,
    *,
    install_local: bool = False,
    local_catalog: Path | None = None,
) -> dict:
    """Verify independent two-project support + real prior failure; write local qualification record."""
    root_a = Path(project_a).resolve()
    root_b = Path(project_b).resolve()
    id_a = lessons.verified_identity(root_a)
    id_b = lessons.verified_identity(root_b)
    if not lessons.projects_independent(id_a, id_b):
        raise ValueError(
            f"projects are not independent ({id_a['identity']} vs {id_b['identity']} share origin or root commit)"
        )
    out_a, digest, def_a, fail_a = _validate_support_outcome(root_a, outcome_a, None)
    out_b, _, def_b, fail_b = _validate_support_outcome(root_b, outcome_b, digest)
    if canonical_check_bytes(def_a) != canonical_check_bytes(def_b):
        raise ValueError("portable check bytes diverged between projects")
    if not (fail_a or fail_b):
        raise ValueError(
            "qualification requires at least one project to link a real rendered prior_failure_outcome "
            "whose archived trace replays as 'fail'"
        )
    record = {
        "schema": "ux-recast/check-qualification@1",
        "digest": digest,
        "qualified_at": _now(),
        "check": def_a,
        "support": [
            {"identity": id_a["identity"], "outcome": out_a["id"], "had_prior_failure": fail_a},
            {"identity": id_b["identity"], "outcome": out_b["id"], "had_prior_failure": fail_b},
        ],
    }
    q_path = root_a / ".ux-recast" / "checks" / digest / "qualification.json"
    q_path.write_bytes((json.dumps(record, indent=2, sort_keys=True) + "\n").encode("utf-8"))
    installed = install_local_check(def_a, local_catalog=local_catalog) if install_local else None
    return {
        "qualified": True,
        "digest": digest,
        "qualification_file": str(q_path),
        "installed_local": installed,
        "check": def_a,
    }
