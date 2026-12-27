"""Inspect what the local evaluator actually receives. No dispatch or network."""
import json
from pathlib import Path
import struct
import zlib

import pytest

from ux_recast.contracts import validate
from ux_recast.cycle.control import execute
from ux_recast.providers import local_agent, lugos_autowork as packets


NOTES = "comparison-note-7a61"
ANSWER = "answer-key-2b15"
DISCOVERY = "discovery-reply-79bb"
FIX = "move focus to #original-row"
GOAL = "Return to the invoice you opened and check its score"


def checkpoint(root, legacy):
    task = dict(flow="invoices", goal=GOAL, starting_conditions="Invoice list open", device_input="Keyboard",
                expected_outcome=ANSWER, source="private/flows.md", assumptions=[NOTES], acceptance=[FIX],
                comparison_notes=NOTES, answer_key=ANSWER, discovery={"reply": DISCOVERY})
    if not legacy:
        task["ux_context"] = dict(surface="web", target="desktop", stress="small screen", note=NOTES)
    (root / "task.json").write_text(json.dumps(task), encoding="utf-8")
    execute(root, "session", ["mode", "once", "--scope", "invoices"])
    return execute(root, "session", ["checkpoint", "--id", "first", "--stage", "implementation",
                                     "--affected", "invoices", "--task", str(root / "task.json")])["run_id"]


def test_only_visible_fixture_values_survive_without_screenshots(tmp_path):
    import runpy
    from pathlib import Path
    from ux_recast.providers.lugos_autowork_evidence import project

    cycle = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/fixture_cycle.py"))
    steps = []
    for index in range(8):
        shot = f"step-{index}.png"
        (tmp_path / shot).write_bytes(png())
        steps.append({"step": f"step-{index}", "visible_text": "same page " * 200, "screenshot": shot,
                      "name": "private-name", "email": "private-address", "request": "private-body",
                      "visible_contact_fields": {"Your name": "Alex Morgan" if index == 6 else "",
                                                 "Email address": "alex@" if index == 6 else "",
                                                 "What do you need help with?": "private-value",
                                                 "Password": "private-secret"}})
    (tmp_path / "flow.json").write_text(json.dumps(steps))
    cycle["bundle_evidence"](tmp_path, tmp_path, {"flow": "ok"})
    evidence = json.loads((tmp_path / "evidence.json").read_bytes())
    assert len(evidence["screenshots"]) == 5
    result = project(evidence, [], plan=False)["observations"]
    assert "private-" not in json.dumps(result)
    assert result[6]["visible_contact_fields"] == {"Your name": "Alex Morgan", "Email address": "alex@",
                                                 "What do you need help with?": "[redacted]"}
    assert result[7]["visible_contact_fields"]["Your name"] == ""
    assert len(result[6]["visible_text"]) <= 600


def png(comment=None):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
            + (chunk(b"tEXt", b"Comment\0" + comment.encode()) if comment else b"")
            + chunk(b"IDAT", zlib.compress(b"\0\xaa\xbb\xcc")) + chunk(b"IEND", b""))


@pytest.mark.parametrize("legacy", [True, False])
@pytest.mark.parametrize("mode", ["walkthrough", "review"])
def test_claimed_request_only_carries_visible_evidence(tmp_path, legacy, mode):
    run = checkpoint(tmp_path, legacy)
    notes = tmp_path / "private"
    notes.mkdir()
    (notes / "flows.md").write_text(NOTES, encoding="utf-8")
    (notes / "answer.json").write_text(json.dumps({"stdout": "Invoice 12", "expected": ANSWER,
                                                   "discovery": DISCOVERY}), encoding="utf-8")
    evidence = {"plan": FIX,
                "observations": [{"step": "Back", "visible_text": "Invoice list",
                                  "focused_element": {"text": "Search", "id": "expected-selector"},
                                  "test": ANSWER, "screenshot": "private/fix.png", "recommendation": FIX,
                                  "comparison": {"notes": NOTES}, "discovery": {"reply": DISCOVERY}}],
                "coverage": {"failing": [ANSWER], "score": "private-score"},
                "transcripts": [{"label": NOTES, "path": "private/answer.json"}]}
    if mode == "walkthrough" or not legacy:
        image = notes / "expected-selector.png"
        image.write_bytes(png(ANSWER))
        evidence["screenshots"] = ["private/expected-selector.png"]
    (tmp_path / "evidence.json").write_text(json.dumps(evidence), encoding="utf-8")
    prepared = local_agent.prepare(tmp_path, "session", run, "evidence.json", mode=mode)
    packet = prepared["packet"]
    validate("packet", packet)
    handed = packets.prompt(tmp_path, "session", run)
    request = packet["request"]
    assert request["task"] == handed["task"]
    assert packets.digest(handed["task"].encode()) == handed["task_sha256"]
    assert all(value in handed["task"] for value in (GOAL, "Invoice 12", "Search", "Keyboard"))
    for payload in (request, handed):
        serialized = json.dumps(payload, ensure_ascii=False).replace("\\\\", "/")
        for secret in (NOTES, ANSWER, DISCOVERY, FIX, "private-score", "expected-selector", "private/"):
            assert secret not in serialized
    if mode == "walkthrough" or not legacy:
        if mode == "walkthrough":
            assert request["required_capabilities"] == ["image_input"]
        assert handed["visual_inputs"] == request["visual_inputs"]
        attachment, = map(Path, handed["visual_inputs"])
        assert attachment.read_bytes() == png()
        assert image.read_bytes() == png(ANSWER)
        attachment.write_bytes(png(NOTES))
        with pytest.raises(ValueError, match="changed"):
            packets.prompt(tmp_path, "session", run)


def test_detector_locations_are_local_and_cannot_supply_the_solution(tmp_path, monkeypatch):
    run = checkpoint(tmp_path, False)
    (tmp_path / "evidence.json").write_text(json.dumps({"observations": ["Invoice list"]}), encoding="utf-8")
    (tmp_path / "private.html").write_text("<main>Invoice list</main>", encoding="utf-8")
    monkeypatch.setattr(packets.impeccable_detect, "detect", lambda target: {
        "status": "findings", "target": target, "provenance": {"arguments": [target]},
        "findings": [{"rule_id": "contrast", "file": target, "selector": ANSWER, "recommendation": FIX}]})
    local_agent.prepare(tmp_path, "session", run, "evidence.json", detect_target="private.html")
    task = packets.prompt(tmp_path, "session", run)["task"]
    assert '"rule_id": "contrast"' in task
    for secret in ("private.html", ANSWER, FIX):
        assert secret not in task


def test_claimed_attachment_cannot_be_redirected_to_original(tmp_path):
    run = checkpoint(tmp_path, True)
    (tmp_path / "answer.png").write_bytes(png(ANSWER))
    (tmp_path / "evidence.json").write_text(json.dumps({"observations": ["Invoice list"],
                                                        "screenshots": ["answer.png"]}), encoding="utf-8")
    local_agent.prepare(tmp_path, "session", run, "evidence.json", mode="walkthrough")
    folder = packets.folder_for(tmp_path, "session", run)
    packet = packets.load_packet(folder)
    packet["request"]["visual_inputs"] = [str(tmp_path / "answer.png")]
    packets.write_json(folder / "packet.json", packet)
    with pytest.raises(ValueError, match="changed"):
        packets.prompt(tmp_path, "session", run)


def test_unsigned_archives_cannot_be_dispatched(tmp_path):
    run = checkpoint(tmp_path, True)
    (tmp_path / "evidence.json").write_text(json.dumps({"observations":["A visible row"]}), encoding="utf-8")
    local_agent.prepare(tmp_path, "session", run, "evidence.json", mode="walkthrough")
    folder = packets.folder_for(tmp_path, "session", run)
    packet = packets.load_packet(folder)
    del packet["request_sha256"]
    packets.write_json(folder / "packet.json", packet)
    with pytest.raises(ValueError, match="Rebuild before claiming"):
        packets.prompt(tmp_path, "session", run)
