#!/usr/bin/env python3
"""store_sites.py — census of stores whose destination comes from a function argument.

Scope: the kexts that own the 21 app-openable classes. A kernel write primitive
needs a store whose *destination address* is caller-influenced; the cheapest
place to look is a store through a pointer that was loaded from an incoming
argument (x0..x7), i.e. the `IOExternalMethodArguments` / scalar-input path.

This is a census, not a taint engine: it records every `str*`/`stp` whose base
register was last written by `ldr/ldur [xN, #imm]` with xN in the argument set
(including registers that a prologue copied from an argument). Each hit is a
site that a human has to read; the count bounds the reading.

    ~/pwnenv/bin/python lab/kc/store_sites.py [--json OUT]
"""
import argparse
import collections
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)

import capstone  # noqa: E402
import indirect_calls as IC  # noqa: E402

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
MD.detail = False
ARGS = {"x0", "x1", "x2", "x3", "x4", "x5", "x6", "x7"}
STORES = ("str", "strb", "strh", "stur", "sturb", "sturh", "stp", "stnp")
LOADS = ("ldr", "ldur", "ldrb", "ldrh")


def scan(body, vm):
    """Return [(site_va, how)] for argument-derived store destinations."""
    reg = {}          # reg -> 'arg' | 'argptr'
    out = []
    for ins in MD.disasm(body, vm):
        m, ops = ins.mnemonic, ins.op_str
        if m in ("mov", "orr") and ops.count(",") == 1:
            dst, src = [t.strip() for t in ops.split(",")]
            if src in ARGS:
                reg[dst] = src
            elif src in reg:
                reg[dst] = reg[src]
        elif m in LOADS and "[" in ops:
            dst = ops.split(",")[0].strip()
            base = ops[ops.find("[") + 1:ops.find("]")].split(",")[0].strip()
            if base in ARGS:
                reg[dst] = (base, "ptr")
            elif base in reg:
                reg[dst] = (reg[base][0] if isinstance(reg[base], tuple) else reg[base], "ptr")
            else:
                reg.pop(dst, None)
        elif m in STORES:
            base = ops[ops.find("[") + 1:ops.find("]")].split(",")[0].strip() \
                if "[" in ops else ""
            prov = reg.get(base)
            if isinstance(prov, tuple) and prov[0] not in ("x0", "x1"):
                out.append((ins.address, "from-" + prov[0]))
            elif base in ARGS and base not in ("x0", "x1"):
                out.append((ins.address, "direct-" + base))
        elif m in ("add", "sub") and ops.count(",") == 2:
            dst = ops.split(",")[0].strip()
            src = ops.split(",")[1].strip()
            if isinstance(reg.get(src), tuple):
                reg[dst] = reg[src]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default=None)
    args = ap.parse_args()

    img = IC.Image()
    targets = [n for n, _h in img.fs if any(k in n for k in IC.OPENABLE)]
    total = collections.Counter()
    rows = {}
    for name in targets:
        hdr = img.kext(name)
        seg = next((s for s in IC.segments(img.data, hdr) if s[0] == "__TEXT_EXEC"), None)
        if not seg:
            continue
        _n, vm, fo, fs, _s = seg
        hits = scan(img.data[fo:fo + fs], vm)
        rows[name] = [[hex(a), how] for a, how in hits]
        for _a, how in hits:
            total[how] += 1
        print("%-44s arg-derived stores: %4d" % (name, len(hits)))

    print("\ntotal: %d sites  %s" % (sum(total.values()), dict(total)))
    if args.json:
        os.makedirs(os.path.dirname(args.json), exist_ok=True)
        with open(args.json, "w") as f:
            json.dump({"counts": dict(total), "sites": rows}, f, indent=1)
        print("wrote %s" % args.json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
