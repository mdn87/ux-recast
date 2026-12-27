"""Project captured evidence onto what the evaluator can observe.

Explicit text excerpts and visible pixels still require curation by the caller.
Keep private paths and hashes in the local source ledger, outside the request.
"""
import json
from pathlib import Path
import tempfile
import zlib


_CONTACT_EXAMPLES = {
    "Your name": ("", "Alex Morgan"),
    "Email address": ("", "alex@", "alex@example.test"),
    "What do you need help with?": ("", "Please help me change my delivery date."),
}


def visible_contact_fields(fields):
    """Only the synthetic contact fixture's labeled, visible values are public."""
    if not isinstance(fields, dict):
        return {}
    return {label: fields[label] if fields[label] in allowed else "[redacted]"
            for label, allowed in _CONTACT_EXAMPLES.items()
            if isinstance(fields.get(label), str)}


def visible(record):
    if isinstance(record, str):
        return record
    if not isinstance(record, dict):
        return None
    keys = ("step", "action", "visible", "visible_text", "visible_result", "text", "message",
            "stdin", "stdout", "stderr", "exit_code", "timed_out")
    result = {k: record[k] for k in keys if isinstance(record.get(k), (str, int, float))}
    if fields := visible_contact_fields(record.get("visible_contact_fields")):
        result["visible_contact_fields"] = fields
    focus = record.get("focused_element")
    if isinstance(focus, dict):
        result["focused_element"] = {k: focus[k] for k in ("tag", "text", "role", "name")
                                     if isinstance(focus.get(k), str)}
    elif "focused_element" in record and focus is None:
        result["focused_element"] = None
    return result


def transcript(path, text):
    """A structured capture may also contain commands, filenames and test metadata."""
    if path.suffix.lower() == ".jsonl":
        records = [json.loads(line) for line in text.splitlines() if line.strip()]
    elif path.suffix.lower() == ".json":
        records = json.loads(text)
        if isinstance(records, dict):
            records = records.get("steps", [records])
    else:
        # Text captures produced by cli_capture have a private invocation header.
        capture = text.replace("\r\n", "\n")
        if capture.startswith("step: ") and "\nargv: " in capture and "\n--- stdout ---" in capture:
            return capture[capture.index("\n--- ") + 1:]
        return text
    if not isinstance(records, list):
        records = [records]
    excerpts = [value for record in records if (value := visible(record))]
    if not excerpts:
        raise ValueError("Supply an explicit visible transcript excerpt")
    return json.dumps(excerpts, ensure_ascii=False)


def project(evidence, transcripts, *, plan):
    result = {}
    if "observations" in evidence:
        result["observations"] = [value for item in evidence["observations"] if (value := visible(item))]
    if transcripts:
        result["transcripts"] = transcripts
    if plan and evidence.get("plan"):
        flow = evidence["plan"]
        if isinstance(flow, dict):
            flow = flow.get("steps", [flow])
        result["plan"] = ([value for step in flow if (value := visible(step))]
                          if isinstance(flow, list) else visible(flow))
    if not any(result.values()):
        raise ValueError("Include visible observations, a plan for a plan checkpoint, or transcript excerpts")
    return result


def detector(report):
    """Keep advisory rule hits without the detector's paths, selectors or invocation."""
    keys = ("rule_id", "rule_name", "kind", "category", "line", "tool_severity", "advisory")
    return {"status": report["status"],
            "findings": [{k: hit[k] for k in keys if k in hit} for hit in report["findings"]]}


def _png(data):
    """Retain pixel and colour information, excluding optional text and EXIF chunks."""
    clean = bytearray(data[:8])
    offset = 8
    while offset + 12 <= len(data):
        end = offset + 12 + int.from_bytes(data[offset:offset + 4], "big")
        kind = data[offset + 4:offset + 8]
        if end > len(data) or zlib.crc32(data[offset + 4:end - 4]) != int.from_bytes(data[end - 4:end], "big"):
            break
        if kind in (b"IHDR", b"PLTE", b"IDAT", b"IEND", b"tRNS", b"gAMA", b"cHRM", b"sRGB"):
            clean.extend(data[offset:end])
        if kind == b"IEND":
            return bytes(clean)
        offset = end
    raise ValueError("Invalid PNG evidence")


def _webp(data):
    # Read chunk identifiers only. A byte sequence in compressed pixels is not metadata.
    offset = 12
    while offset + 8 <= len(data):
        kind = data[offset:offset + 4]
        size = int.from_bytes(data[offset + 4:offset + 8], "little")
        if kind not in (b"VP8X", b"VP8L", b"VP8 ", b"ALPH"):
            raise ValueError("Supply a static metadata-free WebP or a PNG screenshot")
        offset += 8 + size + size % 2
    if offset != len(data) or len(data) != int.from_bytes(data[4:8], "little") + 8:
        raise ValueError("Invalid WebP evidence")


def attachment(root, path, data):
    """Give the evaluator a neutral filename. Never edit a project screenshot."""
    suffix = path.suffix.lower()
    if suffix == ".png" and data.startswith(b"\x89PNG\r\n\x1a\n"):
        data = _png(data)
    elif suffix in (".jpg", ".jpeg") and data.startswith(b"\xff\xd8") and data.endswith(b"\xff\xd9"):
        # EXIF can change display orientation. Require a curated export instead of
        # silently changing the visible evidence when stripping it.
        if any(b"\xff" + bytes([tag]) in data for tag in (*range(0xe1, 0xf0), 0xfe)):
            raise ValueError("Supply a metadata-free JPEG or a PNG screenshot")
    elif suffix == ".webp" and data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        _webp(data)
    else:
        raise ValueError("Expected a PNG, JPEG or WebP walkthrough screenshot")
    directory = root / ".ux-review" / "visuals"
    if not directory.resolve().is_relative_to(root):
        raise ValueError("Visual evidence must remain in the workspace")
    directory.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=directory, prefix="view-", suffix=suffix, delete=False) as output:
        output.write(data)
    return Path(output.name), data
