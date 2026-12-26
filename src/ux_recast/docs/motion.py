"""Present a verified project sheet without invoking a renderer or a reviewer.

Verification covers the embedded spec, consistency of the rendered sheet and
the bytes selected at preparation. Measurement provenance is still a trace check.
"""
import hashlib
import json
from pathlib import Path

from ux_recast.contracts.documentation import COMPONENT
from ux_recast.docs import sheet


_CONTROLS = """
<fieldset>
  <legend>Dimension reveal</legend>
  <p>Start shows the drawing. End adds dimension lines and codes. The tables remain available throughout.
  Select Start and then Play to replay. Reduced motion shows the result immediately.</p>
  <input type="radio" name="view" id="start"><label for="start">Start</label>
  <input type="radio" name="view" id="play"><label for="play">Play</label>
  <input type="checkbox" id="pause"><label for="pause">Pause</label>
  <input type="radio" name="view" id="end" checked><label for="end">End</label>
"""
_STYLE = """
fieldset{min-width:0;margin:0 0 1rem}
label{display:inline-block;padding:.75rem .75rem .75rem .25rem;cursor:pointer}
input:checked + label{font-weight:bold;text-decoration:underline}
@keyframes reveal{from{opacity:0}to{opacity:1}}
@media screen{
  #start:checked ~ .frame :is(.dl,.ext,.dim){opacity:0}
}
@media screen and (prefers-reduced-motion:no-preference){
  #play:checked ~ .frame :is(.dl,.ext,.dim){animation:reveal 2s ease both}
  #pause:checked ~ .frame :is(.dl,.ext,.dim){animation-play-state:paused}
}
"""


def _presentation(spec):
    # Rebuild from the spec, never insert the incoming document as active markup.
    return (sheet.render(spec).replace("</style>", _STYLE + "</style>", 1)
            .replace('<div class="frame">', _CONTROLS + '<div class="frame">', 1)
            .replace('<div class="foot">', '</fieldset><div class="foot">', 1))


def _read(project, name):
    path = (project / name).resolve(strict=True)
    if not path.is_relative_to(project.resolve()) or not path.is_file():
        raise ValueError("expected a project file")
    return path.read_bytes()


def _status(valid, problems):
    parts = []
    if valid:
        parts.append("Local motion presentation for " + ", ".join(valid) + ".")
    if problems or not valid:
        details = ", ".join(problems) or "supply a verified drawing in existing_sheets"
        parts.append(f"Motion unavailable for {details}." if problems else f"Motion unavailable. Please {details}.")
    return " ".join(parts)


def prepare(project, request):
    inputs, problems, components = [], [], set()
    for name in request.get("existing_sheets", []):
        entry = {"path": name}
        inputs.append(entry)
        try:
            data = _read(project, name)
            text = data.decode("utf-8").replace("\r\n", "\n")
            if Path(name).suffix.lower() == ".json":
                text = sheet.render(json.loads(text))
            summary = sheet.validate(text)
            component = summary["component"]
            if not COMPONENT.fullmatch(component) or component in components or summary["basis"] != request["basis"]:
                raise ValueError("invalid component, duplicate or basis mismatch")
        except (OSError, ValueError, TypeError, LookupError, AttributeError, ArithmeticError, RecursionError):
            problems.append(name)
            continue
        components.add(component)
        entry.update(component=component, sha256=hashlib.sha256(data).hexdigest())
    status = _status(sorted(components), problems)
    return inputs, status if components else "deferred. " + status


def record(project, request, inputs):
    presentations, problems = {}, []
    for entry in inputs:
        name = entry["path"]
        if "sha256" not in entry:
            problems.append(name)
            continue
        try:
            data = _read(project, name)
        except (OSError, ValueError):
            problems.append(name)
            continue
        if hashlib.sha256(data).hexdigest() != entry["sha256"]:
            problems.append(f"{name} (changed)")
            continue
        spec = json.loads(data) if Path(name).suffix.lower() == ".json" else sheet.spec_of(data.decode("utf-8"))
        component = spec["component"]
        if not COMPONENT.fullmatch(component) or spec["basis"] != request["basis"]:
            problems.append(name)
            continue
        presentations[component] = _presentation(spec)
    return presentations, _status(presentations, problems)
