#!/usr/bin/env python3
"""§10.8 regression: per-DART DAPF JSONs decode and match the [O]
ground-truth values from §3.2 (dart-pmp aggregates)."""
import sys
from sptm_core import DapfFilter

d = DapfFilter.from_json("results/dapf/dart-pmp.dapf-instance-0.json")
assert d.dart == "dart-pmp"
assert d.summary()["slice_count"] == 15, d.summary()
assert d.contains(0x20001C000), "slice 0 start"
assert d.contains(0x2002C4000), "slice 8 start"
assert d.contains(0x211EEDF07), "slice 14 end (inclusive [O])"
assert not d.contains(0x211EEDF08), "beyond slice 14 end"
assert not d.contains(0x200051001), "beyond slice 0 end (0x200051000 inclusive)"

for name, count in (("dart-aop", 12), ("dart-isp", 13), ("dart-ave", 1), ("dart-ane", 4)):
    p = f"results/dapf/{name}.dapf-instance-{1 if name == 'dart-ave' else 0}.json"
    d2 = DapfFilter.from_json(p)
    assert d2.dart == name and d2.summary()["slice_count"] == count, (p, d2.summary())

print("per-DART [O] parity via DapfFilter: OK")
print(d.summary())
