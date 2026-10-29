#!/usr/bin/env python3
"""Per-dart-node property inventory for the two builds' DeviceTrees."""
import json

for v in ("27.0.1", "27.2"):
    print(f"=== {v} ===")
    tree = json.load(open(f"lab/dt/{v}/dtree.dtree.json"))
    for n in tree:
        p = n["props"]
        name = str(p.get("name", p.get("compatible", "")))
        if name.startswith("dart"):
            reg = p.get("reg", [{"hex": None}])
            print(f"  {name}: options={p.get('dart-options')} "
                  f"reg0={reg[0]['hex']}")
