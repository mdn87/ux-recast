"""``ux-recast`` command line.

Verbs mirror the Lugos scripts so a shim can forward argv unchanged:

    ux-recast control  --project P --session S <status|mode|checkpoint|phase|finish> ...
    ux-recast packet   --project P --session S --run R <prepare|claim|prompt|submit|record|consume> ...
    ux-recast review   --project P --session S --run R --evidence E.json [--mode review|walkthrough] [--detect-target FILE_OR_URL] [--config NAME=ID]
    ux-recast findings --project P --session S --run R --file findings.json
    ux-recast rubric   --version | --print <rubric.md|autowork-reviewer.md|walkthrough.md>
    ux-recast validate <task|state|packet|receipt|findings|comparison|documentation|check> FILE
    ux-recast compare  COMPARISON.json [--moments MOMENTS.json] --out REPORT.html
    ux-recast document prepare --project P --request R.json [--measurement M.json]
    ux-recast document prompt  --project P --id ID
    ux-recast document render  --spec S.json --out S.html
    ux-recast document check   [--guide G.md] [--sheet S.html ...]
    ux-recast document record  --project P --id ID [--guide G.md] [--sheet S.json ...]
    ux-recast document measure (--url U | --driver command --adapter-argv FILE --surface S --state ST --geometry G [--scale N]) --parts P.json --property PART.PROP ... --revision REV [--viewport 390x844] [--dpr 3] [--engine chromium] [--ready SEL] --out M.json
    ux-recast document trace   --sheet S.html|S.json --repo R [--url U | --driver command --adapter-argv FILE --surface S] [--parts P.json] [--ready SEL] [--explain E.json] [--sensitivity N]
    ux-recast lessons  new     --project P --title T --body-file F
    ux-recast lessons  support --project P --lesson ID --from Q --outcome OUTCOME_ID
    ux-recast lessons  promote --project P --lesson ID [--shared-dir D] [--user-instruction TEXT]
    ux-recast lessons  status  --project P --lesson ID --to STATUS [--reason R] [--superseded-by ID]
    ux-recast lessons  match   --roles R1,R2,... [--catalog DIR] [--no-local]
    ux-recast lessons  trial   --project P --outcome ID --check FILE
    ux-recast lessons  qualify --project P --outcome ID --from Q --support ID2 [--install-local] [--catalog DIR]
    ux-recast toolkit  <list|search|suggest|show|export|gallery|verify> ...
    ux-recast skills   sync    [--scope project|user] [--project P] [--dry-run] [--update]
    ux-recast skills   tool    <coverage|reference> [-- ARGS...]
    ux-recast capture  cli     --steps STEPS.json --out DIR [--workspace P]
    ux-recast doctor   [--scope project|user] [--project P] [--strict] [--json]

``document`` is the documentation request kind (D-07): style guides and component sheets,
prepared as a packet for a provider and validated before anything is written. It is separate
from review mode and never changes it.

``review`` prepares and claims a packet and writes a findings template; whoever
fills it is the reviewer. For a fresh-context evaluator, hand it exactly the
output of ``packet prompt`` and record its findings with ``findings``.
``findings`` applies the run's finding cap: the five most severe are recorded
as actionable, the rest as deferred.
"""
import argparse
import json
from pathlib import Path
import sys


HELP_TEXT = """usage: ux-recast <command> [args...]

Commands:
  Review & walkthroughs
    control   Manage review session mode, checkpoints, phases, and completion
    review    Prepare a review or fresh-context walkthrough packet
    packet    Prepare, claim, print prompt, submit, record, or consume packets
    findings  Record review findings against a run (enforces finding cap)
    rubric    Print the rubric version or rubric/walkthrough prompt text

  Comparisons & validation
    compare   Render a self-contained HTML before/after comparison report
    validate  Validate a JSON contract (task, comparison, check, findings, ...)

  Documentation specs
    document  Prepare, render, check, measure, or trace component specs
    toolkit   Find, preview, or export reusable UI patterns

  Lessons & checks
    lessons   Create, support, promote, match, trial, or qualify UX checks

  Evidence capture & setup
    capture   Capture non-web evidence (e.g. 'capture cli' pipe runner)
    skills    Sync portable skills or run bundled skill helper tools
    doctor    Verify installed skills and check for local shadowing

Run 'ux-recast <command> --help' for command options.
"""


class _UsageError(ValueError):
    """CLI flag-usage error reported to stderr with exit code 2."""


def _describe_schema_prop(prop: dict) -> str:
    if not isinstance(prop, dict):
        return "value"
    if "enum" in prop and isinstance(prop["enum"], list):
        return "one of " + ", ".join(repr(v) for v in prop["enum"])
    ptype = prop.get("type")
    if isinstance(ptype, list):
        return " or ".join(str(t) for t in ptype)
    if ptype == "string":
        return "non-empty string" if prop.get("minLength", 0) >= 1 else "string"
    if ptype == "array":
        items = prop.get("items")
        item_desc = _describe_schema_prop(items) if isinstance(items, dict) else "item"
        prefix = "non-empty array" if prop.get("minItems", 0) >= 1 else "array"
        return f"{prefix} of {item_desc}"
    if ptype:
        return str(ptype)
    return "value"


def _validation_details(kind: str, data, error) -> dict:
    from ux_recast.contracts import schema as load_schema
    payload: dict = {"valid": False, "field": error.field, "error": str(error)}
    try:
        doc = load_schema(kind)
    except Exception:
        return payload
    props = doc.get("properties") if isinstance(doc, dict) else None
    required = doc.get("required") if isinstance(doc, dict) else None
    if isinstance(data, dict) and isinstance(required, list):
        missing = []
        for req_key in required:
            if req_key not in data:
                expected = _describe_schema_prop(props.get(req_key, {})) if isinstance(props, dict) else "value"
                missing.append({"field": f"{kind}.{req_key}", "expected": expected})
        if missing:
            payload["missing"] = missing
            payload["hint"] = f"Provide all required '{kind}' fields ({len(missing)} missing)."
            return payload
    if isinstance(props, dict) and error.field.startswith(f"{kind}."):
        top_key = error.field.split(".", 2)[1]
        if top_key in props:
            payload["expected"] = _describe_schema_prop(props[top_key])
            payload["hint"] = f"Fix '{error.field}' (expected {payload['expected']})."
    return payload


def _control(argv):
    from ux_recast.cycle import control
    sys.argv = ["control.py", *argv]
    return control.main()


def _packet(argv):
    from ux_recast.providers import lugos_autowork
    sys.argv = ["autowork_review.py", *argv]
    return lugos_autowork.main()


def _review(argv):
    from ux_recast.cycle.control import config_values
    from ux_recast.providers import local_agent
    p = argparse.ArgumentParser(prog="ux-recast review")
    p.add_argument("--project", type=Path, required=True)
    p.add_argument("--session", required=True)
    p.add_argument("--run", required=True)
    p.add_argument("--evidence", type=Path, required=True)
    p.add_argument("--detect-target", help="attach detector evidence from a project file or HTTP(S) URL")
    p.add_argument("--config", action="append", default=None)
    p.add_argument("--mode", choices=["review", "walkthrough"], default="review",
                   help="review: bounded reviewer assignment; walkthrough: fresh-evaluator cognitive walkthrough")
    p.add_argument("--provider", choices=["local"], default="local",
                   help="who fulfils the packet; the Lugos Autowork lane is driven through 'packet submit' instead")
    a = p.parse_args(argv)
    config = config_values(a.config) if a.config is not None else None
    return _emit(lambda: local_agent.prepare(a.project, a.session, a.run, a.evidence, config=config,
                                             mode=a.mode, detect_target=a.detect_target))


def _findings(argv):
    from ux_recast.providers import local_agent
    p = argparse.ArgumentParser(prog="ux-recast findings")
    p.add_argument("--project", type=Path, required=True)
    p.add_argument("--session", required=True)
    p.add_argument("--run", required=True)
    p.add_argument("--file", type=Path, required=True)
    a = p.parse_args(argv)
    return _emit(lambda: local_agent.record(a.project, a.session, a.run, a.file))


def _rubric(argv):
    from ux_recast import rubric
    p = argparse.ArgumentParser(prog="ux-recast rubric")
    p.add_argument("--version", action="store_true")
    p.add_argument("--print", choices=["rubric.md", "autowork-reviewer.md", "walkthrough.md"])
    a = p.parse_args(argv)
    if a.print:
        sys.stdout.write(rubric.read_text(a.print))
        return 0
    print(json.dumps({"rubric_version": rubric.version(), "VERSION": rubric.read_text("VERSION")}))
    return 0


def _validate(argv):
    from ux_recast.contracts import ContractError, validate
    p = argparse.ArgumentParser(prog="ux-recast validate")
    p.add_argument("kind", choices=["task", "state", "packet", "receipt", "findings", "comparison", "documentation", "check"])
    p.add_argument("file", type=Path)
    a = p.parse_args(argv)
    try:
        data = json.loads(a.file.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        sys.stderr.write(f"ux-recast validate: error: cannot read JSON from {a.file}: {error}\n")
        return 2
    try:
        validate(a.kind, data)
    except ContractError as error:
        print(json.dumps(_validation_details(a.kind, data, error)))
        return 2
    print(json.dumps({"valid": True, "kind": a.kind, "file": str(a.file)}))
    return 0


def _lessons(argv):
    from ux_recast.records import checks, lessons
    p = argparse.ArgumentParser(prog="ux-recast lessons")
    verbs = p.add_subparsers(dest="verb", required=True)
    new = verbs.add_parser("new")
    new.add_argument("--project", type=Path, required=True)
    new.add_argument("--title", required=True)
    new.add_argument("--body-file", type=Path, required=True)
    support = verbs.add_parser("support")
    support.add_argument("--project", type=Path, required=True)
    support.add_argument("--lesson", required=True)
    support.add_argument("--from", dest="supporter", type=Path, required=True)
    support.add_argument("--outcome", required=True)
    promote = verbs.add_parser("promote")
    promote.add_argument("--project", type=Path, required=True)
    promote.add_argument("--lesson", required=True)
    promote.add_argument("--shared-dir", type=Path, default=lessons.SHARED_DIR)
    promote.add_argument("--user-instruction", help="the user's explicit instruction to promote without a second project")
    status = verbs.add_parser("status")
    status.add_argument("--project", type=Path, required=True)
    status.add_argument("--lesson", required=True)
    status.add_argument("--to", required=True, choices=lessons.STATUSES)
    status.add_argument("--reason")
    status.add_argument("--superseded-by")
    m = verbs.add_parser("match")
    m.add_argument("--roles", required=True, help="comma-separated journey roles, e.g. list,item,detail,return")
    m.add_argument("--catalog", type=Path, default=None, help="optional local checks catalog directory")
    m.add_argument("--no-local", action="store_true", help="read built-in wheel checks only")
    tr = verbs.add_parser("trial")
    tr.add_argument("--project", type=Path, required=True)
    tr.add_argument("--outcome", required=True)
    tr.add_argument("--check", type=Path, required=True)
    ql = verbs.add_parser("qualify")
    ql.add_argument("--project", type=Path, required=True)
    ql.add_argument("--outcome", required=True)
    ql.add_argument("--from", dest="supporter", type=Path, required=True)
    ql.add_argument("--support", required=True)
    ql.add_argument("--install-local", action="store_true", help="also write qualified bytes to the local user catalog")
    ql.add_argument("--catalog", type=Path, default=None, help="override local user catalog directory")
    a = p.parse_args(argv)
    if a.verb == "status":
        return _emit(lambda: lessons.set_status(a.project, a.lesson, a.to, reason=a.reason, superseded_by=a.superseded_by))
    if a.verb == "new":
        return _emit(lambda: {"lesson": lessons.create(a.project, a.title, a.body_file.read_text(encoding="utf-8"))})
    if a.verb == "support":
        return _emit(lambda: {"supported_by": lessons.add_support(a.project, a.lesson, a.supporter, a.outcome)})
    if a.verb == "match":
        return _emit(lambda: checks.match(a.roles.split(","), local_catalog=a.catalog, include_local=not a.no_local))
    if a.verb == "trial":
        return _emit(lambda: checks.trial(a.project, a.outcome, a.check))
    if a.verb == "qualify":
        return _emit(lambda: checks.qualify(
            a.project, a.outcome, a.supporter, a.support,
            install_local=a.install_local, local_catalog=a.catalog,
        ))
    return _emit(lambda: lessons.promote(a.project, a.lesson, a.shared_dir, instruction=a.user_instruction))


def _document(argv):
    from ux_recast.contracts import ContractError
    from ux_recast.docs import guide, packet, sheet, trace
    p = argparse.ArgumentParser(prog="ux-recast document")
    verbs = p.add_subparsers(dest="verb", required=True)
    prep = verbs.add_parser("prepare")
    prep.add_argument("--project", type=Path, required=True)
    prep.add_argument("--request", type=Path, required=True)
    prep.add_argument("--measurement", type=Path)
    show = verbs.add_parser("prompt")
    show.add_argument("--project", type=Path, required=True)
    show.add_argument("--id", required=True)
    render = verbs.add_parser("render")
    render.add_argument("--spec", type=Path, required=True)
    render.add_argument("--out", type=Path, required=True)
    check = verbs.add_parser("check")
    check.add_argument("--guide", type=Path)
    check.add_argument("--sheet", type=Path, action="append", default=[])
    rec = verbs.add_parser("record")
    rec.add_argument("--project", type=Path, required=True)
    rec.add_argument("--id", required=True)
    rec.add_argument("--guide", type=Path)
    rec.add_argument("--sheet", type=Path, action="append", default=[])
    meas = verbs.add_parser("measure")
    meas.add_argument("--driver", choices=["web", "command"], default=None)
    meas.add_argument("--url", default=None)
    meas.add_argument("--adapter-argv", type=Path, default=None, help="JSON list of argv strings for --driver command")
    meas.add_argument("--surface", choices=["web", "desktop", "mobile", "tui", "cli", "custom"], default=None)
    meas.add_argument("--state", default="default")
    meas.add_argument("--geometry", default=None, help="geometry string for --driver command, e.g. 1280x800dp or 80x24cells")
    meas.add_argument("--scale", type=float, default=None)
    meas.add_argument("--parts", type=Path, required=True, help="JSON {part: selector_or_id}")
    meas.add_argument("--property", action="append", required=True, help="PART.PROPERTY, e.g. row.height")
    meas.add_argument("--revision", required=True)
    meas.add_argument("--viewport", default="390x844")
    meas.add_argument("--dpr", type=float, default=3)
    meas.add_argument("--engine", choices=["chromium", "webkit", "firefox"], default="chromium")
    meas.add_argument("--ready")
    meas.add_argument("--out", type=Path, required=True)
    tr = verbs.add_parser("trace")
    tr.add_argument("--sheet", type=Path, required=True, help="a rendered sheet (.html) or its spec (.json)")
    tr.add_argument("--repo", type=Path, required=True, help="git repository the source files are read from")
    tr.add_argument("--driver", choices=["web", "command"], default=None)
    tr.add_argument("--url", help="page to re-measure rendered values on")
    tr.add_argument("--adapter-argv", type=Path, default=None, help="JSON list of argv strings for --driver command")
    tr.add_argument("--surface", choices=["web", "desktop", "mobile", "tui", "cli", "custom"], default=None)
    tr.add_argument("--parts", type=Path, help="JSON {part: selector_or_id}; defaults to the sheet's measurement parts")
    tr.add_argument("--ready")
    tr.add_argument("--explain", type=Path, help="JSON {code: reason} for deltas that are explained")
    tr.add_argument("--sensitivity", type=int, default=0, help="also seed N mutations and require every one caught")
    tr.add_argument("--seed", type=int, default=0)
    a = p.parse_args(argv)

    def load_spec(path):
        text = path.read_text(encoding="utf-8")
        return sheet.spec_of(text) if path.suffix.lower() in {".html", ".htm"} else json.loads(text)

    def run():
        if a.verb == "prepare":
            return packet.prepare(a.project, a.request, measurement_path=a.measurement)
        if a.verb == "prompt":
            sys.stdout.write((packet.folder_for(a.project, a.id) / "prompt.md").read_text(encoding="utf-8"))
            return None
        if a.verb == "render":
            html = sheet.render(json.loads(a.spec.read_text(encoding="utf-8")))
            a.out.parent.mkdir(parents=True, exist_ok=True)
            a.out.write_text(html, encoding="utf-8", newline="\n")
            return {"written": str(a.out), **sheet.validate(html)}
        if a.verb == "check":
            sheets = {str(path): sheet.validate(path.read_text(encoding="utf-8")) for path in a.sheet}
            result = {"sheets": sheets}
            if a.guide:
                slots = any(s["uses_slots"] for s in sheets.values())
                result["guide"] = guide.validate(a.guide.read_text(encoding="utf-8"), sheet_uses_slots=slots)
            return result
        if a.verb == "record":
            return packet.record(a.project, a.id, guide_path=a.guide, sheet_paths=a.sheet)
        if a.verb == "measure":
            parts = json.loads(a.parts.read_text(encoding="utf-8"))
            props = [tuple(item.split(".", 1)) for item in a.property]
            if a.driver == "command" or a.adapter_argv is not None:
                if a.url is not None:
                    raise _UsageError("--url and --driver command/--adapter-argv are mutually exclusive")
                if a.adapter_argv is None:
                    raise _UsageError("--driver command requires --adapter-argv FILE")
                if not a.surface or not a.geometry:
                    raise _UsageError("--driver command requires --surface and --geometry")
                from ux_recast.evidence import command_measure
                result = command_measure.measure_command(
                    a.adapter_argv, parts, props,
                    surface=a.surface, state=a.state, geometry=a.geometry,
                    scale=a.scale, revision=a.revision,
                )
            else:
                if not a.url:
                    raise _UsageError("web measurement requires --url (or use --driver command --adapter-argv FILE)")
                from ux_recast.evidence import measure
                width, height = (int(n) for n in a.viewport.split("x"))
                result = measure.measure(a.url, parts, props, revision=a.revision, viewport=(width, height),
                                         device_pixel_ratio=a.dpr, engine=a.engine, ready=a.ready)
            a.out.parent.mkdir(parents=True, exist_ok=True)
            a.out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
            return result
        spec = load_spec(a.sheet)
        setup = spec.get("measurement", {})
        parts = json.loads(a.parts.read_text(encoding="utf-8")) if a.parts else setup.get("parts", {})
        if (a.driver == "command" or a.adapter_argv is not None) and a.url:
            raise _UsageError("--url and --driver command/--adapter-argv are mutually exclusive")
        measurer = None
        if a.driver == "command" or a.adapter_argv is not None:
            if a.adapter_argv is None:
                raise _UsageError("--driver command requires --adapter-argv FILE")
            surface = a.surface or setup.get("surface")
            if not surface:
                raise _UsageError("--driver command requires --surface (or measurement.surface in the sheet)")
            measurer = trace.command_measurer(
                a.adapter_argv,
                parts,
                surface=surface,
                expected_argv_sha256=setup.get("adapter_argv_sha256"),
            )
        else:
            url = a.url or setup.get("url")
            measurer = trace.page_measurer(url, parts, ready=a.ready or setup.get("ready")) if url else None
        reader = trace.SourceReader(a.repo)
        explanations = json.loads(a.explain.read_text(encoding="utf-8")) if a.explain else None
        report = trace.trace(spec["variables"], reader=reader, measurer=measurer, explanations=explanations)
        if a.sensitivity:
            report["sensitivity"] = trace.sensitivity(spec["variables"], a.sensitivity, reader=reader,
                                                      measurer=measurer, seed=a.seed)
            report["passed"] = report["passed"] and report["sensitivity"]["passed"]
        return report

    try:
        result = run()
    except _UsageError as error:
        sys.stderr.write(f"ux-recast document {a.verb}: error: {error}\n")
        return 2
    except ContractError as error:
        print(json.dumps({"valid": False, "field": error.field, "error": str(error)}))
        return 2
    except (ValueError, OSError) as error:
        print(json.dumps({"invoke": False, "error": str(error)}))
        return 2
    if result is None:
        return 0
    print(json.dumps(result, indent=2, ensure_ascii=True))
    return 0 if result.get("passed", True) else 1


def _emit(call):
    try:
        print(json.dumps(call(), indent=2, ensure_ascii=True))
        return 0
    except (ValueError, OSError) as error:
        print(json.dumps({"invoke": False, "error": str(error)}))
        return 2


def _compare(argv):
    from ux_recast.contracts import ContractError
    from ux_recast.records.viewer import render
    p = argparse.ArgumentParser(prog="ux-recast compare")
    p.add_argument("comparison", type=Path)
    p.add_argument("--moments", type=Path, help="paired observations and local screenshots")
    p.add_argument("--out", type=Path, required=True, help="new, self-contained HTML file")
    a = p.parse_args(argv)
    try:
        page = render(a.comparison, a.moments)
        with a.out.open("x", encoding="utf-8") as stream:
            stream.write(page)
    except (ContractError, OSError, ValueError) as error:
        print(f"Cannot create comparison: {error}", file=sys.stderr)
        return 2
    return 0


def _toolkit(argv):
    from ux_recast.toolkit import main
    return main(argv)


def _skills(argv):
    from ux_recast import skills
    if argv and argv[0] == "tool":
        if len(argv) < 2 or argv[1] in {"-h", "--help"}:
            usage = "usage: ux-recast skills tool <coverage|reference> [-- ARGS...]\n"
            if len(argv) >= 2:
                sys.stdout.write(usage)
                return 0
            sys.stderr.write(usage)
            return 2
        try:
            return skills.run_tool(argv[1], argv[2:])
        except (ValueError, OSError) as error:
            print(json.dumps({"invoke": False, "error": str(error)}))
            return 2
    p = argparse.ArgumentParser(prog="ux-recast skills")
    verbs = p.add_subparsers(dest="verb", required=True)
    sync_p = verbs.add_parser("sync")
    sync_p.add_argument("--scope", choices=["project", "user"], default="project")
    sync_p.add_argument("--project", type=Path, default=None)
    sync_p.add_argument("--dry-run", action="store_true")
    sync_p.add_argument("--update", action="store_true")
    a = p.parse_args(argv)
    try:
        out = skills.sync_skills(scope=a.scope, project=a.project, dry_run=a.dry_run, update=a.update)
    except (ValueError, OSError) as error:
        print(json.dumps({"invoke": False, "error": str(error)}))
        return 2
    print(json.dumps(out, indent=2, ensure_ascii=True))
    return out["exit_code"]


def _capture(argv):
    from ux_recast.evidence import cli_capture
    p = argparse.ArgumentParser(prog="ux-recast capture")
    verbs = p.add_subparsers(dest="verb", required=True)
    cli_p = verbs.add_parser("cli")
    cli_p.add_argument("--steps", type=Path, required=True, help="ux-recast/cli-steps@1 JSON file")
    cli_p.add_argument("--out", type=Path, required=True, help="output directory for transcript.json and <id>.txt")
    cli_p.add_argument("--workspace", type=Path, default=None, help="optional workspace root to normalize and contain step cwd")
    a = p.parse_args(argv)
    return _emit(lambda: cli_capture.capture_cli(a.steps, a.out, workspace=a.workspace))


def _doctor(argv):
    from ux_recast import skills
    p = argparse.ArgumentParser(prog="ux-recast doctor")
    p.add_argument("--scope", choices=["project", "user"], default="project")
    p.add_argument("--project", type=Path, default=None)
    p.add_argument("--strict", action="store_true")
    p.add_argument("--json", action="store_true", dest="as_json")
    a = p.parse_args(argv)
    try:
        out = skills.doctor(scope=a.scope, project=a.project, strict=a.strict)
    except (ValueError, OSError) as error:
        print(json.dumps({"invoke": False, "error": str(error)}))
        return 2
    print(json.dumps(out, indent=2, ensure_ascii=True))
    return out["exit_code"]


COMMANDS = {"control": _control, "packet": _packet, "review": _review, "findings": _findings, "compare": _compare,
            "rubric": _rubric, "validate": _validate, "lessons": _lessons, "document": _document,
            "skills": _skills, "capture": _capture, "doctor": _doctor, "toolkit": _toolkit}


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] in {"-h", "--help"}:
        sys.stdout.write(HELP_TEXT)
        return 0
    if not argv:
        names = ", ".join(sorted(COMMANDS))
        sys.stderr.write(
            f"ux-recast: missing command\n"
            f"Available commands: {names}\n"
            f"Run 'ux-recast --help' for usage.\n"
        )
        return 2
    if argv[0] not in COMMANDS:
        names = ", ".join(sorted(COMMANDS))
        sys.stderr.write(
            f"ux-recast: unknown command {argv[0]!r}\n"
            f"Available commands: {names}\n"
            f"Run 'ux-recast --help' for usage.\n"
        )
        return 2
    return COMMANDS[argv[0]](argv[1:])


if __name__ == "__main__":
    sys.exit(main())
