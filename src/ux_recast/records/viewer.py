"""Render comparison@1, @2, and @3 records. Only explicit local captures may be embedded."""
from base64 import b64encode
from html import escape
from importlib import resources
import json
from pathlib import PureWindowsPath
from string import Template

from ux_recast.contracts import COMPARISON_SCHEMA_V3, validate_comparison

MISSING = '<span class="unknown">Not measured</span>'
SIDES = ("before", "after")
LEGACY_PANEL_KEYS = {"absent", "image", "note", "focus", "scroll"}
EXTENDED_PANEL_KEYS = {"text", "meta", "scroll_unit", "cursor", "marks"}
ALLOWED_PANEL_KEYS = LEGACY_PANEL_KEYS | EXTENDED_PANEL_KEYS
SCROLL_UNITS = {"px", "lines", "rows"}
MARK_KINDS = {"focus", "selection"}
MAX_TEXT_BYTES = 16384
MAX_META_KEYS = 12
EXTENDED_CSS = (
    "\npre.transcript{margin:10px 0 0;padding:12px;background:#1d2526;color:#f3f4ef;"
    "font:13px/1.45 ui-monospace,monospace;white-space:pre-wrap;overflow-wrap:anywhere;"
    "border:1px solid #cbd3cf;overflow-x:auto}"
    "\n.empty-output{color:#9aa7a5;font-style:italic}"
    '\nmark[data-kind="focus"]{background:#e6a825;color:#111;padding:0 1px}'
    '\nmark[data-kind="selection"]{background:#3b6b66;color:#fff;padding:0 1px}'
    '\nmark[data-kind="cursor"]{background:#fff;color:#111;outline:1px solid #e6a825}'
)


def text(value):
    if value is None or value == "":
        return MISSING
    return escape(str(value))


def _escape_char(ch):
    code = ord(ch)
    if code == 0x1B:
        return r"\x1b"
    if code == 0x0D:
        return r"\r"
    if code == 0x07:
        return r"\x07"
    if code < 32 and ch not in ("\n", "\t"):
        return f"\\x{code:02x}"
    if code == 127:
        return r"\x7f"
    return escape(ch)


def _validate_cursor(cursor, label, side):
    if (not isinstance(cursor, list) or len(cursor) != 2
            or any(isinstance(n, bool) or not isinstance(n, int) or n < 0 for n in cursor)):
        raise ValueError(f"invalid cursor at {label} / {side}")
    return (cursor[0], cursor[1])


def _validate_marks(marks, label, side):
    if not isinstance(marks, list):
        raise ValueError(f"invalid marks at {label} / {side}")
    out = []
    for item in marks:
        if not isinstance(item, dict) or set(item.keys()) != {"row", "col_start", "col_end", "kind"}:
            raise ValueError(f"invalid mark entry at {label} / {side}")
        row, start, end, kind = item["row"], item["col_start"], item["col_end"], item["kind"]
        if any(isinstance(n, bool) or not isinstance(n, int) for n in (row, start, end)):
            raise ValueError(f"invalid mark bounds at {label} / {side}")
        if row < 0 or start < 0 or end <= start or kind not in MARK_KINDS:
            raise ValueError(f"invalid mark bounds or kind at {label} / {side}")
        out.append((row, start, end, kind))
    return out


def _render_text_block(raw, *, cursor=None, marks=()):
    if raw == "":
        return '<pre class="transcript"><span class="empty-output">(empty output)</span></pre>'
    lines = raw.replace("\r\n", "\n").split("\n")
    rendered_lines = []
    for row_idx, line in enumerate(lines):
        row_marks = [None] * len(line)
        for m_row, start, end, kind in marks:
            if m_row == row_idx:
                for col in range(max(0, start), min(len(line), end)):
                    row_marks[col] = kind
        eol_cursor = False
        if cursor is not None and cursor[0] == row_idx:
            c_col = cursor[1]
            if 0 <= c_col < len(line):
                row_marks[c_col] = "cursor"
            elif c_col == len(line):
                eol_cursor = True
        pieces = []
        idx = 0
        while idx < len(line):
            kind = row_marks[idx]
            end = idx + 1
            while end < len(line) and row_marks[end] == kind:
                end += 1
            chunk = "".join(_escape_char(ch) for ch in line[idx:end])
            if kind is None:
                pieces.append(chunk)
            else:
                pieces.append(f'<mark data-kind="{kind}">{chunk}</mark>')
            idx = end
        if eol_cursor:
            pieces.append('<mark data-kind="cursor"> </mark>')
        rendered_lines.append("".join(pieces))
    return '<pre class="transcript">' + "\n".join(rendered_lines) + "</pre>"


def image(root, name, alt):
    # Never follow paths inferred from free-form evidence descriptions.
    if not isinstance(name, str) or PureWindowsPath(name).anchor or ":" in name:
        raise ValueError("use a relative screenshot filename")
    path = (root / name).resolve(strict=True)
    if not path.is_relative_to(root) or not path.is_file() or path.stat().st_size > 8 * 1024 * 1024:
        raise ValueError("use a local screenshot of at most 8 MiB under the moments directory")
    data = path.read_bytes()
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        kind = "png"
    elif data.startswith(b"\xff\xd8\xff"):
        kind = "jpeg"
    else:
        raise ValueError("expected a PNG or JPEG capture")
    payload = b64encode(data).decode("ascii")
    return f'<img alt="{escape(alt)}" src="data:image/{kind};base64,{payload}">'


def _panel_with_flag(side, label, info, root):
    if not isinstance(info, dict) or info.keys() - ALLOWED_PANEL_KEYS:
        raise ValueError(f"invalid observation at {label} / {side}")
    if "absent" in info:
        if len(info) != 1 or not info["absent"]:
            raise ValueError("an omitted step needs only an explanation")
        return f'<div class="{side}"><h3>{side.title()}</h3><p>Step omitted · {text(info["absent"])}</p></div>', False

    is_extended = bool(info.keys() & EXTENDED_PANEL_KEYS)
    if not is_extended:
        body = f'<p>{text(info.get("note"))}</p>'
        if "image" in info:
            body += image(root, info["image"], f"{label}, {side}")
        scroll = info.get("scroll")
        offset = MISSING if scroll is None else f"{text(scroll)} px"
        body += f'<footer>Focus · {text(info.get("focus"))} &nbsp; / &nbsp; Scroll · {offset}</footer>'
        return f'<div class="{side}"><h3>{side.title()}</h3>{body}</div>', False

    scroll_unit = info.get("scroll_unit", "px")
    if scroll_unit not in SCROLL_UNITS:
        raise ValueError(f"invalid scroll_unit at {label} / {side}")
    cursor = _validate_cursor(info["cursor"], label, side) if "cursor" in info else None
    marks = _validate_marks(info["marks"], label, side) if "marks" in info else ()
    meta = info.get("meta")
    if meta is not None:
        if not isinstance(meta, dict) or len(meta) > MAX_META_KEYS:
            raise ValueError(f"invalid meta at {label} / {side}")
        for k, v in meta.items():
            if not isinstance(k, str) or not k.strip() or not isinstance(v, (str, int, bool)):
                raise ValueError(f"invalid meta entry {k!r} at {label} / {side}")

    parts = []
    if info.get("note") is not None:
        parts.append(f'<p>{text(info.get("note"))}</p>')
    if "image" in info:
        parts.append(image(root, info["image"], f"{label}, {side}"))
    if "text" in info:
        raw_text = info["text"]
        if not isinstance(raw_text, str):
            raise ValueError(f"text must be a string at {label} / {side}")
        if len(raw_text.encode("utf-8")) > MAX_TEXT_BYTES:
            raise ValueError(f"text exceeds {MAX_TEXT_BYTES} bytes at {label} / {side}")
        parts.append(_render_text_block(raw_text, cursor=cursor, marks=marks))
    elif cursor is not None or marks:
        raise ValueError(f"cursor and marks require text at {label} / {side}")

    footer_items = []
    if info.get("focus") is not None and info.get("focus") != "":
        footer_items.append(f'Focus · {escape(str(info["focus"]))}')
    if info.get("scroll") is not None:
        footer_items.append(f'Scroll · {escape(str(info["scroll"]))} {scroll_unit}')
    if cursor is not None:
        footer_items.append(f"Cursor · {cursor[0]},{cursor[1]}")
    if meta:
        for k, v in meta.items():
            rendered_v = str(v).lower() if isinstance(v, bool) else str(v)
            footer_items.append(f"{escape(k)} · {escape(rendered_v)}")
    if footer_items:
        parts.append("<footer>" + " &nbsp; / &nbsp; ".join(footer_items) + "</footer>")
    return f'<div class="{side}"><h3>{side.title()}</h3>{"".join(parts)}</div>', True


def panel(side, label, info, root):
    html, _ = _panel_with_flag(side, label, info, root)
    return html


def _moments_with_flag(path):
    if path is None:
        return f"<p>{MISSING} · No paired captures supplied.</p>", False
    rows = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(rows, list) or not rows:
        raise ValueError("provide an ordered list of named moments")
    sections = []
    any_extended = False
    for n, row in enumerate(rows, 1):
        if not isinstance(row, dict) or not isinstance(row.get("label"), str) or not row["label"].strip():
            raise ValueError(f"moment {n} needs a label")
        if row.keys() - {"label", *SIDES} or not row.keys() & set(SIDES):
            raise ValueError(f"moment {n} needs before or after")
        label = row["label"]
        panels = []
        for s in SIDES:
            p_html, ext = _panel_with_flag(s, label, row.get(s, {}), path.parent.resolve())
            panels.append(p_html)
            any_extended = any_extended or ext
        sections.append(f'<article><h2><b>{n:02}</b> {text(label)}</h2><div class="pair">{"".join(panels)}</div></article>')
    return "".join(sections), any_extended


def moments(path):
    html, _ = _moments_with_flag(path)
    return html


def check_row(check):
    if not isinstance(check, dict):
        check = {"name": check}
    cells = "".join(f"<td>{text(check.get(s))}</td>" for s in SIDES)
    return f'<tr><th scope="row">{text(check.get("name"))}</th>{cells}</tr>'


def render(source, captures=None):
    record = json.loads(source.read_text(encoding="utf-8"))
    validate_comparison(record)
    conditions = record["conditions"]
    is_v3 = record["schema"] == COMPARISON_SCHEMA_V3
    claims = []
    for item in record["improvements"]:
        pair = "".join(f'<p><strong>{s.title()}</strong>{text(item["evidence_" + s])}</p>' for s in SIDES)
        kind = item["kind"]
        claims.append(f'<article><small class="{kind}">{text(kind.title())}</small>'
                      f'<h3>{text(item["claim"])}</h3><div class="pair">{pair}</div></article>')
    changes = "".join(f'<li>{text(c["change"])} {text(c["reason"])}</li>' for c in record["structural_changes"])
    checks = "".join(check_row(check) for check in record["verification"]["checks"])
    limits = list(record["assumptions"])
    if isinstance(record.get("limitations"), list):
        limits.extend(record["limitations"])
    if is_v3:
        env = conditions["environments"]
        conditions_list = [
            conditions["content"],
            f"Surface: {conditions['surface']}",
            f"Target: {env['target']}",
            f"Stress: {env['stress']}",
            *(f"Extra: {e}" for e in env.get("extra", [])),
        ]
    else:
        conditions_list = [conditions["content"], *conditions["viewports"]]
    if "decided_by" in record:
        conditions_list.append(f"Recorded by {record['decided_by']} on {record.get('decided_at', 'unknown date')}")
    if isinstance(record.get("criteria"), dict) and isinstance(record["criteria"].get("items"), list):
        conditions_list.extend(record["criteria"].get("items", []))
    for side in SIDES:
        conditions_list.extend([conditions["revision_" + side], record[side]["flow"]])
    moments_html, any_extended = _moments_with_flag(captures)
    template = resources.files(__package__).joinpath("templates", "comparison.html").read_text(encoding="utf-8")
    if any_extended or is_v3:
        template = template.replace("</style>", EXTENDED_CSS + "\n</style>", 1)
    return Template(template).substitute(
        task=text(record["task"]), title=text(record["task"].replace("-", " ").capitalize()),
        decision=text(record["decision"].replace("_", " ")), note=text(record.get("decision_note", " ")),
        moments=moments_html, claims="".join(claims) or MISSING,
        checks=checks or '<tr><td colspan="3">Not measured</td></tr>', changes=changes,
        conditions="".join(f"<li>{text(v)}</li>" for v in conditions_list + limits),
    )
