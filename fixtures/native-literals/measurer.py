"""Stdlib deterministic command measurer for fixtures/native-literals (#9).

Reads a ux-recast/measure-request@1 JSON object from stdin, optionally logs the
raw request (to prove zero expected values or tolerances were sent), and emits a
ux-recast/measurement@2 response on stdout. Supports failure modes via CLI flags
for negative testing (--crash, --nan, --wrong-unit, --wrong-geometry).
"""
import argparse
import json
import sys

MEASUREMENTS = {
    "desktop": {
        "1280x800dp": {
            "card.height": {"value": 48, "unit": "dp"},
            "card.padding-x": {"value": 16, "unit": "dp"},
            "card.title-size": {"value": 16, "unit": "sp"},
        },
        "80x24cells": {
            "panel.width": {"value": 80, "unit": "cols"},
            "row.height": {"value": 3, "unit": "rows"},
            "gutter.width": {"value": 4, "unit": "cells"},
        },
    },
    "tui": {
        "80x24cells": {
            "panel.width": {"value": 80, "unit": "cols"},
            "row.height": {"value": 3, "unit": "rows"},
            "gutter.width": {"value": 4, "unit": "cells"},
        },
    },
}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--log-request", default=None)
    p.add_argument("--crash", action="store_true")
    p.add_argument("--nan", action="store_true")
    p.add_argument("--wrong-unit", action="store_true")
    p.add_argument("--wrong-geometry", default=None)
    args = p.parse_args()

    raw = sys.stdin.read()
    req = json.loads(raw)
    if args.log_request:
        with open(args.log_request, "a", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(req, sort_keys=True) + "\n")

    if args.crash:
        sys.stderr.write("simulated adapter crash\n")
        return 7

    surface = req["surface"]
    geometry = args.wrong_geometry or req["geometry"]
    table = MEASUREMENTS.get(surface, {}).get(req["geometry"], {})
    values = {}
    for part, prop in req["properties"]:
        key = f"{part}.{prop}"
        entry = dict(table[key])
        if args.nan:
            entry["value"] = float("nan")
        if args.wrong_unit:
            entry["unit"] = "pt" if entry["unit"] != "pt" else "px"
        values[key] = entry

    out = {
        "schema": "ux-recast/measurement@2",
        "conditions": {
            "surface": surface,
            "driver": {"name": "native-fixture-stub", "version": "1.0.0"},
            "revision": req.get("revision") or "fixture-rev",
            "state": req["state"],
            "geometry": geometry,
            "measured_at": "2026-12-22T00:00:00Z",
            **({"scale": req["scale"]} if "scale" in req else {}),
        },
        "parts": req["parts"],
        "values": values,
    }
    sys.stdout.write(json.dumps(out, allow_nan=True) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
