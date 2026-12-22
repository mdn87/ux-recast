"""Stdlib CLI pipe capture runner (#9).

Executes an explicit step list (``ux-recast/cli-steps@1``) without a shell,
captures separate lossless stdout/stderr with bounded stream reads, records
observed ``isatty`` flags (always False for pipes), normalizes workspace-root
prefixes to ``<WORKSPACE>``, preserves tracebacks and control bytes, and writes
``transcript.json`` (``ux-recast/transcript@1``, kind ``cli``) plus one
human-readable ``<id>.txt`` per step.
"""
from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import threading
import time

STEPS_SCHEMA = "ux-recast/cli-steps@1"
TRANSCRIPT_SCHEMA = "ux-recast/transcript@1"
STEP_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
MAX_STREAM_BYTES = 1024 * 1024  # 1 MiB
MAX_TIMEOUT_S = 120.0
DEFAULT_TIMEOUT_S = 30.0


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def has_control_bytes(text: str) -> bool:
    """True if ``text`` contains C0/DEL control characters other than newline and tab."""
    return any((ord(ch) < 32 and ch not in ("\n", "\t")) or ord(ch) == 127 for ch in text)


def format_visible_controls(text: str) -> str:
    """Render control bytes as visible escape sequences while keeping tabs and newlines."""
    out = []
    for ch in text:
        code = ord(ch)
        if code == 0x1B:
            out.append(r"\x1b")
        elif code == 0x0D:
            out.append(r"\r")
        elif code == 0x07:
            out.append(r"\x07")
        elif code < 32 and ch not in ("\n", "\t"):
            out.append(f"\\x{code:02x}")
        elif code == 127:
            out.append(r"\x7f")
        else:
            out.append(ch)
    return "".join(out)


def _normalize_workspace(text: str, workspace: Path | None) -> str:
    if workspace is None:
        return text
    resolved = workspace.resolve()
    raw_str = str(resolved)
    variants = sorted(
        {raw_str, raw_str.replace("\\", "\\\\"), resolved.as_posix()},
        key=len,
        reverse=True,
    )
    for prefix in variants:
        if prefix:
            text = text.replace(prefix, "<WORKSPACE>")
    return text


def _validate_steps(doc: dict) -> list[dict]:
    if not isinstance(doc, dict) or doc.get("schema") != STEPS_SCHEMA:
        raise ValueError(f"steps file must have schema {STEPS_SCHEMA!r}")
    steps = doc.get("steps")
    if not isinstance(steps, list) or not steps:
        raise ValueError("steps must be a non-empty list")
    seen: set[str] = set()
    validated = []
    for index, step in enumerate(steps):
        if not isinstance(step, dict):
            raise ValueError(f"steps[{index}] must be an object")
        allowed = {"id", "argv", "stdin", "env", "cwd", "timeout_s"}
        extra = sorted(set(step.keys()) - allowed)
        if extra:
            raise ValueError(f"steps[{index}].{extra[0]}: unknown key")
        sid = step.get("id")
        if not isinstance(sid, str) or not STEP_ID_RE.match(sid) or sid in seen:
            raise ValueError(f"steps[{index}].id must be a unique safe identifier")
        seen.add(sid)
        argv = step.get("argv")
        if (not isinstance(argv, list) or not argv
                or not all(isinstance(part, str) and part != "" for part in argv)):
            raise ValueError(f"steps[{index}].argv must be a non-empty list of non-empty strings (no shell string)")
        stdin = step.get("stdin")
        if stdin is not None and not isinstance(stdin, str):
            raise ValueError(f"steps[{index}].stdin must be a string")
        env = step.get("env")
        if env is not None:
            if not isinstance(env, dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in env.items()):
                raise ValueError(f"steps[{index}].env must map strings to strings")
        cwd = step.get("cwd")
        if cwd is not None and (not isinstance(cwd, str) or not cwd.strip()):
            raise ValueError(f"steps[{index}].cwd must be a non-empty string")
        timeout_s = step.get("timeout_s", DEFAULT_TIMEOUT_S)
        if isinstance(timeout_s, bool) or not isinstance(timeout_s, (int, float)) or not (0 < timeout_s <= MAX_TIMEOUT_S):
            raise ValueError(f"steps[{index}].timeout_s must be between 0 and {MAX_TIMEOUT_S}")
        validated.append({
            "id": sid,
            "argv": list(argv),
            "stdin": stdin,
            "env": dict(env) if env is not None else {},
            "cwd": cwd,
            "timeout_s": float(timeout_s),
        })
    return validated


def _kill_process(proc: subprocess.Popen) -> None:
    if proc.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/T", "/F", "/PID", str(proc.pid)],
            capture_output=True, check=False,
        )
    else:
        proc.kill()
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()


def _read_bounded(stream, limit: int, out_buf: bytearray, overflow_flag: list[bool], proc: subprocess.Popen) -> None:
    try:
        while True:
            chunk = stream.read(16384)
            if not chunk:
                break
            if len(out_buf) + len(chunk) > limit:
                overflow_flag[0] = True
                _kill_process(proc)
                break
            out_buf.extend(chunk)
    finally:
        try:
            stream.close()
        except OSError:
            pass


def _resolve_cwd(cwd_spec: str | None, workspace: Path | None) -> tuple[Path, tempfile.TemporaryDirectory | None]:
    if cwd_spec is None:
        td = tempfile.TemporaryDirectory(prefix="ux-recast-cli-")
        return Path(td.name).resolve(), td
    if workspace is None:
        raise ValueError("step cwd requires --workspace to enforce containment")
    ws = workspace.resolve(strict=True)
    target = (ws / cwd_spec).resolve(strict=True)
    if not target.is_relative_to(ws) or not target.is_dir():
        raise ValueError(f"step cwd {cwd_spec!r} must resolve to a directory inside workspace")
    return target, None


def _render_step_text(record: dict) -> str:
    lines = [
        f"step: {record['id']}",
        f"argv: {json.dumps(record['argv'], ensure_ascii=False)}",
        f"env_overrides: {json.dumps(record['env'], sort_keys=True, ensure_ascii=False)}",
        f"isatty: stdin={record['isatty']['stdin']} stdout={record['isatty']['stdout']} stderr={record['isatty']['stderr']}",
        f"exit_code: {record['exit_code']} timed_out: {record['timed_out']} duration_ms: {record['duration_ms']}",
        f"has_control_bytes: stdout={record['stdout_has_control_bytes']} stderr={record['stderr_has_control_bytes']}",
    ]
    if record["stdin"] is not None:
        lines.append("--- stdin ---")
        lines.append(format_visible_controls(record["stdin"]))
    lines.append("--- stdout ---")
    lines.append(format_visible_controls(record["stdout"]) if record["stdout"] != "" else "(empty output)")
    lines.append("--- stderr ---")
    lines.append(format_visible_controls(record["stderr"]) if record["stderr"] != "" else "(empty output)")
    return "\n".join(lines) + "\n"


def capture_cli(steps_path: Path, out_dir: Path, *, workspace: Path | None = None) -> dict:
    """Execute ``steps_path`` without a shell and write ``transcript.json`` + per-step ``<id>.txt`` files."""
    steps_path = Path(steps_path)
    out_dir = Path(out_dir)
    doc = json.loads(steps_path.read_text(encoding="utf-8"))
    steps = _validate_steps(doc)
    ws = Path(workspace).resolve(strict=True) if workspace is not None else None

    out_dir.mkdir(parents=True, exist_ok=True)
    results = []
    written_files = []

    for step in steps:
        cwd, temp_ctx = _resolve_cwd(step["cwd"], ws)
        try:
            env = {**os.environ, **step["env"]}
            started = time.monotonic()
            proc = subprocess.Popen(
                step["argv"],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                cwd=str(cwd),
                env=env,
                shell=False,
            )
            stdout_buf = bytearray()
            stderr_buf = bytearray()
            stdout_over = [False]
            stderr_over = [False]
            t_out = threading.Thread(
                target=_read_bounded,
                args=(proc.stdout, MAX_STREAM_BYTES, stdout_buf, stdout_over, proc),
                daemon=True,
            )
            t_err = threading.Thread(
                target=_read_bounded,
                args=(proc.stderr, MAX_STREAM_BYTES, stderr_buf, stderr_over, proc),
                daemon=True,
            )
            t_out.start()
            t_err.start()

            def _feed_stdin():
                try:
                    if proc.stdin is not None:
                        if step["stdin"] is not None:
                            proc.stdin.write(step["stdin"].encode("utf-8"))
                            proc.stdin.flush()
                        proc.stdin.close()
                except OSError:
                    pass

            t_in = threading.Thread(target=_feed_stdin, daemon=True)
            t_in.start()

            timed_out = False
            try:
                proc.wait(timeout=step["timeout_s"])
            except subprocess.TimeoutExpired:
                timed_out = True
                _kill_process(proc)

            t_in.join(timeout=2)
            t_out.join(timeout=5)
            t_err.join(timeout=5)
            duration_ms = int(round((time.monotonic() - started) * 1000))

            if stdout_over[0]:
                raise ValueError(f"step {step['id']}: stdout exceeded 1 MiB cap")
            if stderr_over[0]:
                raise ValueError(f"step {step['id']}: stderr exceeded 1 MiB cap")

            # Normalize OS CRLF line endings to LF while preserving bare CR (e.g. leaked spinners) and other controls.
            stdout_raw = bytes(stdout_buf).decode("utf-8", errors="replace").replace("\r\n", "\n")
            stderr_raw = bytes(stderr_buf).decode("utf-8", errors="replace").replace("\r\n", "\n")
            stdout_text = _normalize_workspace(stdout_raw, ws)
            stderr_text = _normalize_workspace(stderr_raw, ws)
            record = {
                "id": step["id"],
                "argv": [_normalize_workspace(a, ws) for a in step["argv"]],
                "env": step["env"],
                "stdin": step["stdin"],
                "stdout": stdout_text,
                "stderr": stderr_text,
                "stdout_has_control_bytes": has_control_bytes(stdout_text),
                "stderr_has_control_bytes": has_control_bytes(stderr_text),
                "exit_code": None if timed_out else proc.returncode,
                "duration_ms": duration_ms,
                "timed_out": timed_out,
                "isatty": {"stdin": False, "stdout": False, "stderr": False},
            }
            step_file = out_dir / f"{step['id']}.txt"
            step_file.write_text(_render_step_text(record), encoding="utf-8", newline="\n")
            written_files.append(str(step_file))
            results.append(record)
        finally:
            if temp_ctx is not None:
                temp_ctx.cleanup()

    transcript = {
        "schema": TRANSCRIPT_SCHEMA,
        "kind": "cli",
        "captured_at": _now(),
        "steps": results,
    }
    transcript_path = out_dir / "transcript.json"
    transcript_path.write_text(
        json.dumps(transcript, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    return {
        "schema": TRANSCRIPT_SCHEMA,
        "kind": "cli",
        "transcript": str(transcript_path),
        "step_files": written_files,
        "steps": len(results),
    }
