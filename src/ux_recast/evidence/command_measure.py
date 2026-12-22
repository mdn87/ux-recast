"""Pluggable stdlib command measurer and measurement@2 contract (#9).

Executes an explicit caller-supplied JSON argv file (never a shell string, never
read from sheets, evidence, or packets) with a 60 s default timeout and 1 MiB
stdout cap. Sends only part/property IDs, surface, state, geometry, and optional
scale — expected values and tolerances are never transmitted.
"""
from __future__ import annotations

from hashlib import sha256
import json
import math
from pathlib import Path
import subprocess
import threading

from ux_recast.contracts import ContractError, SURFACE_SET
from ux_recast.docs import variables

MEASUREMENT_V1 = "ux-recast/measurement@1"
MEASUREMENT_V2 = "ux-recast/measurement@2"
REQUEST_SCHEMA = "ux-recast/measure-request@1"
DEFAULT_TIMEOUT_S = 60.0
MAX_STDOUT_BYTES = 1024 * 1024  # 1 MiB


def load_adapter_argv(argv_file: Path) -> tuple[list[str], str]:
    """Load an explicit JSON argv list and return ``(argv, sha256_hex)``."""
    path = Path(argv_file)
    raw = path.read_bytes()
    digest = sha256(raw).hexdigest()
    try:
        argv = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"adapter argv file {path} must be valid UTF-8 JSON") from exc
    if (not isinstance(argv, list) or not argv
            or not all(isinstance(item, str) and item != "" for item in argv)):
        raise ValueError("adapter argv file must contain a non-empty JSON list of non-empty strings")
    return list(argv), digest


def _is_finite_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def validate_measurement_v2(data: dict, where: str = "measurement") -> dict:
    """Validate a ``ux-recast/measurement@2`` payload strictly."""
    if not isinstance(data, dict):
        raise ContractError(where, "expected object")
    if data.get("schema") != MEASUREMENT_V2:
        raise ContractError(f"{where}.schema", f"must be {MEASUREMENT_V2}")
    conditions = data.get("conditions")
    if not isinstance(conditions, dict):
        raise ContractError(f"{where}.conditions", "expected object")
    surface = conditions.get("surface")
    if surface not in SURFACE_SET:
        raise ContractError(f"{where}.conditions.surface", f"{surface!r} not in {sorted(SURFACE_SET)}")
    driver = conditions.get("driver")
    if (not isinstance(driver, dict)
            or not isinstance(driver.get("name"), str) or not driver["name"].strip()
            or not isinstance(driver.get("version"), str) or not driver["version"].strip()):
        raise ContractError(f"{where}.conditions.driver", "expected {name, version} with non-empty strings")
    for key in ("revision", "state", "geometry", "measured_at"):
        val = conditions.get(key)
        if not isinstance(val, str) or not val.strip():
            raise ContractError(f"{where}.conditions.{key}", "missing or empty")
    if not variables.VIEWPORT.match(conditions["geometry"]):
        raise ContractError(f"{where}.conditions.geometry", "invalid geometry")
    if "scale" in conditions and conditions["scale"] is not None:
        if not _is_finite_number(conditions["scale"]) or conditions["scale"] <= 0:
            raise ContractError(f"{where}.conditions.scale", "expected positive finite number")
    parts = data.get("parts")
    if not isinstance(parts, dict):
        raise ContractError(f"{where}.parts", "expected object")
    values = data.get("values")
    if not isinstance(values, dict) or not values:
        raise ContractError(f"{where}.values", "expected non-empty object")
    for key, item in values.items():
        if not isinstance(key, str) or "." not in key:
            raise ContractError(f"{where}.values", f"invalid part.property key {key!r}")
        if not isinstance(item, dict) or set(item.keys()) != {"value", "unit"}:
            raise ContractError(f"{where}.values[{key!r}]", "expected {value, unit}")
        val, unit = item["value"], item["unit"]
        if unit not in variables.NUMERIC_UNITS:
            raise ContractError(f"{where}.values[{key!r}].unit", f"invalid numeric unit {unit!r}")
        if not _is_finite_number(val):
            raise ContractError(f"{where}.values[{key!r}].value", "expected finite number")
        if unit in variables.INTEGER_UNITS and not isinstance(val, int):
            raise ContractError(f"{where}.values[{key!r}].value", f"{unit} value must be an integer")
    return data


def _read_bounded(stream, limit: int, out_buf: bytearray, overflow: list[bool], proc: subprocess.Popen) -> None:
    try:
        while True:
            chunk = stream.read(16384)
            if not chunk:
                break
            if len(out_buf) + len(chunk) > limit:
                overflow[0] = True
                proc.kill()
                break
            out_buf.extend(chunk)
    finally:
        try:
            stream.close()
        except OSError:
            pass


def measure_command(
    argv_file: Path,
    parts: dict,
    properties: list[tuple[str, str]],
    *,
    surface: str,
    state: str,
    geometry: str,
    scale: float | None = None,
    revision: str | None = None,
    timeout_s: float = DEFAULT_TIMEOUT_S,
) -> dict:
    """Invoke an external command measurer without expected values or tolerances."""
    argv, argv_sha = load_adapter_argv(argv_file)
    request = {
        "schema": REQUEST_SCHEMA,
        "surface": surface,
        "state": state,
        "geometry": geometry,
        "parts": dict(parts),
        "properties": [[p, prop] for p, prop in properties],
    }
    if scale is not None:
        request["scale"] = scale
    if revision is not None:
        request["revision"] = revision

    proc = subprocess.Popen(
        argv,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        shell=False,
    )
    stdout_buf = bytearray()
    stderr_buf = bytearray()
    stdout_over = [False]
    stderr_over = [False]
    t_out = threading.Thread(target=_read_bounded, args=(proc.stdout, MAX_STDOUT_BYTES, stdout_buf, stdout_over, proc), daemon=True)
    t_err = threading.Thread(target=_read_bounded, args=(proc.stderr, MAX_STDOUT_BYTES, stderr_buf, stderr_over, proc), daemon=True)
    t_out.start()
    t_err.start()

    payload = (json.dumps(request, ensure_ascii=False) + "\n").encode("utf-8")
    try:
        if proc.stdin is not None:
            proc.stdin.write(payload)
            proc.stdin.flush()
            proc.stdin.close()
    except OSError:
        pass

    try:
        proc.wait(timeout=timeout_s)
    except subprocess.TimeoutExpired:
        proc.kill()
        t_out.join(timeout=2)
        t_err.join(timeout=2)
        raise ValueError(f"command measurer timed out after {timeout_s}s") from None

    t_out.join(timeout=5)
    t_err.join(timeout=5)

    if stdout_over[0]:
        raise ValueError("command measurer stdout exceeded 1 MiB cap")
    if proc.returncode != 0:
        err_tail = bytes(stderr_buf).decode("utf-8", errors="replace").strip()[-400:]
        raise ValueError(f"command measurer exited {proc.returncode}: {err_tail or 'no message'}")

    try:
        parsed = json.loads(bytes(stdout_buf).decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"command measurer returned invalid JSON: {exc}") from exc

    validate_measurement_v2(parsed)
    parsed["conditions"]["adapter_argv_sha256"] = argv_sha
    return parsed
