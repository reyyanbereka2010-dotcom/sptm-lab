#!/usr/bin/env python3
"""Verify DT_knob_state report claims against lab/dt/<v>/dtree.dtree.json."""
from __future__ import annotations

import json
from pathlib import Path

_DT_ROOT = Path(__file__).resolve().parent / "dt"


def reg0(reg):
    """First reg cell as hex, whether the prop decoded as a list or a dict."""
    if isinstance(reg, list) and reg:
        cell = reg[0]
        if isinstance(cell, dict):
            return cell.get("hex")
        return cell
    if isinstance(reg, dict):
        return reg.get("hex")
    return None


def node_name(n: dict) -> str:
    return str(n.get("__name") or n.get("props", {}).get("name", ""))


for v in ("27.0.1", "27.2", "27.3"):
    path = _DT_ROOT / v / "dtree.dtree.json"
    print(f"=== {v} ===")
    if not path.is_file():
        print(f"  (skip: {path} missing)")
        continue
    tree = json.loads(path.read_text())
    prop_names = set()
    darts = []
    for n in tree:
        name = node_name(n)
        if name.startswith("dart"):
            darts.append(name)
        prop_names.update(n.get("props", {}).keys())
    print(f"  total nodes: {len(tree)}")
    print(f"  distinct property names: {len(prop_names)}")
    print(f"  dart-* nodes: {len(darts)}")
    for n in tree:
        name = node_name(n)
        if name.startswith("dart"):
            p = n["props"]
            print(f"  {name:<12} options={p.get('dart-options')} "
                  f"reg0={reg0(p.get('reg'))}")
    for knob in ("issue-gmmu-tlbis-at-retype", "verify-gmmu-tlbis-at-sync",
                 "gmmu-tlbi-verification-reg", "gmmu-tlbi-verification-bit",
                 "allow-pte-remap", "relaxed-rw-protections"):
        hits = [node_name(n) for n in tree
                if any(knob == str(k) for k in n.get("props", {}))]
        print(f"  {knob}: nodes={hits}")
    for n in tree:
        p = n.get("props", {})
        compat = p.get("compatible", "")
        if "gpu" in str(compat).lower() or node_name(n) == "sgx":
            print(f"  GPU node {node_name(n)!r} compatible={compat}")
