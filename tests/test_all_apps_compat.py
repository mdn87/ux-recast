"""Phase 0 compatibility gate for #9 (all-apps support): G1-G6.

Pins byte-identical legacy packet assembly, legacy comparison --moments HTML,
archived record validation, rubric v2 digests, zero ux_context collisions in
archived tasks, and the pre-Phase-2 trace.sensitivity baseline.
"""
import hashlib
import json
from pathlib import Path

import pytest

from tests.docs import helpers
from ux_recast import rubric
from ux_recast.contracts import validate
from ux_recast.docs import trace
from ux_recast.providers import lugos_autowork
from ux_recast.records import viewer

ROOT = Path(__file__).resolve().parents[1]

# Pinned from unmodified codebase before #9 feature changes (Phase 0).
G2_MOMENTS_HTML_SHA256 = "071a0c7b39eef6c950c7b5ccf914edd09e69fb750f8eb6c8e22ead7c4f820407"
G2_TEMPLATE_HTML_SHA256 = "27edac7eb1e78f2978e493798d0d579561f6e359bfa623635eae66fbd22727ae"
G4_RUBRIC_PINS = {
    "rubric.md": "151a63d36374bdcba28cf07590ef1027f9f168dcd7c427680b997547db90dbb4",
    "autowork-reviewer.md": "a6ba939e3737f3c75c5369b5ce6345533b1cd7bbd514b4a55b689afddf8d339d",
    "walkthrough.md": "939abcc15e9128e984c81f30236c88e66e1361a771165b74e03be2ae811b97a6",
}


def _portable_packet_json(pkt: dict, workspace: Path) -> str:
    """Replace ephemeral tmp workspace paths with a cross-OS placeholder."""
    cloned = json.loads(json.dumps(pkt))
    ws_str = str(workspace)
    assert cloned["request"]["workspace"] == ws_str
    cloned["request"]["workspace"] = "<WORKSPACE>"
    cloned["sources"] = {
        "<WORKSPACE>/" + Path(k).relative_to(workspace).as_posix(): v
        for k, v in cloned["sources"].items()
    }
    return json.dumps(cloned, sort_keys=True, ensure_ascii=False)


def test_g1_legacy_packet_byte_identical(tmp_path):
    ws = tmp_path.resolve()
    ev = ws / "evidence.json"
    ev.write_text(
        json.dumps({"observations": [{"step": "submit", "visible": "error"}], "screenshots": []}),
        encoding="utf-8",
    )
    task = json.loads((ROOT / "fixtures/contact-request/task.json").read_text(encoding="utf-8"))
    state = {"mode": "once", "scope": ["contact-request"]}
    run = {
        "run_id": "run000000001",
        "checkpoint": ["b1", "implementation", "contact-request"],
        "task": task,
        "budget": {
            "review_passes": 1,
            "repair_batches": 1,
            "verification_passes": 1,
            "max_actionable_findings": 5,
        },
    }
    review_pkt = lugos_autowork.build_packet(ws, state, run, ev, mode="review", detect_target=None)
    walkthrough_pkt = lugos_autowork.build_packet(ws, state, run, ev, mode="walkthrough", detect_target=None)

    # Legacy packets without ux_context keep repository_read and full task payload byte-identically.
    assert review_pkt["request"]["required_capabilities"] == ["repository_read"]
    assert walkthrough_pkt["request"]["required_capabilities"] == ["repository_read"]
    assert hashlib.sha256(_portable_packet_json(review_pkt, ws).encode("utf-8")).hexdigest() == (
        "a060788556b49d21ffe46ff532ba4258723aab55429d6c2f41ab01fc06266130"
    )
    assert hashlib.sha256(_portable_packet_json(walkthrough_pkt, ws).encode("utf-8")).hexdigest() == (
        "567ba272a04279e016969c3ea5fe116f6cd6e19b9f79913e6b406d9284a80736"
    )


def test_g2_legacy_moments_html_byte_identical():
    html = viewer.render(
        ROOT / "docs/evidence/fixture-cycle-002/comparison.json",
        ROOT / "docs/evidence/contact-recovery.moments.json",
    )
    assert hashlib.sha256(html.encode("utf-8")).hexdigest() == G2_MOMENTS_HTML_SHA256

    html_template = viewer.render(ROOT / "templates/comparison.example.json", None)
    assert hashlib.sha256(html_template.encode("utf-8")).hexdigest() == G2_TEMPLATE_HTML_SHA256


def test_g3_archived_records_validate_unchanged():
    validate("task", json.loads((ROOT / "fixtures/contact-request/task.json").read_text(encoding="utf-8")))
    validate("comparison", json.loads((ROOT / "templates/comparison.example.json").read_text(encoding="utf-8")))
    validate("comparison", json.loads((ROOT / "docs/evidence/fixture-cycle-002/comparison.json").read_text(encoding="utf-8")))
    for pkt_path in [
        ROOT / "docs/evidence/fixture-cycle-001/packet.json",
        ROOT / "docs/evidence/fixture-cycle-002/packet.json",
        ROOT / "tests/corpus/lugos-2026-10-24/packet-implementation.json",
        ROOT / "tests/corpus/lugos-2026-10-24/packet-plan.json",
        ROOT / "tests/corpus/lugos-2026-11-02/packet-image.json",
        ROOT / "tests/corpus/lugos-2026-11-02/packet-text.json",
    ]:
        validate("packet", json.loads(pkt_path.read_text(encoding="utf-8")))


def test_g4_rubric_v2_digests_unchanged():
    assert rubric.version() == "2"
    for name, expected in G4_RUBRIC_PINS.items():
        assert hashlib.sha256(rubric.read_bytes(name)).hexdigest() == expected


def test_g5_archived_tasks_have_no_ux_context_collision():
    task_files = [ROOT / "fixtures/contact-request/task.json"]
    for pkt_path in sorted(ROOT.glob("docs/evidence/**/packet.json")):
        data = json.loads(pkt_path.read_text(encoding="utf-8"))
        assert "ux_context" not in data
    for tf in task_files:
        data = json.loads(tf.read_text(encoding="utf-8"))
        assert "ux_context" not in data


def test_g6_sensitivity_baseline_recorded(tmp_path):
    rev = helpers.make_project(tmp_path)
    result = trace.sensitivity(
        helpers.entries(rev),
        40,
        reader=trace.SourceReader(tmp_path),
        measurer=helpers.FakeMeasurer(helpers.TRUE_VALUES),
        seed=7,
    )
    assert result["seeded"] >= 25
    assert result["caught"] == result["seeded"]
    assert result["missed"] == []
