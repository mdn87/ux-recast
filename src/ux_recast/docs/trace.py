"""Mechanical traceability check for a sheet, and hardened seeded mutations (S6.7; T-18; #9).

``trace`` re-checks every value that can be checked without judgement:

- ``token``, ``css-literal``, and ``accepted`` values are re-read from git at the recorded
  revision and matched via ``variables.literal_holds``;
- ``source-literal`` values (#9) are re-read from git and matched strictly on the stripped full
  pinned line via ``variables.source_literal_holds``; if the pinned line drifted and the template
  matches more than one line in the file, the delta is reported as ``unresolved``;
- ``rendered`` values are re-measured under their recorded conditions (Playwright for web, or an
  explicit caller-supplied ``command_measurer`` for non-web with pinned ``adapter_argv_sha256``);
- formulas are recomputed.

``sensitivity`` requires a clean, fully measured baseline, an unchanged control pass, fixed
baseline measurement conditions across mutation comparisons, attributed catches (expected code +
delta kind or field-specific validation refusal), and ``caught == seeded > 0`` across every
applicable mutation class (``value``, ``line``, ``literal``, ``formula``, ``neighbor-numeric``,
``unit-swap``, ``geometry``). Adapter crashes, NaN/missing readings, stale conditions, and
unrelated ``ContractError``s invalidate the run instead of counting as catches.
"""
import ast
import copy
import math
import random
import re
import subprocess

from ux_recast.contracts import ContractError
from ux_recast.docs import variables

READ_SOURCES = {"token", "css-literal", "source-literal", "accepted"}
_UNIT_SWAPS = {
    "px": "pt", "pt": "px",
    "dp": "sp", "sp": "dp", "dip": "sp",
    "cells": "cols", "cols": "rows", "rows": "cells",
    "em": "rem", "rem": "em",
    "ms": "s", "s": "ms",
    "%": "px", "deg": "ratio", "ratio": "px",
}
_EXPECTED_KINDS = {
    "value": {"source", "rendered", "formula", "unresolved"},
    "neighbor-numeric": {"source", "unresolved"},
    "line": {"source", "unresolved"},
    "literal": {"source", "unresolved"},
    "formula": {"formula"},
    "unit-swap": {"source", "unit", "rendered", "unresolved"},
    "geometry": {"conditions"},
}
_ALLOWED_CONTRACT_FIELDS = {
    "literal": ("literal", "template", "unit_basis"),
    "formula": ("formula",),
    "unit-swap": ("unit", "template", "unit_basis", "value"),
    "geometry": ("viewport",),
}


class SourceReader:
    """Reads ``file`` at ``revision`` from a git repository, with a cache."""

    def __init__(self, repo):
        self.repo, self.cache = repo, {}

    def lines(self, revision, path):
        key = (revision, path)
        if key not in self.cache:
            done = subprocess.run(["git", "-C", str(self.repo), "show", f"{revision}:{path}"], capture_output=True)
            self.cache[key] = done.stdout.decode("utf-8").splitlines() if done.returncode == 0 else None
        return self.cache[key]

    def line(self, revision, path, number):
        all_lines = self.lines(revision, path)
        if all_lines is None:
            return None
        return all_lines[number - 1] if 1 <= number <= len(all_lines) else None


def _delta(entry, kind, detail):
    return {"code": entry["code"], "name": entry["name"], "kind": kind, "detail": detail}


def _finite(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def trace(entries, *, reader, measurer=None, explanations=None,
          adapter_argv_sha256=None, expected_adapter_argv_sha256=None):
    """Check ``entries``; ``measurer(rendered_entries) -> {code: (value_or_reading, conditions)}``."""
    if expected_adapter_argv_sha256 is not None and adapter_argv_sha256 != expected_adapter_argv_sha256:
        raise ContractError(
            "measurement.adapter_argv_sha256",
            f"stale_adapter: supplied argv digest {adapter_argv_sha256!r} != sheet {expected_adapter_argv_sha256!r}",
        )
    explanations = explanations or {}
    variables.validate_table(entries)
    codes = {entry["code"]: entry for entry in entries}
    checked, deltas, remainder, unmeasured = [], [], [], []
    rendered = [e for e in entries if e["source"] == "rendered" and e["value"] != variables.TBD]
    measured = measurer(rendered) if (measurer and rendered) else {}
    for entry in entries:
        if entry["value"] == variables.TBD:
            remainder.append({"code": entry["code"], "reason": "unresolved; nothing to check"})
            continue
        if "formula" in entry:
            try:
                result = variables.evaluate(entry["formula"], codes)
            except ContractError as error:
                deltas.append(_delta(entry, "formula", str(error)))
            else:
                if not math.isclose(result, entry["value"], abs_tol=max(1e-6, entry.get("tolerance", 0) or 0)):
                    deltas.append(_delta(entry, "formula", f"{entry['formula']} = {variables.format_number(result)}, recorded {entry['value']}"))
        source = entry["source"]
        if source == "source-literal":
            text = reader.line(entry["revision"], entry["file"], entry["line"])
            if text is None:
                deltas.append(_delta(entry, "source", f"{entry['file']}:{entry['line']} not readable at {entry['revision']}"))
            elif not variables.source_literal_holds(entry, text):
                all_lines = reader.lines(entry["revision"], entry["file"]) or []
                structural_hits = [
                    idx + 1 for idx, candidate in enumerate(all_lines)
                    if variables.source_literal_slot(entry["template"], candidate) is not None
                ]
                if len(structural_hits) > 1:
                    deltas.append(_delta(
                        entry,
                        "unresolved",
                        f"{entry['file']}:{entry['line']} drifted and template matched duplicate anchors on lines {structural_hits}",
                    ))
                else:
                    deltas.append(_delta(
                        entry,
                        "source",
                        f"{entry['file']}:{entry['line']} at {entry['revision'][:8]} does not match "
                        f"{entry['template']!r} with {variables.display(entry)}",
                    ))
            checked.append(entry["code"])
        elif source in READ_SOURCES:
            text = reader.line(entry["revision"], entry["file"], entry["line"])
            if text is None:
                deltas.append(_delta(entry, "source", f"{entry['file']}:{entry['line']} not readable at {entry['revision']}"))
            elif not variables.literal_holds(entry, text):
                deltas.append(_delta(entry, "source", f"{entry['file']}:{entry['line']} at {entry['revision'][:8]} does not hold "
                                                      f"{entry['literal']!r} with {variables.display(entry)}"))
            checked.append(entry["code"])
        elif source == "rendered":
            if entry["code"] not in measured:
                unmeasured.append(entry["code"])
                continue
            raw_reading, conditions = measured[entry["code"]]
            if entry.get("driver") == "command":
                if isinstance(raw_reading, dict):
                    value, obs_unit = raw_reading.get("value"), raw_reading.get("unit")
                else:
                    value, obs_unit = raw_reading, None
                if not _finite(value):
                    deltas.append(_delta(entry, "invalid_reading", f"{entry['part']} {entry['property']} returned non-finite {value!r}"))
                elif conditions.get("geometry") != entry["viewport"] or (
                    conditions.get("state") is not None and conditions.get("state") != entry["state"]
                ) or (
                    entry.get("scale") is not None and conditions.get("scale") != entry["scale"]
                ):
                    deltas.append(_delta(
                        entry,
                        "conditions",
                        f"re-measured under geometry={conditions.get('geometry')!r} state={conditions.get('state')!r} "
                        f"scale={conditions.get('scale')!r}, recorded viewport={entry['viewport']!r} "
                        f"state={entry['state']!r} scale={entry.get('scale')!r}",
                    ))
                elif obs_unit is not None and obs_unit != entry["unit"]:
                    deltas.append(_delta(entry, "unit", f"measured unit {obs_unit!r}, recorded {entry['unit']!r}"))
                elif abs(value - entry["value"]) > entry["tolerance"]:
                    deltas.append(_delta(
                        entry,
                        "rendered",
                        f"{entry['part']} {entry['property']} measured {value}, recorded {entry['value']} ±{entry['tolerance']}",
                    ))
            else:
                value = raw_reading
                expected = (entry["engine"], entry["viewport"], entry["device_pixel_ratio"])
                observed = (conditions["engine"], conditions["viewport"], conditions["device_pixel_ratio"])
                if not _finite(value):
                    deltas.append(_delta(entry, "invalid_reading", f"{entry['part']} {entry['property']} returned non-finite {value!r}"))
                elif observed != expected:
                    deltas.append(_delta(entry, "conditions", f"re-measured under {observed}, recorded under {expected}"))
                elif abs(value - entry["value"]) > entry["tolerance"]:
                    deltas.append(_delta(entry, "rendered", f"{entry['part']} {entry['property']} measured {value}, "
                                                            f"recorded {entry['value']} ±{entry['tolerance']}"))
            checked.append(entry["code"])
        else:
            remainder.append({"code": entry["code"], "reason": f"proposed: {entry['proposal']}"})
    for item in deltas:
        if item["code"] in explanations:
            item["explained"] = explanations[item["code"]]
    unexplained = [item for item in deltas if "explained" not in item]
    return {"checked": len(set(checked)), "deltas": deltas, "unexplained": len(unexplained), "remainder": remainder,
            "unmeasured": unmeasured, "passed": not unexplained and not unmeasured}


def _shifted(entry, rng):
    value, unit = entry["value"], entry["unit"]
    if unit == "color":
        digits = "0123456789abcdef"
        text = value.lower()
        position = rng.randrange(1, len(text))
        return text[:position] + digits[(digits.index(text[position]) + 7) % 16] + text[position + 1:]
    if unit == "keyword":
        return value + "-x"
    step = max(2, int((entry.get("tolerance") or 0) * 4 + 1)) if isinstance(value, int) else max(2.0, (entry.get("tolerance") or 0) * 4 + 1)
    shifted = value + step if rng.random() < 0.5 or value - step < 0 else value - step
    return int(shifted) if isinstance(value, int) else round(shifted, 3)


def _neighbor_numeric_variants(value):
    """Return concrete neighbor-numeric variants: ±1, ×10, prepended digit, appended digit."""
    variants = []
    if isinstance(value, int):
        candidates = [value + 1, value - 1 if value > 0 else value + 2, value * 10 if value != 0 else 10]
        digits = str(abs(value))
        sign = -1 if value < 0 else 1
        candidates.append(sign * int("1" + digits))
        candidates.append(sign * int(digits + "0"))
    else:
        candidates = [round(value + 1, 3), round(value - 1, 3), round(value * 10, 3)]
        text = variables.format_number(abs(value))
        sign = -1 if value < 0 else 1
        candidates.append(sign * float("1" + text))
        candidates.append(sign * float(text + "1"))
    for cand in candidates:
        if cand != value and cand not in variants:
            variants.append(cand)
    return variants


def _mutated_geometry(viewport):
    if viewport == "any":
        return None
    m_cols = re.fullmatch(r"(\d{2,4})cols", viewport)
    if m_cols:
        n = int(m_cols.group(1))
        return f"{n + 8}cols"
    m_box = re.fullmatch(r"(\d{2,5})x(\d{2,5})([a-z]*)", viewport)
    if m_box:
        w, h, unit = int(m_box.group(1)), int(m_box.group(2)), m_box.group(3)
        return f"{w + 10}x{h}{unit}"
    return None


def _build_mutation(entries, index, kind, rng, variant=None):
    mutated = copy.deepcopy(entries)
    entry = mutated[index]
    if kind == "value":
        entry["value"] = _shifted(entry, rng)
        entry.pop("formula", None)
    elif kind == "neighbor-numeric":
        entry["value"] = variant if variant is not None else _neighbor_numeric_variants(entry["value"])[0]
        entry.pop("formula", None)
    elif kind == "line":
        entry["line"] += rng.choice((-1, 1)) if entry["line"] > 1 else 1
    elif kind == "literal":
        if entry["source"] == "source-literal":
            tmpl = entry["template"]
            entry["template"] = "x" + tmpl if not tmpl.startswith("x") else "y" + tmpl
        else:
            lit = entry["literal"]
            entry["literal"] = lit.replace("{}", "{} ", 1) if not lit.endswith("{}") else "x" + lit
    elif kind == "formula":
        entry["value"] = _shifted(entry, rng)
    elif kind == "unit-swap":
        swapped = _UNIT_SWAPS.get(entry["unit"])
        if swapped is None:
            return None
        entry["unit"] = swapped
        if swapped in variables.INTEGER_UNITS and isinstance(entry["value"], float):
            entry["value"] = int(round(entry["value"]))
        entry.pop("formula", None)
    elif kind == "geometry":
        new_geo = _mutated_geometry(entry["viewport"])
        if new_geo is None:
            return None
        entry["viewport"] = new_geo
    else:
        return None
    return {"code": entry["code"], "index": index, "kind": kind, "entries": mutated}


def mutations(entries, count, *, seed=0):
    """Up to ``count`` copies of ``entries``, exercising every applicable mutation class."""
    rng = random.Random(seed)
    by_class: dict[str, list[tuple[int, str, object]]] = {}

    def add(cls_name, item):
        by_class.setdefault(cls_name, []).append(item)

    for index, entry in enumerate(entries):
        if entry["value"] == variables.TBD:
            continue
        src = entry["source"]
        if src in READ_SOURCES:
            add("value", (index, "value", None))
            add("line", (index, "line", None))
            add("literal", (index, "literal", None))
            if _finite(entry["value"]) and entry["unit"] not in {"color", "keyword"}:
                for variant in _neighbor_numeric_variants(entry["value"]):
                    add("neighbor-numeric", (index, "neighbor-numeric", variant))
            if entry["unit"] in _UNIT_SWAPS:
                add("unit-swap", (index, "unit-swap", None))
        if src == "rendered":
            add("value", (index, "value", None))
            if entry["viewport"] != "any":
                add("geometry", (index, "geometry", None))
            if entry.get("driver") == "command" and entry["unit"] in _UNIT_SWAPS:
                add("unit-swap", (index, "unit-swap", None))
        if "formula" in entry:
            add("formula", (index, "formula", None))

    for items in by_class.values():
        rng.shuffle(items)

    # Guarantee every applicable class gets at least one seed before filling the remaining budget.
    chosen = []
    class_names = sorted(by_class)
    for cls_name in class_names:
        if by_class[cls_name] and len(chosen) < count:
            chosen.append(by_class[cls_name].pop())
    remainder = [item for cls_name in class_names for item in by_class[cls_name]]
    rng.shuffle(remainder)
    chosen.extend(remainder[: max(0, count - len(chosen))])

    seeded = []
    for index, kind, variant in chosen:
        built = _build_mutation(entries, index, kind, rng, variant=variant)
        if built is not None:
            seeded.append(built)
    return seeded


def _fixed_condition_measurer(baseline_entries, measurer):
    """Wrap ``measurer`` so geometry mutations never retarget the live observer."""
    if measurer is None:
        return None
    baseline_by_code = {
        e["code"]: copy.deepcopy(e)
        for e in baseline_entries
        if e["source"] == "rendered" and e["value"] != variables.TBD
    }

    def run(rendered_entries):
        fixed_request = [
            baseline_by_code.get(e["code"], e)
            for e in rendered_entries
        ]
        return measurer(fixed_request)

    return run


def _formula_references_code(formula, code):
    try:
        tree = ast.parse(formula.replace("·", "*").replace("÷", "/").replace("−", "-"), mode="eval")
    except SyntaxError:
        return False
    return any(isinstance(node, ast.Name) and node.id == code for node in ast.walk(tree))


def _is_attributed_contract_error(error, entries, index, code, kind):
    """True only when ``error`` is causally attributable to mutating ``entries[index]`` with ``kind``."""
    expected_prefix = f"variables[{index}]."
    allowed_fields = _ALLOWED_CONTRACT_FIELDS.get(kind, ())
    if error.field.startswith(expected_prefix) and any(
        error.field.endswith("." + f) for f in allowed_fields
    ):
        return True
    if kind in {"value", "neighbor-numeric"}:
        m = re.fullmatch(r"variables\[(\d+)\]\.formula", error.field)
        if m:
            dep_idx = int(m.group(1))
            if 0 <= dep_idx < len(entries) and "formula" in entries[dep_idx]:
                if _formula_references_code(entries[dep_idx]["formula"], code):
                    return True
    return False


def sensitivity(entries, count, *, reader, measurer=None, seed=0):
    """Run hardened sensitivity: clean baseline, attributed catches, fixed conditions, unchanged control."""
    invalid_reasons = []
    try:
        baseline = trace(entries, reader=reader, measurer=measurer)
    except Exception as exc:
        return {
            "seeded": 0, "caught": 0, "missed": [{"reason": f"baseline failed: {exc}"}],
            "results": [], "per_class": {}, "invalid_reasons": [f"baseline error: {exc}"],
            "passed": False,
        }
    if not baseline["passed"] or baseline["deltas"] or baseline["unmeasured"]:
        reason = (
            f"baseline is not clean and fully measured (deltas={len(baseline['deltas'])}, "
            f"unmeasured={baseline['unmeasured']})"
        )
        return {
            "seeded": 0, "caught": 0, "missed": [{"reason": reason}],
            "results": [], "per_class": {}, "invalid_reasons": [reason],
            "passed": False,
        }

    fixed_measurer = _fixed_condition_measurer(entries, measurer)
    seeds = mutations(entries, count, seed=seed)
    if not seeds:
        reason = "no mutations seeded (caught == seeded > 0 required)"
        return {
            "seeded": 0, "caught": 0, "missed": [{"reason": reason}],
            "results": [], "per_class": {}, "invalid_reasons": [reason],
            "passed": False,
        }

    results = []
    per_class: dict[str, dict[str, int]] = {}
    for mutation in seeds:
        code = mutation["code"]
        kind = mutation["kind"]
        index = mutation["index"]
        stats = per_class.setdefault(kind, {"seeded": 0, "caught": 0})
        stats["seeded"] += 1
        caught = False
        note = ""
        try:
            report = trace(mutation["entries"], reader=reader, measurer=fixed_measurer)
        except ContractError as error:
            if _is_attributed_contract_error(error, entries, index, code, kind):
                caught = True
                note = f"attributed refusal on {error.field}"
            else:
                invalid_reasons.append(f"{code}/{kind}: unrelated ContractError on {error.field}: {error}")
                note = f"unrelated ContractError on {error.field}"
        except Exception as exc:
            invalid_reasons.append(f"{code}/{kind}: adapter or runtime error: {exc}")
            note = f"runtime error: {exc}"
        else:
            bad_readings = [d for d in report["deltas"] if d["kind"] == "invalid_reading"]
            if bad_readings or report["unmeasured"]:
                invalid_reasons.append(
                    f"{code}/{kind}: invalid/missing reading (invalid={len(bad_readings)}, unmeasured={report['unmeasured']})"
                )
                note = "invalid or missing reading"
            else:
                expected_kinds = _EXPECTED_KINDS[kind]
                matched = [
                    d for d in report["deltas"]
                    if d["code"] == code and d["kind"] in expected_kinds
                ]
                if matched:
                    caught = True
                    note = f"delta {matched[0]['kind']}"
                else:
                    note = f"missed (deltas={[(d['code'], d['kind']) for d in report['deltas']]})"
        if caught:
            stats["caught"] += 1
        results.append({"code": code, "kind": kind, "caught": caught, "detail": note})

    # Unmutated control pass after mutations.
    try:
        control = trace(entries, reader=reader, measurer=measurer)
    except Exception as exc:
        invalid_reasons.append(f"control run failed: {exc}")
    else:
        if not control["passed"] or control["deltas"] or control["unmeasured"]:
            invalid_reasons.append(
                f"unmutated control run was not clean (deltas={len(control['deltas'])}, unmeasured={control['unmeasured']})"
            )

    missed = [r for r in results if not r["caught"]]
    caught_total = sum(1 for r in results if r["caught"])
    passed = (not invalid_reasons) and (len(results) > 0) and (caught_total == len(results)) and (not missed)
    return {
        "seeded": len(results),
        "caught": caught_total,
        "missed": missed,
        "results": results,
        "per_class": per_class,
        "invalid_reasons": invalid_reasons,
        "passed": passed,
    }


def page_measurer(url, parts, *, ready=None, revision="unrecorded"):
    """A measurer that re-measures rendered entries on ``url`` under each entry's recorded conditions."""
    from ux_recast.evidence import measure

    def run(entries):
        groups = {}
        for entry in entries:
            width, height = (int(n) for n in entry["viewport"].split("x"))
            key = (entry["engine"].split()[0], (width, height), entry["device_pixel_ratio"])
            groups.setdefault(key, []).append(entry)
        results = {}
        for (engine, viewport, ratio), group in groups.items():
            missing = sorted({e["part"] for e in group} - set(parts))
            if missing:
                raise ContractError("measurement.parts", f"no selector for parts {missing}")
            properties = [(e["part"], e["property"]) for e in group]
            done = measure.measure(url, parts, properties, revision=revision, viewport=viewport,
                                   device_pixel_ratio=ratio, engine=engine, ready=ready)
            for e in group:
                results[e["code"]] = (done["values"].get(f'{e["part"]}.{e["property"]}'), done["conditions"])
        return results
    return run


def command_measurer(argv_file, parts, *, surface, expected_argv_sha256=None, revision=None, timeout_s=60.0):
    """A measurer that invokes an explicit caller-supplied command adapter (no expected values sent)."""
    from ux_recast.evidence import command_measure

    _, actual_sha = command_measure.load_adapter_argv(argv_file)
    if expected_argv_sha256 is not None and actual_sha != expected_argv_sha256:
        raise ContractError(
            "measurement.adapter_argv_sha256",
            f"stale_adapter: supplied argv digest {actual_sha} != sheet {expected_argv_sha256}",
        )

    def run(entries):
        groups = {}
        for entry in entries:
            key = (entry["state"], entry["viewport"], entry.get("scale"))
            groups.setdefault(key, []).append(entry)
        results = {}
        for (state, geometry, scale), group in groups.items():
            missing = sorted({e["part"] for e in group} - set(parts))
            if missing:
                raise ContractError("measurement.parts", f"no target for parts {missing}")
            properties = [(e["part"], e["property"]) for e in group]
            done = command_measure.measure_command(
                argv_file,
                parts,
                properties,
                surface=surface,
                state=state,
                geometry=geometry,
                scale=scale,
                revision=revision,
                timeout_s=timeout_s,
            )
            for e in group:
                key_name = f'{e["part"]}.{e["property"]}'
                results[e["code"]] = (done["values"].get(key_name), done["conditions"])
        return results
    return run
