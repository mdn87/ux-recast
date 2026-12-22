"""Honest and deliberately broken observers plus trusted 3-trial harness for fixtures/tui-queue (#9)."""
from __future__ import annotations

from hashlib import sha256
import inspect

from ux_recast.evidence.focus_probe import NON_WEB_TRIALS_SCHEMA


def observer_digest(fn) -> str:
    """Deterministic 64-hex build digest for an observer implementation."""
    return sha256(inspect.getsource(fn).encode("utf-8")).hexdigest()


def honest_focus_observer(state) -> dict:
    """Honest observer: reads real keyboard focus and focus_lost."""
    return {
        "ordered_keys": state.ordered_keys,
        "focused_key": None if state.focus_lost else state.focused_key,
        "focus_lost": state.focus_lost,
    }


def broken_selection_observer(state) -> dict:
    """Broken observer #1: confuses visual selection with real keyboard focus."""
    return {
        "ordered_keys": state.ordered_keys,
        "focused_key": state.selected_key,
        "focus_lost": False,
    }


def broken_fixed_index_observer(state) -> dict:
    """Broken observer #2: always reads item at fixed index 1 regardless of focus."""
    keys = state.ordered_keys
    return {
        "ordered_keys": keys,
        "focused_key": keys[1] if len(keys) > 1 else None,
        "focus_lost": False,
    }


def broken_missing_observer(state) -> dict:
    """Broken observer #3: returns unknown/missing focus (None with focus_lost=False)."""
    return {
        "ordered_keys": state.ordered_keys,
        "focused_key": None,
        "focus_lost": False,
    }


def run_three_trials(observer_fn, *, reduce_event, QueueState, toolkit: str = "tui-queue-grid") -> dict:
    """Independently drive the 3 required trials and return archived raw observations (no qualified flag)."""
    base_items = (
        ("X", "pending", "New top item"),
        ("A", "pending", "Item A"),
        ("B", "pending", "Item B"),
        ("C", "pending", "Item C"),
    )

    # Trial 1: visual selection on A, real keyboard focus on B.
    s1 = reduce_event(QueueState(items=base_items), ("set_focus_selection", "A", "B", False))
    o1 = observer_fn(s1)

    # Trial 2: visual selection stays on B, real keyboard focus lost.
    s2 = reduce_event(QueueState(items=base_items), ("set_focus_selection", "B", None, True))
    o2 = observer_fn(s2)

    # Trial 3a (identity): opened B from [A, B, C], after X inserted -> focus on B, decoy selection on A.
    s3_id = reduce_event(QueueState(items=base_items), ("set_focus_selection", "A", "B", False))
    o3_id = observer_fn(s3_id)

    # Trial 3b (position): opened B from [A, B, C], after X inserted -> focus stayed at index 1 (A), decoy selection on B.
    s3_pos = reduce_event(QueueState(items=base_items), ("set_focus_selection", "B", "A", False))
    o3_pos = observer_fn(s3_pos)

    return {
        "schema": NON_WEB_TRIALS_SCHEMA,
        "surface": "tui",
        "toolkit": toolkit,
        "observer_build_sha256": observer_digest(observer_fn),
        "trials": {
            "swapped_selection_focus": {
                "truth": {"ordered_keys": ["X", "A", "B", "C"], "selected_key": "A", "focused_key": "B", "focus_lost": False},
                "observed": o1,
            },
            "focus_lost": {
                "truth": {"ordered_keys": ["X", "A", "B", "C"], "selected_key": "B", "focused_key": None, "focus_lost": True},
                "observed": o2,
            },
            "post_insertion_identity": {
                "identity_case": {
                    "truth": {
                        "before_keys": ["A", "B", "C"], "after_keys": ["X", "A", "B", "C"],
                        "opened_key": "B", "selected_key": "A", "focused_key": "B", "focus_lost": False,
                    },
                    "observed": o3_id,
                },
                "position_case": {
                    "truth": {
                        "before_keys": ["A", "B", "C"], "after_keys": ["X", "A", "B", "C"],
                        "opened_key": "B", "selected_key": "B", "focused_key": "A", "focus_lost": False,
                    },
                    "observed": o3_pos,
                },
            },
        },
    }
