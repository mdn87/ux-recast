"""Render either comparison schema. Only explicit local captures may be embedded."""
from base64 import b64encode
from html import escape
from importlib import resources
import json
from pathlib import PureWindowsPath
from string import Template

from ux_recast.contracts import validate_comparison

MISSING = '<span class="unknown">Not measured</span>'
SIDES = ("before", "after")


def text(value):
    if value is None or value == "":
        return MISSING
    return escape(str(value))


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


def panel(side, label, info, root):
    if not isinstance(info, dict) or info.keys() - {"absent", "image", "note", "focus", "scroll"}:
        raise ValueError(f"invalid observation at {label} / {side}")
    if "absent" in info:
        if len(info) != 1 or not info["absent"]:
            raise ValueError("an omitted step needs only an explanation")
        body = f'<p>Step omitted · {text(info["absent"])}</p>'
    else:
        body = f'<p>{text(info.get("note"))}</p>'
        if "image" in info:
            body += image(root, info["image"], f"{label}, {side}")
        scroll = info.get("scroll")
        offset = MISSING if scroll is None else f"{text(scroll)} px"
        body += f'<footer>Focus · {text(info.get("focus"))} &nbsp; / &nbsp; Scroll · {offset}</footer>'
    return f'<div class="{side}"><h3>{side.title()}</h3>{body}</div>'


def moments(path):
    if path is None:
        return f"<p>{MISSING} · No paired captures supplied.</p>"
    rows = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(rows, list) or not rows:
        raise ValueError("provide an ordered list of named moments")
    sections = []
    for n, row in enumerate(rows, 1):
        if not isinstance(row, dict) or not isinstance(row.get("label"), str) or not row["label"].strip():
            raise ValueError(f"moment {n} needs a label")
        if row.keys() - {"label", *SIDES} or not row.keys() & set(SIDES):
            raise ValueError(f"moment {n} needs before or after")
        label = row["label"]
        panels = "".join(panel(s, label, row.get(s, {}), path.parent.resolve()) for s in SIDES)
        sections.append(f'<article><h2><b>{n:02}</b> {text(label)}</h2><div class="pair">{panels}</div></article>')
    return "".join(sections)


def check_row(check):
    if not isinstance(check, dict):
        check = {"name": check}
    cells = "".join(f"<td>{text(check.get(s))}</td>" for s in SIDES)
    return f'<tr><th scope="row">{text(check.get("name"))}</th>{cells}</tr>'


def render(source, captures=None):
    record = json.loads(source.read_text(encoding="utf-8"))
    validate_comparison(record)
    conditions = record["conditions"]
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
    conditions_list = [conditions["content"], *conditions["viewports"]]
    if "decided_by" in record:
        conditions_list.append(f"Recorded by {record['decided_by']} on {record.get('decided_at', 'unknown date')}")
    if isinstance(record.get("criteria"), dict) and isinstance(record["criteria"].get("items"), list):
        conditions_list.extend(record["criteria"].get("items", []))
    for side in SIDES:
        conditions_list.extend([conditions["revision_" + side], record[side]["flow"]])
    template = resources.files(__package__).joinpath("templates", "comparison.html").read_text(encoding="utf-8")
    return Template(template).substitute(
        task=text(record["task"]), title=text(record["task"].replace("-", " ").capitalize()),
        decision=text(record["decision"].replace("_", " ")), note=text(record.get("decision_note", " ")),
        moments=moments(captures), claims="".join(claims) or MISSING,
        checks=checks or '<tr><td colspan="3">Not measured</td></tr>', changes=changes,
        conditions="".join(f"<li>{text(v)}</li>" for v in conditions_list + limits),
    )
