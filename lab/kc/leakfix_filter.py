#!/usr/bin/env python3
"""Filter kext_delta_scan candidates for the uninitialised-memory-disclosure FIX
signature: build B newly ZEROES stack slots that build A left uninitialised.

Signature: added_store contains >=2 stores of `wzr` into `[x29, #-...]` (i.e. the
frame-pointer-relative locals), or a zeroing of a memset-shaped local range.

An info-leak fix that stops kernel memory layout being disclosed usually appears
as exactly this: the fixed build clears a local struct before filling/returning
it, so the padding bytes no longer carry stale kernel pointers.
"""
import json
import re

P = "results/kext_delta_scan_a446_b119_2026-11-25.json"
d = json.load(open(P))

STACK_ZERO = re.compile(r"^stur[bh]?\s+wzr,\s*\[x29,\s*#-0x")
rows = []
for kext, v in d.items():
    for c in v.get("cand", []):
        stores = c.get("added_store") or []
        zs = [s for s in stores if STACK_ZERO.match(s.strip())]
        if len(zs) >= 2:
            rows.append((len(zs), kext, c, zs))

rows.sort(reverse=True)
print(f"candidates whose build-B adds >=2 stack-slot zeroes: {len(rows)}\n")
for n, kext, c, zs in rows[:14]:
    print(f"{kext}")
    print(f"   A {c['a_va']} -> B {c['b_va']}   insns {c['nA']}->{c['nB']}  ratio {c.get('ratio')}")
    print(f"   stack zeroes added: {n}   e.g. {zs[:4]}")
    if c.get("added_guards"):
        print(f"   added_guards: {c['added_guards'][:3]}")
    print()
