"""Agent-facing suggestions stay grounded in the offline comparison the user can reopen."""
import json
import subprocess

import pytest

from ux_recast import toolkit

BROAD = "save favorite resize panes sort table zoom canvas clear search select shapes seek video"


def call(capsys, *args):
    assert toolkit.main([str(a) for a in args]) == 0
    return json.loads(capsys.readouterr().out)


@pytest.mark.parametrize("query,key,extra", [
    ("inspect dependencies", "canvas-navigation", "dependencies"),
    ("reverse preview", "inline-preview", "retarget"),
    ("filter queue jobs by waiting minutes", "linked-queue-range", None),
    ("which corner was cut away", "specimen-inspection", None),
    ("select a range in a tree", "tree-navigation", None),
    ("reorder a board", "responsive-board", None),
])
def test_specific_exercise_links_match_the_compared_task(capsys, browser, tmp_path, query, key, extra):
    gallery = tmp_path / "new gallery.html"
    result = call(capsys, "suggest", query, "--out", gallery)
    assert result["catalog_revision"] == "4"
    card = result["suggestions"][0]
    assert (card["id"], card["exercise"]) == (key, extra)
    assert card["why"] and card["skip_when"] and card["acceptance_check"]
    assert card["plain"] != card["enhanced"]
    found = call(capsys, "search", query, "--view", "scenarios")["suggestions"][0]
    assert found["task"] == card["task"] and found["exercise"] == extra
    assert card == call(capsys, "suggest", query, "--gallery", gallery)["suggestions"][0]
    page = browser.new_page()
    try:
        page.context.set_offline(True)
        for side in ("plain", "enhanced"):
            page.goto(card["previews"][side])
            page.locator("#step:enabled").wait_for(timeout=3000)
            assert page.locator("#title").text_content() == card["title"]
            assert page.locator("#task").text_content() == card["task"]
            assert page.locator("#exercise").input_value() == (extra or "")
            assert page.locator("#" + side).get_attribute("aria-pressed") == "true"
            assert card["acceptance_check"] in page.locator("#checks").text_content()
    finally:
        page.close()


def test_checks_all_exercises_and_avoids_unearned_previews(capsys, tmp_path):
    from ux_recast import scenarios
    cat = json.loads(toolkit.load_bundle()["files"][toolkit.art.SCENARIOS])
    entries = [e for e in cat["entries"] if e["kind"] == "comparison"]
    for row in entries:
        for example in [row] + row.get("exercises", []):
            assert example["advice"]["why"] and example["advice"]["skip_when"]
    entries[0]["advice"]["why"] = ""
    with pytest.raises(ValueError, match="advice"):
        scenarios.validate(cat)
    assert len(call(capsys, "suggest", BROAD)["suggestions"]) == 3
    for bad in ("filter coffee beans", "cursor-craft", "ux-writing"):
        assert not call(capsys, "suggest", bad)["suggestions"]
    mobile = call(capsys, "suggest", "reverse preview", "--surface", "mobile")["suggestions"][0]
    assert not mobile["previews"] and mobile["alternative"]
    old = tmp_path / "gallery.html"
    old.write_text("other release")
    assert toolkit.main(["suggest", "inspect dependencies", "--gallery", str(old)]) == 2
    assert old.read_text() == "other release"


def test_autowork_only_compares_known_tasks_when_requested(monkeypatch, capsys, tmp_path):
    from ux_recast import toolkit_suggestions as suggest
    workspace = tmp_path / "review"
    subprocess.run(["git", "init", "-q", str(workspace)], check=True)
    calls = []
    result = {"status": "completed", "run_id": "test-run", "selected_route": "fixture", "model": "fixture",
              "changed_paths": [], "worktree": None, "answer": '{"choice":2,"variant":"plain"}'}

    def transport(request):
        calls.append(request)
        return result

    monkeypatch.setattr(suggest, "_delegate", transport)
    query = BROAD + " privatecanary"
    original = call(capsys, "suggest", query)
    args = ["--autowork", workspace]
    call(capsys, "suggest", "filter coffee beans", *args)
    assert not calls
    answer = call(capsys, "suggest", query, *args)
    assert len(calls) == 1 and calls[0]["role"] == "explorer"
    assert calls[0]["task_class_hint"] == "review"
    assert calls[0]["required_capabilities"] == ["repository_read"]
    assert calls[0]["input_modalities"] == ["text"]
    assert "privatecanary" not in json.dumps(calls)
    assert answer["autowork"]["run_id"] == "test-run"
    assert answer["autowork"]["applied"] and answer["autowork"]["variant"] == "plain"
    assert answer["suggestions"][0] == original["suggestions"][1]
    for state, text in (("completed", '{"choice":18,"variant":"plain"}'),
                        ("completed", "untrusted"), ("held_verification_failed", '{"choice":2,"variant":"enhanced"}')):
        result.update(status=state, answer=text)
        safe = call(capsys, "suggest", query, *args)
        assert safe["suggestions"] == original["suggestions"] and not safe["autowork"]["applied"]
        assert "untrusted" not in json.dumps(safe)
    assert len(calls) == 4


def test_unknown_dispatch_never_overrides_local_result(monkeypatch, capsys, tmp_path):
    from ux_recast import toolkit_suggestions as suggest
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    attempts = []

    def timeout(request):
        attempts.append(request)
        raise TimeoutError("privatecanary")

    monkeypatch.setattr(suggest, "_delegate", timeout)
    answer = call(capsys, "suggest", "reverse preview", "--autowork", tmp_path)
    assert len(attempts) == 1 and answer["autowork"]["status"] == "unknown"
    assert answer["suggestions"][0]["exercise"] == "retarget"
    assert "privatecanary" not in json.dumps(answer)
