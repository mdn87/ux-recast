"""The variable table: every value on a sheet, with its unit and where it came from (C-40, C-41, C-44, #9).

An entry is ``{code, name, value | "[TBD]", unit, source, state, viewport, ...}``. ``code`` is what
the drawing shows (``S1``), ``name`` is the stable variable name (``row-pad-y``). Every value
names its unit; a bare number is refused because a CSS pixel, a screenshot pixel, a ratio, a
platform point/dp, a terminal cell and an SVG user unit look the same without one (C-41). Unknown
values stay ``[TBD]`` and are counted.

``source`` says where the value came from, and each source carries what a later check needs to
re-read it:

- ``token`` and ``css-literal``: ``file``, ``line``, ``revision`` and the ``literal`` text at that
  line with ``{}`` where the value sits (``padding:{} 12px``), so the check pins this value and
  not a neighbour (``token`` also names the custom property);
- ``source-literal`` (#9): ``file``, ``line``, ``revision`` and full-line ``template`` with one
  anchored ``{}`` numeric slot; the unit is written in the template after ``{}`` (optionally after
  ``.``) or declared explicitly via ``unit_basis``;
- ``accepted``: same as ``css-literal``, pointing at the accepted design record, plus ``decision``;
- ``rendered``: ``part`` and ``property`` measured at a ``revision`` and ``viewport`` (with
  ``tolerance``). Web measurements require ``engine`` and ``device_pixel_ratio``; non-web
  measurements carry ``driver: "command"`` and optional positive ``scale``;
- ``proposed``: the ``proposal`` it comes from; not traceable, so a reviewer checks it.

Any entry may add a ``formula`` over other codes (``H1 - 2*S1``); the value must equal its result.
"""
import ast
from decimal import Decimal, InvalidOperation
import math
import re

from ux_recast.contracts import ContractError

TBD = "[TBD]"
SOURCES = ("token", "css-literal", "source-literal", "rendered", "accepted", "proposed")
UNITS = {
    "px", "%", "ratio", "color", "integer", "weight", "svg-user",
    "em", "rem", "ms", "s", "deg", "keyword",
    "pt", "dp", "dip", "sp", "cells", "cols", "rows",
}
INTEGER_UNITS = {"integer", "cells", "cols", "rows"}
NUMERIC_UNITS = UNITS - {"color", "keyword", "integer", "weight"}
# Known unit words that must not contradict the entry's unit inside a source-literal template.
UNIT_WORDS = ("px", "pt", "dp", "dip", "sp", "em", "rem", "ms", "deg", "cells", "cols", "rows")
CODE = re.compile(r"^[A-Z][A-Z0-9]{0,5}$")
NAME = re.compile(r"^[a-z][a-z0-9-]{0,63}$")
HEX = re.compile(r"^#(?:[0-9a-fA-F]{3,4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")
NUMERIC_TEXT = re.compile(r"^\s*[-+]?(?:\d+\.?\d*|\.\d+)")
NUMERIC_SLOT = re.compile(r"^-?\d+(?:\.\d+)?$")
VIEWPORT = re.compile(r"^(?:any|\d{2,5}x\d{2,5}(?:px|pt|dp|dip|cells)?|\d{2,4}cols)$")
TRACE_FIELDS = {
    "token": ("file", "line", "revision", "literal", "token"),
    "css-literal": ("file", "line", "revision", "literal"),
    "source-literal": ("file", "line", "revision", "template"),
    "accepted": ("file", "line", "revision", "literal", "decision"),
    "rendered": ("part", "property", "revision"),
    "proposed": ("proposal",),
}


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _check_value(entry, where):
    value, unit = entry.get("value"), entry.get("unit")
    if not isinstance(unit, str) or not unit.strip():
        raise ContractError(f"{where}.unit", "every value names its unit; an unlabeled number is ambiguous")
    if unit not in UNITS:
        raise ContractError(f"{where}.unit", f"{unit!r} not in {sorted(UNITS)}")
    if value == TBD:
        return
    if isinstance(value, str) and unit not in {"color", "keyword"} and NUMERIC_TEXT.match(value):
        raise ContractError(f"{where}.value", "a number is written as a JSON number with its unit in 'unit'")
    if unit == "color":
        if not (isinstance(value, str) and HEX.match(value)):
            raise ContractError(f"{where}.value", "a color is a hex value such as #ff685f")
    elif unit == "keyword":
        if not (isinstance(value, str) and value.strip()) or NUMERIC_TEXT.match(value):
            raise ContractError(f"{where}.value", "a keyword is a word; a number needs a numeric unit")
    elif unit in INTEGER_UNITS:
        if not (isinstance(value, int) and not isinstance(value, bool)):
            raise ContractError(f"{where}.value", f"a {unit} unit takes a whole integer")
    elif unit == "weight":
        if not (isinstance(value, int) and not isinstance(value, bool) and 1 <= value <= 1000):
            raise ContractError(f"{where}.value", "a font weight is a whole number from 1 to 1000")
    elif not _number(value):
        raise ContractError(f"{where}.value", f"a {unit} value is a number or {TBD}")


def _suffix_unit_word(suffix):
    """If ``suffix`` (optionally after one leading '.') begins with a unit word, return it; else None."""
    rest = suffix[1:] if suffix.startswith(".") else suffix
    if not rest:
        return None
    if rest.startswith("%"):
        return "%"
    match = re.match(r"^([A-Za-z]+)", rest)
    if not match:
        return None
    word = match.group(1).lower()
    return word if word in UNIT_WORDS else None


def _validate_source_literal(entry, where):
    if not (isinstance(entry["line"], int) and not isinstance(entry["line"], bool) and entry["line"] >= 1):
        raise ContractError(f"{where}.line", "a 1-based line number")
    if not _number(entry["value"]):
        raise ContractError(f"{where}.value", "source-literal supports numeric values only")
    tmpl = entry["template"]
    if not isinstance(tmpl, str) or tmpl.count("{}") != 1:
        raise ContractError(f"{where}.template", "full-line template with exactly one {} numeric slot")
    prefix, suffix = tmpl.split("{}")
    if not prefix.strip() or not suffix.strip():
        raise ContractError(f"{where}.template", "template requires non-empty non-whitespace context on both sides of {}")
    if prefix[-1] in "0123456789.-":
        raise ContractError(f"{where}.template", "character immediately before {} must not be a digit, '.' or '-'")
    if suffix[0] in "0123456789-":
        raise ContractError(f"{where}.template", "character immediately after {} must not be a digit or '-'")
    found_unit = _suffix_unit_word(suffix)
    if found_unit is not None and found_unit != entry["unit"]:
        raise ContractError(f"{where}.unit", f"template suffix unit {found_unit!r} conflicts with entry unit {entry['unit']!r}")
    if suffix[0] == "." and found_unit != entry["unit"]:
        raise ContractError(f"{where}.template", "'.' immediately after {} is only permitted before the entry's unit name")
    if found_unit != entry["unit"]:
        basis = entry.get("unit_basis")
        if not isinstance(basis, str) or not basis.strip():
            raise ContractError(f"{where}.unit_basis", "unit not written after {}; provide a non-blank unit_basis")
        if not re.search(rf"(?<![A-Za-z0-9_]){re.escape(entry['unit'])}(?![A-Za-z0-9_])", basis, re.I):
            raise ContractError(
                f"{where}.unit_basis",
                f"unit_basis must explicitly name the declared unit {entry['unit']!r}",
            )


def validate_entry(entry, where="variable"):
    if not isinstance(entry, dict):
        raise ContractError(where, "expected object")
    if not (isinstance(entry.get("code"), str) and CODE.match(entry["code"])):
        raise ContractError(f"{where}.code", "a drawing code such as S1, H2 or R1")
    if not (isinstance(entry.get("name"), str) and NAME.match(entry["name"])):
        raise ContractError(f"{where}.name", "a stable lowercase hyphenated variable name")
    if "value" not in entry:
        raise ContractError(f"{where}.value", f"missing; an unknown value is {TBD}")
    _check_value(entry, where)
    source = entry.get("source")
    if source not in SOURCES:
        raise ContractError(f"{where}.source", f"{source!r} not in {list(SOURCES)}")
    for key in ("state", "viewport"):
        if not (isinstance(entry.get(key), str) and entry[key].strip()):
            raise ContractError(f"{where}.{key}", "say which state and viewport the value holds for")
    if not VIEWPORT.match(entry["viewport"]):
        raise ContractError(f"{where}.viewport", "any, WIDTHxHEIGHT[px|pt|dp|dip|cells] (bare = CSS px), or Ncols")
    if entry["value"] == TBD:
        return entry
    for key in TRACE_FIELDS[source]:
        if key not in entry or entry[key] in ("", None):
            raise ContractError(f"{where}.{key}", f"a {source} value records {key} so it can be re-checked")
    if source in {"token", "css-literal", "accepted"}:
        if not (isinstance(entry["line"], int) and not isinstance(entry["line"], bool) and entry["line"] >= 1):
            raise ContractError(f"{where}.line", "a 1-based line number")
        if not isinstance(entry["literal"], str) or entry["literal"].count("{}") != 1:
            raise ContractError(f"{where}.literal", "the source text with one {} where the value sits")
    elif source == "source-literal":
        _validate_source_literal(entry, where)
    elif source == "rendered":
        if entry["viewport"] == "any":
            raise ContractError(f"{where}.viewport", "a rendered value was measured at one viewport")
        if not (_number(entry.get("tolerance")) and entry["tolerance"] >= 0):
            raise ContractError(f"{where}.tolerance", "a rendered value states the tolerance a re-measurement must meet")
        if entry["unit"] not in NUMERIC_UNITS:
            raise ContractError(f"{where}.unit", "a rendered measurement is numeric")
        driver = entry.get("driver")
        if driver == "command":
            if "scale" in entry and entry["scale"] is not None:
                if not (_number(entry["scale"]) and entry["scale"] > 0):
                    raise ContractError(f"{where}.scale", "scale must be a positive number")
        elif driver is not None and driver != "web":
            raise ContractError(f"{where}.driver", f"unsupported rendered driver {driver!r}")
        else:
            if not (isinstance(entry.get("engine"), str) and entry["engine"].strip()):
                raise ContractError(f"{where}.engine", "a rendered value records engine so it can be re-checked")
            if not (_number(entry.get("device_pixel_ratio")) and entry["device_pixel_ratio"] > 0):
                raise ContractError(f"{where}.device_pixel_ratio", "a rendered value records the device pixel ratio")
    return entry


def validate_table(entries, where="variables"):
    """Validate every entry and every formula; return ``{count, tbd, tbd_ratio}``."""
    if not isinstance(entries, list) or not entries:
        raise ContractError(where, "expected a non-empty list of variables")
    codes, names = {}, set()
    for index, entry in enumerate(entries):
        validate_entry(entry, f"{where}[{index}]")
        if entry["code"] in codes:
            raise ContractError(f"{where}[{index}].code", f"duplicate code {entry['code']}")
        if entry["name"] in names:
            raise ContractError(f"{where}[{index}].name", f"duplicate name {entry['name']}")
        codes[entry["code"]] = entry
        names.add(entry["name"])
    for index, entry in enumerate(entries):
        if "formula" not in entry:
            continue
        w = f"{where}[{index}].formula"
        if entry["value"] == TBD:
            raise ContractError(w, f"a formula has a result; a {TBD} value has no formula")
        result = evaluate(entry["formula"], codes, w)
        if not math.isclose(result, entry["value"], abs_tol=max(1e-6, entry.get("tolerance", 0) or 0)):
            raise ContractError(w, f"{entry['formula']} = {format_number(result)}, not {entry['value']}")
    tbd = sum(1 for entry in entries if entry["value"] == TBD)
    return {"count": len(entries), "tbd": tbd, "tbd_ratio": round(tbd / len(entries), 4)}


_OPS = {ast.Add: lambda a, b: a + b, ast.Sub: lambda a, b: a - b, ast.Mult: lambda a, b: a * b,
        ast.Div: lambda a, b: a / b}


def evaluate(formula, codes, where="formula"):
    """Evaluate ``formula`` over the numeric values of ``codes``; only + - * / and parentheses."""
    if not isinstance(formula, str) or not formula.strip():
        raise ContractError(where, "empty formula")
    try:
        tree = ast.parse(formula.replace("·", "*").replace("÷", "/").replace("−", "-"), mode="eval")
    except SyntaxError as error:
        raise ContractError(where, f"not a formula: {error.msg}") from None

    def walk(node):
        if isinstance(node, ast.Expression):
            return walk(node.body)
        if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
            return _OPS[type(node.op)](walk(node.left), walk(node.right))
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return -walk(node.operand)
        if isinstance(node, ast.Constant) and _number(node.value):
            return node.value
        if isinstance(node, ast.Name):
            entry = codes.get(node.id)
            if entry is None:
                raise ContractError(where, f"{node.id} is not a code in this table")
            if not _number(entry["value"]):
                raise ContractError(where, f"{node.id} is {entry['value']!r}, not a number")
            return entry["value"]
        raise ContractError(where, "only codes, numbers, + - * / and parentheses")
    return walk(tree)


def format_number(value):
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return repr(value) if isinstance(value, float) else str(value)


def css_tokens(entry):
    """The spellings of ``entry``'s value that may appear in CSS source, most specific first."""
    value, unit = entry["value"], entry["unit"]
    if unit == "color":
        return [value.lower()]
    if unit == "keyword":
        return [value]
    number = format_number(value)
    suffix = {
        "px": "px", "pt": "pt", "dp": "dp", "dip": "dip", "sp": "sp",
        "%": "%", "em": "em", "rem": "rem", "ms": "ms", "s": "s", "deg": "deg",
    }.get(unit, "")
    # Design prose writes "44 px"; CSS writes "44px".
    spellings = [number + suffix] + ([f"{number} {suffix}"] if suffix not in {"", "%"} else [])
    if number.startswith("0.") and suffix != "%":
        spellings.append(number[1:] + suffix)
    if value == 0 and suffix:
        spellings.append("0")
    return spellings


def literal_holds(entry, text):
    """True when ``text`` (the recorded source line) holds the CSS literal with this value in its slot."""
    if entry["unit"] == "color":
        text = text.lower()
    return any(entry["literal"].replace("{}", token) in text for token in css_tokens(entry))


def source_literal_slot(template, text):
    """Return the parsed numeric slot string if stripped ``text`` matches stripped ``template``; else None."""
    line = text.strip()
    tmpl = template.strip()
    prefix, suffix = tmpl.split("{}")
    if not line.startswith(prefix) or not line.endswith(suffix):
        return None
    if len(line) <= len(prefix) + len(suffix):
        return None
    raw_slot = line[len(prefix): len(line) - len(suffix)]
    if not NUMERIC_SLOT.fullmatch(raw_slot):
        return None
    return raw_slot


def source_literal_holds(entry, text):
    """True when stripped ``text`` matches stripped ``entry['template']`` with exact decimal equality."""
    raw_slot = source_literal_slot(entry["template"], text)
    if raw_slot is None:
        return False
    try:
        return Decimal(raw_slot) == Decimal(str(entry["value"]))
    except InvalidOperation:
        return False


def display(entry):
    """How a value reads in a sheet's table: ``10 px``, ``1.45``, ``#ff685f``, ``[TBD]``."""
    value, unit = entry["value"], entry["unit"]
    if value == TBD:
        return TBD
    if unit in {"color", "keyword"}:
        return value
    number = format_number(value)
    return number if unit in {"ratio", "integer", "weight", "svg-user"} else f"{number} {unit}" if unit != "%" else number + "%"
