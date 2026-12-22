"""Stdlib deterministic command measurer for fixtures/tui-queue (#9)."""
import json
import sys

GRID_METRICS = {
    "80x24cells": {
        "panel.width": {"value": 80, "unit": "cols"},
        "list.height": {"value": 20, "unit": "rows"},
        "gutter.width": {"value": 3, "unit": "cells"},
    },
    "120x36cells": {
        "panel.width": {"value": 120, "unit": "cols"},
        "list.height": {"value": 32, "unit": "rows"},
        "gutter.width": {"value": 3, "unit": "cells"},
    },
}


def main():
    req = json.loads(sys.stdin.read())
    table = GRID_METRICS[req["geometry"]]
    values = {f"{part}.{prop}": dict(table[f"{part}.{prop}"]) for part, prop in req["properties"]}
    out = {
        "schema": "ux-recast/measurement@2",
        "conditions": {
            "surface": req["surface"],
            "driver": {"name": "tui-queue-measurer", "version": "1.0.0"},
            "revision": req.get("revision") or "tui-rev",
            "state": req["state"],
            "geometry": req["geometry"],
            "measured_at": "2026-12-22T00:00:00Z",
        },
        "parts": req["parts"],
        "values": values,
    }
    sys.stdout.write(json.dumps(out) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
