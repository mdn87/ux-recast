"""Build a portable capacity study from sanitised slots. No network or write-back."""

import argparse
from html import escape
import json
from pathlib import Path
from string import Template


def options(case):
    """Each slot is one independent choice, never a cumulative schedule edit."""
    target = case["remove"]
    seen = set()
    rows = []
    for slot in case["slots"]:
        label, people, need = slot["label"], slot["available"], slot["need"]
        if not isinstance(label, str) or not label.strip() or label in seen:
            raise ValueError("use unique slot labels")
        seen.add(label)
        if not isinstance(people, list) or any(not isinstance(p, str) or not p.strip() for p in people):
            raise ValueError("each slot needs a list of named resources")
        if target not in people or len(set(people)) != len(people):
            raise ValueError("list each resource once, including the resource to remove")
        if need is not None and (type(need) is not int or need < 0):
            raise ValueError("need must be a non-negative integer or null")
        remaining = [p for p in people if p != target]
        rows.append(dict(label=label, remaining=remaining, need=need,
                         margin=None if need is None else len(remaining) - need))
    if not rows or case.get("start", rows[0]["label"]) not in seen:
        raise ValueError("select a valid starting slot")
    return rows


def table_row(row, start):
    margin = row["margin"]
    if margin is None:
        status, kind = "Unknown", "unknown"
    elif margin < 0:
        status, kind = f"{-margin} short", "short"
    else:
        status, kind = (f"{margin} extra" if margin else "Covered"), "enough"
    names = "".join(f"<li>{escape(n)}</li>" for n in row["remaining"])
    label = escape(row["label"])
    need = row["need"] if row["need"] is not None else "?"
    flag = ' data-start' if start == row["label"] else ''
    return (f'<tr{flag}><th scope="row">{label}</th><td><ul>{names}</ul></td>'
            f'<td>{len(row["remaining"])} / {need}</td>'
            f'<td><span class="{kind}">{status}</span></td></tr>')


def render(cases):
    if not isinstance(cases, list) or not cases:
        raise ValueError("provide at least one case")
    sections = []
    choices = []
    for i, case in enumerate(cases):
        rows = options(case)
        choices.append(f'<option value="{i}">{escape(case["name"])}</option>')
        start = case.get("start", rows[0]["label"])
        table = "".join(table_row(r, start) for r in rows)
        sections.append(f"""
        <section data-remove="{escape(case['remove'])}">
        <h1>{escape(case['question'])}</h1><p>{escape(case['context'])}</p>
        <div class="views">
        <div class="baseline">
          <h2>All options</h2>
          <table><caption>Coverage without {escape(case['remove'])}</caption>
          <thead><tr><th>Start</th><th>Remaining</th><th>Left / need</th><th>Result</th></tr></thead>
          <tbody>{table}</tbody></table>
        </div></div></section>""")
    template = Path(__file__).resolve().parents[1] / "assets" / "coverage.html"
    return Template(template.read_text(encoding="utf-8")).substitute(
        choices="".join(choices), sections="".join(sections))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("cases", type=Path)
    p.add_argument("--out", required=True, type=Path)
    args = p.parse_args()
    try:
        html = render(json.loads(args.cases.read_text(encoding="utf-8")))
        with args.out.open("x", encoding="utf-8") as stream:
            stream.write(html)
    except (ValueError, TypeError, KeyError, AttributeError, OSError) as exc:
        p.error(str(exc))
