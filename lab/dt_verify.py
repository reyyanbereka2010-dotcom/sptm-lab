#!/usr/bin/env python3
"""Verify DT_knob_state report claims against lab/dt/<v>/dtree.dtree.json."""
import json

for v in ("27.0.1", "27.2"):
    print(f"=== {v} ===")
    tree = json.load(open(f"lab/dt/{v}/dtree.dtree.json"))
    # 1. node + property name counts
    print(f"  total nodes: {len(tree)}")
    prop_names = set()
    darts = []
    for n in tree:
        p = n["props"]
        name = str(p.get("name", ""))
        if name.startswith("dart"):
            darts.append(name)
        prop_names.update(p.keys())
    print(f"  distinct property names: {len(prop_names)}")
    print(f"  dart-* nodes: {len(darts)}")
    # 2. per-dart dart-options + reg
    for n in tree:
        p = n["props"]
        name = str(p.get("name", ""))
        if name.startswith("dart"):
            opts = p.get("dart-options")
            reg = p.get("reg")
            r0 = reg[0]["hex"] if isinstance(reg, list) and reg else None
            print(f"  {name:<12} options={opts} reg0={r0}")
    # 3. knob search
    for knob in ("issue-gmmu-tlbis-at-retype", "verify-gmmu-tlbis-at-sync",
                 "gmmu-tlbi-verification-reg", "gmmu-tlbi-verification-bit",
                 "allow-pte-remap", "relaxed-rw-protections"):
        hits = [str(n["props"].get("name", "")) for n in tree
                if any(knob == str(k) for k in n["props"])]
        print(f"  {knob}: nodes={hits}")
    # 4. show gpu node knobs
    for n in tree:
        p = n["props"]
        if "gpu" in str(p.get("compatible", "")):
            print(f"  GPU node {p.get('name')} compatible={p.get('compatible')}")
            for k, val in p.items():
                if any(s in k for s in ("gmmu", "tlbi", "dart", "iommu")):
                    print(f"    {k} = {val}")
