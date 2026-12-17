"""Exercise the portable skill from a user project, without installed providers."""

import hashlib
import io
import json
from pathlib import Path
import runpy
import subprocess
import sys
import zipfile

import pytest


SCRIPT = Path(__file__).resolve().parents[1] / "skills/explore-interactions/scripts/design_reference.py"


def invoke(tmp_path, *args, data=None, fails=False):
    if data is not None:
        (tmp_path / "export").write_bytes(data)
        args = (*args, "--file", "export")
    run = subprocess.run(
        [sys.executable, "-I", str(SCRIPT), *args], capture_output=True, cwd=tmp_path,
        text=True, encoding="utf-8", timeout=10,
    )
    if fails:
        assert run.returncode != 0 and not run.stdout
        assert "Traceback" not in run.stderr
        return run.stderr
    assert run.returncode == 0, run.stderr
    result = json.loads(run.stdout)
    assert result["sha256"] == hashlib.sha256(data).hexdigest()
    assert result["source"] == "file"
    return result


def test_guidelines_rank_the_requested_issue_and_allow_no_match(tmp_path):
    csv = (
        "Category,Issue,Do,Don't,Platform,Severity\n"
        "Input,Gesture conflicts,Support tap,Avoid drag only,Mobile,High\n"
        "Input,Keyboard input,Show focus,Hide focus,Web,High\n"
    ).encode("utf-8-sig")
    out = invoke(tmp_path, "guidance", "keyboard INPUT", data=csv)
    assert out["matches"][0]["Do"] == "Show focus"
    assert invoke(tmp_path, "guidance", "absent", data=csv)["matches"] == []


def test_description_is_searchable_and_stopwords_have_no_weight(tmp_path):
    csv = b"Category,Issue,Do,Don't,Platform,Severity,Description\nForm,Retry,Keep,Clear,Web,High,Restore draft after timeout\n"
    assert invoke(tmp_path, "guidance", "restore draft", data=csv)["matches"][0]["Issue"] == "Retry"
    assert invoke(tmp_path, "guidance", "the and an", data=csv)["matches"] == []


def library_search(folder, *options):
    proc = subprocess.run([sys.executable, "-I", str(SCRIPT), "guidance", *options, "--library", str(folder)],
                          capture_output=True, text=True, timeout=10)
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)


def test_library_search_keeps_distinct_conditions_and_ignores_code(tmp_path):
    (tmp_path / "charts.csv").write_text(
        "Data Type,Keywords,Best Chart Type,When to Use,When NOT to Use\n"
        "Threshold,breach,Marker,Fixed limit,No benchmark\n"
        "Ranking,order,Sorted bars,Several categories,Tracking time\n", encoding="utf-8")
    (tmp_path / "stacks").mkdir()
    (tmp_path / "stacks" / "app.csv").write_text(
        "Guideline,Description,Code Good\nCaller,Focus restore,breach ranking example\n", encoding="utf-8")
    result = library_search(tmp_path, "how to show a threshold breach and a ranking")
    assert result["datasets"] == 2
    assert [row["Data Type"] for row in result["matches"]] == ["Threshold", "Ranking"]
    assert result["matches"][0]["When NOT to Use"] == "No benchmark"
    assert result["matches"][1]["dataset"] == "charts"
    assert library_search(tmp_path, "restore focus", "--domain", "charts")["matches"] == []


def test_finding_search_uses_observation_and_keeps_private_text_local(tmp_path):
    (tmp_path / "ux-guidelines.csv").write_text(
        "Issue,Description,Do,Don't\nContext,Scroll position,Restore,Reset\nLabels,Placeholder,Label,Hide\n",
        encoding="utf-8")
    (tmp_path / "report.json").write_text(json.dumps({"findings": [
        {"id": "F1", "observed": "scroll position lost for sample123", "proposed_correction": "Labels"},
        {"id": "F2", "observed": "Labels"},
    ]}), encoding="utf-8")
    result = library_search(tmp_path, "F1", "--finding", str(tmp_path / "report.json"))
    assert [item["Issue"] for item in result["matches"]] == ["Context"]
    assert "sample123" not in json.dumps(result)


def test_penpot_resolves_links_by_id_even_when_shapes_come_later(tmp_path):
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as z:
        z.writestr("manifest.json", '{"type":"penpot/export-files","version":1}')
        z.writestr("files/f/pages/p.json", json.dumps({
            "id": "p", "name": "Flow", "flows": {"1": {"name": "Review", "startingFrame": "b"}},
        }))
        z.writestr("files/f/pages/p/a.json", json.dumps({
            "id": "a", "name": "Compare", "frameId": "b", "interactions": [
                {"eventType": "click", "actionType": "navigate", "destination": "c"},
                {"eventType": "mouse-enter", "actionType": "open-overlay", "destination": "missing"},
                {"eventType": "click", "actionType": "prev-screen"},
            ],
        }))
        for key, label in [("b", "Start"), ("c", "Result")]:
            z.writestr(f"files/f/pages/p/{key}.json", json.dumps({"id": key, "name": label}))
        z.writestr("objects/private.json", "not a shape")
    out = invoke(tmp_path, "penpot", data=data.getvalue())
    assert out["starts"] == [{"page": "Flow", "flow": "Review", "frame": "Start"}]
    link, missing, back = out["links"]
    assert (link["page"], link["frame"], link["control"], link["to"]) == ("Flow", "Start", "Compare", "Result")
    assert missing["unresolved"] == "missing" and missing["to"] is None
    assert back["action"] == "prev-screen" and "unresolved" not in back


def test_remote_lookups_are_limited_to_the_named_public_artifact():
    url = runpy.run_path(str(SCRIPT))["public_url"]
    assert url("guidance", "sensitive search") == url("guidance", "different query")
    assert url("21st", "user/tabs") == "https://21st.dev/r/user/tabs"
    assert url("magicui", "lens") == "https://magicui.design/r/lens.json"
    assert url("tweakcn", "example") == "https://tweakcn.com/r/themes/example.json"
    with pytest.raises(ValueError):
        url("penpot", None)


def test_theme_pairs_modes_without_guessing_missing_values(tmp_path):
    data = {"name": "test", "cssVars": {"light": {"primary": "#fff", "ring": "red"}, "dark": {"primary": "#111"}}}
    out = invoke(tmp_path, "tweakcn", data=json.dumps(data).encode())
    assert out["tokens"]["primary"] == {"light": "#fff", "dark": "#111"}
    assert out["tokens"]["ring"]["dark"] is None


@pytest.mark.parametrize("provider", ["magicui", "21st"])
def test_registry_reader_only_returns_metadata(tmp_path, provider):
    data = {"name": "tabs", "type": "registry:ui", "dependencies": ["example"],
            "files": [{"path": "ui/tabs.tsx", "content": "untrusted code"}]}
    out = invoke(tmp_path, provider, data=json.dumps(data).encode())
    assert out["files"] == ["ui/tabs.tsx"] and out["dependencies"] == ["example"]
    assert out["status"] == "manifest" and "untrusted code" not in str(out)


def test_21st_access_response_cannot_look_like_a_download(tmp_path):
    data = b'{"reason":"authentication_required","component":{"name":"tabs","author":"example"}}'
    out = invoke(tmp_path, "21st", data=data)
    assert out["status"] == "authentication_required" and out["name"] == "tabs"
    assert "files" not in out


@pytest.mark.parametrize("args,data", [
    (["penpot"], b"unsupported export"),
    (["tweakcn"], b'{"name":"theme","cssVars":{}}'),
    (["magicui"], b'{"name":"empty"}'),
    (["guidance", "tap"], b"some other csv"),
    (["magicui", "../other", "--live"], None),
    (["21st", "author/name?key=x", "--live"], None),
    (["tweakcn", "sample"], None),
])
def test_incompatible_or_ambiguous_input_fails_cleanly(tmp_path, args, data):
    assert "error:" in invoke(tmp_path, *args, data=data, fails=True)
