#!/usr/bin/env python3
"""Per-dart-node property inventory for the two builds' DeviceTrees."""
from __future__ import annotations

import json
from pathlib import Path

_DT_ROOT = Path(__file__).resolve().parent / "dt"


def node_name(n: dict) -> str:
    # Prefer raw __name: decoded props["name"] is a dict for 4/8-byte names.
    if n.get("__name"):
        return str(n["__name"])
    p = n.get("props", {})
    name = p.get("name")
    if isinstance(name, str):
        return name
    compat = p.get("compatible", "")
    return str(compat)


for v in ("27.0.1", "27.2"):
    print(f"=== {v} ===")
    tree = json.loads((_DT_ROOT / v / "dtree.dtree.json").read_text())
    for n in tree:
        name = node_name(n)
        if name.startswith("dart"):
            reg = n["props"].get("reg", [{"hex": None}])
            reg0 = reg[0]["hex"] if isinstance(reg, list) and reg else (
                reg.get("hex") if isinstance(reg, dict) else None
            )
            print(f"  {name}: options={n['props'].get('dart-options')} "
                  f"reg0={reg0}")
