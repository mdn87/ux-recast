"""Pure-Python stdlib cell-grid TUI fixture for Phase 3 (#9).

Zero PTY, curses, or tkinter imports. Deterministic across Windows, Linux, and
macOS. Exposes ``render(state, cols, rows) -> list[str]``, ``reduce(state, event)``,
and ``frame(...)`` emitting ``ux-recast/transcript@1`` (kind ``tui-screen``)
frames with structured ``cursor`` and ``marks`` (focus vs selection).
"""
from __future__ import annotations

from dataclasses import dataclass, replace

DEFAULT_ITEMS = (
    ("Q-101", "pending", "Approve deploy to staging"),
    ("Q-102", "pending", "Approve deploy to prod"),
    ("Q-103", "pending", "Rotate API signing key"),
    ("Q-104", "pending", "Verify nightly backup"),
    ("Q-105", "pending", "Review schema migration"),
    ("Q-106", "pending", "Confirm DNS cutover"),
    ("Q-107", "pending", "Check worker queue depth"),
    ("Q-108", "pending", "Inspect TLS renewal log"),
    ("Q-109", "pending", "Approve dependency bump"),
    ("Q-110", "pending", "Verify webhook signature"),
)


@dataclass(frozen=True)
class QueueState:
    items: tuple[tuple[str, str, str], ...] = DEFAULT_ITEMS
    filter_active: bool = True
    view: str = "list"  # "list" | "detail"
    opened_key: str | None = None
    opened_index: int | None = None
    focused_key: str | None = "Q-101"
    selected_key: str | None = "Q-101"
    focus_lost: bool = False
    scroll_row: int = 0
    cols: int = 120
    rows: int = 36
    color: str = "256"  # "none" | "16" | "256" | "truecolor"
    preserve_identity_on_return: bool = True

    @property
    def ordered_keys(self) -> list[str]:
        return [key for key, status, _ in self.items if not self.filter_active or status == "pending"]


def _clamp_scroll(state: QueueState, list_height: int) -> int:
    keys = state.ordered_keys
    if not keys or state.focused_key not in keys:
        return 0
    idx = keys.index(state.focused_key)
    scroll = state.scroll_row
    if idx < scroll:
        scroll = idx
    elif idx >= scroll + list_height:
        scroll = max(0, idx - list_height + 1)
    return min(scroll, max(0, len(keys) - list_height))


def reduce_event(state: QueueState, event: tuple) -> QueueState:
    """Pure state reducer for navigation, detail open/return, insertion, focus loss, and resize."""
    kind = event[0]
    keys = state.ordered_keys
    list_height = max(1, state.rows - 4)

    if kind == "down" and state.view == "list" and keys:
        cur = keys.index(state.focused_key) if state.focused_key in keys else 0
        nxt = min(len(keys) - 1, cur + 1)
        new_key = keys[nxt]
        updated = replace(state, focused_key=new_key, selected_key=new_key, focus_lost=False)
        return replace(updated, scroll_row=_clamp_scroll(updated, list_height))

    if kind == "up" and state.view == "list" and keys:
        cur = keys.index(state.focused_key) if state.focused_key in keys else 0
        nxt = max(0, cur - 1)
        new_key = keys[nxt]
        updated = replace(state, focused_key=new_key, selected_key=new_key, focus_lost=False)
        return replace(updated, scroll_row=_clamp_scroll(updated, list_height))

    if kind == "scroll_to" and state.view == "list":
        return replace(state, scroll_row=max(0, int(event[1])))

    if kind == "open" and state.view == "list" and state.focused_key in keys:
        idx = keys.index(state.focused_key)
        return replace(state, view="detail", opened_key=state.focused_key, opened_index=idx)

    if kind == "insert_top":
        new_item = event[1]
        return replace(state, items=(new_item, *state.items))

    if kind == "return" and state.view == "detail":
        if state.preserve_identity_on_return and state.opened_key in keys:
            target = state.opened_key
            updated = replace(state, view="list", focused_key=target, selected_key=target, focus_lost=False)
            return replace(updated, scroll_row=_clamp_scroll(updated, list_height))
        # Broken position-only return: stays at old index instead of tracking item identity.
        idx = min(state.opened_index or 0, len(keys) - 1)
        pos_key = keys[idx] if keys else None
        updated = replace(state, view="list", focused_key=pos_key, selected_key=state.opened_key, focus_lost=False)
        return replace(updated, scroll_row=_clamp_scroll(updated, list_height))

    if kind == "resize":
        new_cols, new_rows = int(event[1]), int(event[2])
        new_color = event[3] if len(event) > 3 else state.color
        new_list_h = max(1, new_rows - 4)
        updated = replace(state, cols=new_cols, rows=new_rows, color=new_color)
        return replace(updated, scroll_row=_clamp_scroll(updated, new_list_h))

    if kind == "set_focus_selection":
        # Used by the trusted 3-trial decoy harness to independently separate visual selection and focus.
        return replace(
            state,
            selected_key=event[1],
            focused_key=event[2],
            focus_lost=bool(event[3]),
        )

    return state


def render(state: QueueState, cols: int | None = None, rows: int | None = None) -> list[str]:
    """Render ``state`` to an exact ``rows`` x ``cols`` character grid (list of strings)."""
    c = cols if cols is not None else state.cols
    r = rows if rows is not None else state.rows
    list_height = max(1, r - 4)
    lines: list[str] = []

    filt = "filter:pending" if state.filter_active else "filter:all"
    mode_tag = "NO_COLOR" if state.color == "none" else state.color
    header = f"QUEUE ({filt}) [{c}x{r} {mode_tag}]"
    lines.append(header[:c].ljust(c))
    lines.append(("-" * c)[:c])

    if state.view == "detail":
        item = next((it for it in state.items if it[0] == state.opened_key), None)
        body = [
            f"Detail: {item[0]}  [{item[1]}]" if item else "Detail: missing",
            f"Title:  {item[2]}" if item else "",
            "Action: Press Esc to return to pending queue.",
        ]
        for idx in range(list_height):
            text = body[idx] if idx < len(body) else ""
            lines.append(text[:c].ljust(c))
    else:
        visible = [it for it in state.items if not state.filter_active or it[1] == "pending"]
        window = visible[state.scroll_row: state.scroll_row + list_height]
        for idx in range(list_height):
            if idx < len(window):
                key, status, title = window[idx]
                f_mark = ">" if (not state.focus_lost and key == state.focused_key) else " "
                s_mark = "*" if key == state.selected_key else " "
                row_text = f"{f_mark}{s_mark} {key}  {title}"
            else:
                row_text = ""
            lines.append(row_text[:c].ljust(c))

    lines.append(("-" * c)[:c])
    footer = "Keys: j/k Move  Enter Open  Esc Back  q Quit"
    lines.append(footer[:c].ljust(c))
    return lines[:r]


def frame(state: QueueState, *, step: str, action: str) -> dict:
    """Build a ``ux-recast/transcript@1`` (kind ``tui-screen``) frame with cursor & marks."""
    lines = render(state, state.cols, state.rows)
    marks = []
    cursor = None
    if state.view == "list":
        visible = [it for it in state.items if not state.filter_active or it[1] == "pending"]
        list_height = max(1, state.rows - 4)
        window = visible[state.scroll_row: state.scroll_row + list_height]
        for idx, (key, _, _) in enumerate(window):
            screen_row = 2 + idx
            if key == state.selected_key and key != state.focused_key:
                marks.append({"row": screen_row, "col_start": 0, "col_end": min(state.cols, 12), "kind": "selection"})
            if not state.focus_lost and key == state.focused_key:
                marks.append({"row": screen_row, "col_start": 0, "col_end": min(state.cols, 12), "kind": "focus"})
                cursor = [screen_row, 0]
    return {
        "schema": "ux-recast/transcript@1",
        "kind": "tui-screen",
        "step": step,
        "action": action,
        "cols": state.cols,
        "rows": state.rows,
        "color": state.color,
        "lines": lines,
        **({"cursor": cursor} if cursor is not None else {}),
        "marks": marks,
    }
