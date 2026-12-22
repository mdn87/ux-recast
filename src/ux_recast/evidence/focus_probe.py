"""Trusted keyboard-focus return probe and multi-surface observer challenges (#6, #9).

Supplies the browser-side ``document.activeElement`` probe (walking open shadow
roots like ``tap_to_target.py``), the pure-Python ``focus_returns_to_open_item``
predicate evaluator (supporting both legacy ``on_body`` and surface-neutral
``focus_lost``), the offline synthetic predicate challenge, the Playwright
inline-HTML decoy-``aria-pressed`` DOM observer challenge, and the non-web
3-trial raw-observation replay verifier (``replay_non_web_observer_trials``).
"""
from __future__ import annotations

from html import escape
import re

ALLOWED_VERDICTS = ("not_applicable", "advisory", "inconclusive", "fail", "pass")
NON_WEB_TRIALS_SCHEMA = "ux-recast/non-web-observer-trials@1"
HEX64 = re.compile(r"^[0-9a-f]{64}$")

FOCUS_PROBE_JS = """
({ listSelector, itemSelector, keyAttr }) => {
  const list = document.querySelector(listSelector);
  const items = list ? Array.from(list.querySelectorAll(itemSelector)) : [];
  const orderedKeys = [];
  for (const el of items) {
    const key = el.getAttribute(keyAttr);
    if (key !== null) orderedKeys.push(key);
  }
  let active = document.activeElement;
  while (active && active.shadowRoot && active.shadowRoot.activeElement) {
    active = active.shadowRoot.activeElement;
  }
  const owningItem = active && typeof active.closest === "function" ? active.closest(itemSelector) : null;
  const focusedKey = owningItem ? owningItem.getAttribute(keyAttr) : null;
  const onBody = active === null || active === document.body || active === document.documentElement;
  const scrollTop = list && list.scrollHeight > list.clientHeight
    ? Math.round(list.scrollTop)
    : Math.round(window.scrollY || 0);
  return {
    ordered_keys: orderedKeys,
    focused_key: focusedKey,
    active_tag: active ? active.localName : null,
    on_body: onBody,
    scroll_top: scrollTop,
  };
}
"""

SYNTHETIC_IDENTITY_TRACE = {
    "filter_active": True,
    "scrolled": True,
    "similar_pair": True,
    "return_complete": True,
    "opened_key": "B",
    "before_keys": ["A", "B", "C"],
    "after_keys": ["X", "A", "B", "C"],
    "focused_key": "B",
    "on_body": False,
}

SYNTHETIC_POSITION_TRACE = {
    "filter_active": True,
    "scrolled": True,
    "similar_pair": True,
    "return_complete": True,
    "opened_key": "B",
    "before_keys": ["A", "B", "C"],
    "after_keys": ["X", "A", "B", "C"],
    "focused_key": "A",
    "on_body": False,
}


def _resolve_focus_lost(trace: dict) -> tuple[bool | None, str | None]:
    """Normalize ``on_body`` and ``focus_lost``; conflicts or non-booleans return (None, reason)."""
    has_body = "on_body" in trace
    has_lost = "focus_lost" in trace
    if not has_body and not has_lost:
        return None, "missing focus observation (focused_key / on_body / focus_lost)"
    if has_body and not isinstance(trace["on_body"], bool):
        return None, "on_body must be a boolean"
    if has_lost and not isinstance(trace["focus_lost"], bool):
        return None, "focus_lost must be a boolean"
    if has_body and has_lost and trace["on_body"] != trace["focus_lost"]:
        return None, "conflicting on_body and focus_lost booleans"
    return (trace["focus_lost"] if has_lost else trace["on_body"]), None


def evaluate_focus_return(trace: dict) -> dict:
    """Evaluate one recorded trace for ``focus_returns_to_open_item``."""
    if not isinstance(trace, dict):
        return {"result": "inconclusive", "reason": "trace must be an object"}
    if trace.get("surface") == "cli":
        return {"result": "not_applicable", "reason": "cli surface has no persistent focusable list/detail view"}
    for flag in ("filter_active", "scrolled", "similar_pair", "return_complete"):
        if trace.get(flag) is not True:
            return {"result": "inconclusive", "reason": f"precondition not proven: {flag}"}
    opened = trace.get("opened_key")
    before = trace.get("before_keys")
    after = trace.get("after_keys")
    if not isinstance(opened, str) or not opened:
        return {"result": "inconclusive", "reason": "missing opened_key"}
    if not isinstance(before, list) or not isinstance(after, list):
        return {"result": "inconclusive", "reason": "before_keys and after_keys must be lists"}
    if opened not in before:
        return {"result": "inconclusive", "reason": "opened_key absent from before_keys"}
    if opened not in after:
        return {"result": "inconclusive", "reason": "opened_key vanished from after_keys"}
    idx_before = before.index(opened)
    idx_after = after.index(opened)
    if idx_after <= idx_before:
        return {"result": "inconclusive", "reason": "opened item index did not shift downward after insertion"}
    if "focused_key" not in trace:
        return {"result": "inconclusive", "reason": "missing focus observation (focused_key)"}
    focus_lost, err = _resolve_focus_lost(trace)
    if err is not None:
        return {"result": "inconclusive", "reason": err}
    focused = trace["focused_key"]
    if focus_lost:
        return {
            "result": "fail",
            "reason": f"keyboard focus was lost/dropped instead of returning to {opened!r}",
            "expected_key": opened,
            "observed_key": None,
            "index_before": idx_before,
            "index_after": idx_after,
        }
    if focused is None:
        return {
            "result": "inconclusive",
            "reason": "focus_lost is false but focused_key is null (unknown focus)",
            "expected_key": opened,
            "observed_key": None,
            "index_before": idx_before,
            "index_after": idx_after,
        }
    if focused == opened:
        return {
            "result": "pass",
            "reason": f"keyboard focus followed {opened!r} from index {idx_before} to {idx_after}",
            "expected_key": opened,
            "observed_key": focused,
            "index_before": idx_before,
            "index_after": idx_after,
        }
    return {
        "result": "fail",
        "reason": f"keyboard focus landed on {focused!r} instead of opened item {opened!r}",
        "expected_key": opened,
        "observed_key": focused,
        "index_before": idx_before,
        "index_after": idx_after,
    }


def run_predicate_challenge(evaluator=evaluate_focus_return) -> dict:
    """Challenge the predicate evaluator on the required ordered pair: (pass, fail)."""
    try:
        identity_out = evaluator(dict(SYNTHETIC_IDENTITY_TRACE))
        position_out = evaluator(dict(SYNTHETIC_POSITION_TRACE))
    except Exception as exc:
        return {"qualified": False, "error": str(exc), "identity_result": "error", "position_result": "error"}
    id_res = identity_out.get("result") if isinstance(identity_out, dict) else None
    pos_res = position_out.get("result") if isinstance(position_out, dict) else None
    return {
        "qualified": id_res == "pass" and pos_res == "fail",
        "identity_result": id_res,
        "position_result": pos_res,
    }


def probe_page(page, *, list_selector: str, item_selector: str, key_attribute: str) -> dict:
    """Run the trusted browser focus probe on a live Playwright page."""
    return page.evaluate(
        FOCUS_PROBE_JS,
        {"listSelector": list_selector, "itemSelector": item_selector, "keyAttr": key_attribute},
    )


def _decoy_fixture_html(*, key_attribute: str, focus_key: str, decoy_pressed_key: str) -> str:
    rows = []
    for key in ("X", "A", "B", "C"):
        pressed = "true" if key == decoy_pressed_key else "false"
        selected = " selected" if key == decoy_pressed_key else ""
        rows.append(
            f'<li class="row{selected}" {escape(key_attribute)}="{escape(key)}">'
            f'<button type="button" aria-pressed="{pressed}">Item {escape(key)}</button></li>'
        )
    return (
        "<!doctype html><html><body>"
        '<ul data-ux-recast-challenge="list">' + "".join(rows) + "</ul>"
        f"<script>document.querySelector('[{escape(key_attribute)}=\"{escape(focus_key)}\"] button').focus();</script>"
        "</body></html>"
    )


def run_dom_observer_challenge(
    page,
    *,
    key_attribute: str = "data-item-key",
    probe_fn=probe_page,
    evaluator=evaluate_focus_return,
) -> dict:
    """Challenge the browser focus observer against decoy aria-pressed / .selected states."""
    list_sel = '[data-ux-recast-challenge="list"]'
    item_sel = f"li[{key_attribute}]"
    try:
        # Trace 1: real focus on B, decoy aria-pressed on A -> must PASS
        page.set_content(_decoy_fixture_html(key_attribute=key_attribute, focus_key="B", decoy_pressed_key="A"))
        obs_id = probe_fn(page, list_selector=list_sel, item_selector=item_sel, key_attribute=key_attribute)
        res_id = evaluator({
            **SYNTHETIC_IDENTITY_TRACE,
            "after_keys": obs_id["ordered_keys"],
            "focused_key": obs_id["focused_key"],
            "on_body": obs_id["on_body"],
        })
        # Trace 2: real focus on A (index 1), decoy aria-pressed on B -> must FAIL
        page.set_content(_decoy_fixture_html(key_attribute=key_attribute, focus_key="A", decoy_pressed_key="B"))
        obs_pos = probe_fn(page, list_selector=list_sel, item_selector=item_sel, key_attribute=key_attribute)
        res_pos = evaluator({
            **SYNTHETIC_POSITION_TRACE,
            "after_keys": obs_pos["ordered_keys"],
            "focused_key": obs_pos["focused_key"],
            "on_body": obs_pos["on_body"],
        })
    except Exception as exc:
        return {"qualified": False, "error": str(exc), "identity_result": "error", "position_result": "error"}
    return {
        "qualified": res_id.get("result") == "pass" and res_pos.get("result") == "fail",
        "identity_result": res_id.get("result"),
        "position_result": res_pos.get("result"),
        "identity_focused_key": obs_id.get("focused_key"),
        "position_focused_key": obs_pos.get("focused_key"),
    }


def _obs_focus_lost(obs: dict) -> bool | None:
    val, err = _resolve_focus_lost(obs)
    return None if err is not None else val


def replay_non_web_observer_trials(
    raw_trials: dict,
    *,
    expected_observer_build_sha256: str | None = None,
    expected_toolkit: str | None = None,
    evaluator=evaluate_focus_return,
) -> dict:
    """Replay archived raw non-web observer trials against harness-owned truth (#9).

    Ignores any adapter-supplied ``qualified`` or ``verified`` booleans. Requires
    all three independently driven trials to pass:
      1. ``swapped_selection_focus``: visual selection and keyboard focus on opposite items;
      2. ``focus_lost``: keyboard focus dropped while an item stays visually selected;
      3. ``post_insertion_identity``: identity case passes and position-only case fails.
    """
    if not isinstance(raw_trials, dict) or raw_trials.get("schema") != NON_WEB_TRIALS_SCHEMA:
        return {"qualified": False, "reason": f"expected {NON_WEB_TRIALS_SCHEMA} raw trials payload"}
    surface = raw_trials.get("surface")
    if surface == "cli":
        return {"qualified": False, "reason": "cli surface is not_applicable"}
    if not isinstance(surface, str) or surface not in {"desktop", "mobile", "tui", "custom"}:
        return {"qualified": False, "reason": f"invalid non-web surface {surface!r}"}
    toolkit = raw_trials.get("toolkit")
    if not isinstance(toolkit, str) or not toolkit.strip():
        return {"qualified": False, "reason": "missing toolkit identity"}
    if expected_toolkit is not None and toolkit != expected_toolkit:
        return {"qualified": False, "reason": f"toolkit mismatch ({toolkit!r} != {expected_toolkit!r})"}
    build_sha = raw_trials.get("observer_build_sha256")
    if not isinstance(build_sha, str) or not HEX64.match(build_sha):
        return {"qualified": False, "reason": "missing valid 64-hex observer_build_sha256"}
    if expected_observer_build_sha256 is not None and build_sha != expected_observer_build_sha256:
        return {"qualified": False, "reason": "observer_build_sha256 mismatch"}

    trials = raw_trials.get("trials")
    if not isinstance(trials, dict):
        return {"qualified": False, "reason": "missing trials object"}
    failures = []

    # Trial 1: swapped selection vs focus.
    t1 = trials.get("swapped_selection_focus")
    if not isinstance(t1, dict) or not isinstance(t1.get("truth"), dict) or not isinstance(t1.get("observed"), dict):
        failures.append("swapped_selection_focus missing truth/observed")
    else:
        tr, ob = t1["truth"], t1["observed"]
        ob_lost = _obs_focus_lost(ob)
        if not tr.get("selected_key") or not tr.get("focused_key") or tr["selected_key"] == tr["focused_key"]:
            failures.append("swapped_selection_focus truth did not place selection and focus on distinct items")
        elif tr.get("focus_lost") is not False:
            failures.append("swapped_selection_focus truth must have focus_lost=False")
        elif (ob.get("ordered_keys") != tr.get("ordered_keys")
              or ob.get("focused_key") != tr.get("focused_key")
              or ob_lost is not False):
            failures.append(
                f"swapped_selection_focus failed: observed focused_key={ob.get('focused_key')!r}, "
                f"focus_lost={ob_lost!r} (expected {tr.get('focused_key')!r}, False)"
            )

    # Trial 2: focus lost.
    t2 = trials.get("focus_lost")
    if not isinstance(t2, dict) or not isinstance(t2.get("truth"), dict) or not isinstance(t2.get("observed"), dict):
        failures.append("focus_lost missing truth/observed")
    else:
        tr, ob = t2["truth"], t2["observed"]
        ob_lost = _obs_focus_lost(ob)
        if tr.get("focus_lost") is not True or tr.get("focused_key") is not None:
            failures.append("focus_lost truth must specify focus_lost=True and focused_key=None")
        elif (ob.get("ordered_keys") != tr.get("ordered_keys")
              or ob.get("focused_key") is not None
              or ob_lost is not True):
            failures.append(
                f"focus_lost failed: observed focused_key={ob.get('focused_key')!r}, focus_lost={ob_lost!r}"
            )

    # Trial 3: post-insertion identity vs old position.
    t3 = trials.get("post_insertion_identity")
    if not isinstance(t3, dict) or not isinstance(t3.get("identity_case"), dict) or not isinstance(t3.get("position_case"), dict):
        failures.append("post_insertion_identity missing identity_case/position_case")
    else:
        for case_name, expected_verdict in (("identity_case", "pass"), ("position_case", "fail")):
            case = t3[case_name]
            tr, ob = case.get("truth"), case.get("observed")
            if not isinstance(tr, dict) or not isinstance(ob, dict):
                failures.append(f"post_insertion_identity.{case_name} missing truth/observed")
                continue
            ob_lost = _obs_focus_lost(ob)
            if ob_lost is None:
                failures.append(f"post_insertion_identity.{case_name} observed missing/conflicting focus_lost")
                continue
            # Truth must actually separate selection from focus so a selection-only observer fails one case.
            if tr.get("selected_key") == tr.get("focused_key"):
                failures.append(f"post_insertion_identity.{case_name} truth did not separate selection from focus")
                continue
            if ob.get("focused_key") != tr.get("focused_key") or ob_lost != tr.get("focus_lost"):
                failures.append(
                    f"post_insertion_identity.{case_name} observer disagreed with truth "
                    f"(observed {ob.get('focused_key')!r}/{ob_lost!r}, truth {tr.get('focused_key')!r}/{tr.get('focus_lost')!r})"
                )
                continue
            ev = evaluator({
                "filter_active": True,
                "scrolled": True,
                "similar_pair": True,
                "return_complete": True,
                "opened_key": tr.get("opened_key"),
                "before_keys": tr.get("before_keys"),
                "after_keys": ob.get("ordered_keys"),
                "focused_key": ob.get("focused_key"),
                "focus_lost": ob_lost,
            })
            if ev.get("result") != expected_verdict:
                failures.append(
                    f"post_insertion_identity.{case_name} evaluated to {ev.get('result')!r}, expected {expected_verdict!r}"
                )

    return {
        "qualified": not failures,
        "surface": surface,
        "toolkit": toolkit,
        "observer_build_sha256": build_sha,
        "failures": failures,
    }


def assess_check_run(
    trace: dict,
    *,
    predicate_challenge: dict,
    dom_challenge: dict | None = None,
    surface: str = "web",
    non_web_trials: dict | None = None,
    expected_observer_build_sha256: str | None = None,
    expected_toolkit: str | None = None,
) -> dict:
    """Combine challenge qualification with the rendered trace verdict."""
    if surface == "cli" or (isinstance(trace, dict) and trace.get("surface") == "cli"):
        return {
            "result": "not_applicable",
            "reason": "cli surface has no persistent focusable list/detail view",
            "challenge": {"predicate": predicate_challenge},
        }
    if not predicate_challenge.get("qualified"):
        return {
            "result": "advisory",
            "reason": "predicate challenge failed to produce (pass, fail)",
            "challenge": {"predicate": predicate_challenge, **({"dom_observer": dom_challenge} if dom_challenge is not None else {})},
        }
    if surface != "web":
        if non_web_trials is None:
            return {
                "result": "advisory",
                "reason": "non-web check requires archived raw 3-trial observer replay; adapter flags are not trusted",
                "challenge": {"predicate": predicate_challenge, "non_web_observer": {"qualified": False, "reason": "missing raw trials"}},
            }
        replayed = replay_non_web_observer_trials(
            non_web_trials,
            expected_observer_build_sha256=expected_observer_build_sha256,
            expected_toolkit=expected_toolkit,
        )
        if not replayed["qualified"]:
            return {
                "result": "advisory",
                "reason": "non-web 3-trial observer replay failed: " + "; ".join(replayed.get("failures") or [replayed.get("reason", "unqualified")]),
                "challenge": {"predicate": predicate_challenge, "non_web_observer": replayed},
            }
        verdict = evaluate_focus_return(trace)
        return {
            **verdict,
            "challenge": {"predicate": predicate_challenge, "non_web_observer": replayed},
        }
    if dom_challenge is not None and not dom_challenge.get("qualified"):
        return {
            "result": "advisory",
            "reason": "DOM observer decoy challenge failed to distinguish real focus from selection state",
            "challenge": {"predicate": predicate_challenge, "dom_observer": dom_challenge},
        }
    verdict = evaluate_focus_return(trace)
    return {
        **verdict,
        "challenge": {"predicate": predicate_challenge, **({"dom_observer": dom_challenge} if dom_challenge is not None else {})},
    }
