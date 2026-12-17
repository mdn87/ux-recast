"""Trusted keyboard-focus return probe and two-level mutation challenge (#6).

Supplies the browser-side ``document.activeElement`` probe (walking open shadow
roots like ``tap_to_target.py``), the pure-Python ``focus_returns_to_open_item``
predicate evaluator, the offline synthetic trace challenge, and the Playwright
inline-HTML decoy-``aria-pressed`` DOM observer challenge.
"""
from __future__ import annotations

from html import escape

ALLOWED_VERDICTS = ("not_applicable", "advisory", "inconclusive", "fail", "pass")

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


def evaluate_focus_return(trace: dict) -> dict:
    """Evaluate one recorded trace for ``focus_returns_to_open_item``."""
    if not isinstance(trace, dict):
        return {"result": "inconclusive", "reason": "trace must be an object"}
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
    if "on_body" not in trace or "focused_key" not in trace:
        return {"result": "inconclusive", "reason": "missing focus observation (focused_key / on_body)"}
    on_body = bool(trace["on_body"])
    focused = trace["focused_key"]
    if on_body:
        return {
            "result": "fail",
            "reason": f"keyboard focus dropped to body instead of returning to {opened!r}",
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


def assess_check_run(trace: dict, *, predicate_challenge: dict, dom_challenge: dict | None = None) -> dict:
    """Combine challenge qualification with the rendered trace verdict."""
    if not predicate_challenge.get("qualified"):
        return {
            "result": "advisory",
            "reason": "predicate challenge failed to produce (pass, fail)",
            "challenge": {"predicate": predicate_challenge, **({"dom_observer": dom_challenge} if dom_challenge is not None else {})},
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
