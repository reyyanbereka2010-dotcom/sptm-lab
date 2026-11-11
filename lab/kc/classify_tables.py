#!/usr/bin/env python3
"""Classify candidate dispatch tables by the ABI of their first handler(s).

A genuine IOExternalMethodDispatch handler is called as
    kern_return_t fn(OSObject *target, void *ref, IOExternalMethodArguments *args)
i.e. the third argument x2 points at IOExternalMethodArguments, and the handler
(almost always) reads one of its fields:
    +0x20 scalarInput(+count 0x28) +0x30 structureInput +0x38 size
    +0x40 structureInputDescriptor +0x48 scalarOutput(+count 0x50)
    +0x58 structureOutput +0x60 size +0x68 descriptor
or forwards those arguments to a helper (tail `b`).

The main-kernel image contains arrays that *shape-match* a dispatch table but
whose entries take a 5-argument packet ABI (x0=packet, verified in this kernel
at 0xfffffff00a374a90).  Those are a different structure and must not be counted
as user-client reachability.  This tool scores each table as the fraction of its
(non-zero) entries that look like externalMethod handlers.

Usage: classify_tables.py <kctriage.json> [--kext NAME] [--show] [--min-frac 0.5]
"""
__import__('sys').path.append(__import__('os').path.dirname(__import__('os').path.dirname(__import__('os').path.abspath(__file__))))
from arm64_sweep import disasm_all  # noqa: E402
import argparse
import json
import os
import sys

import capstone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ax  # noqa: E402
import isa_mnem  # noqa: E402

ARG_OFFS = {0x20, 0x28, 0x30, 0x38, 0x40, 0x48, 0x50, 0x58, 0x60, 0x68, 0x70}
MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = True


def load_insns(va, maxbytes=64):
    o = ax.fo(va)
    if o is None:
        return None
    return o


def classify(fn):
    """Return 'args' | 'thunk' | 'other' | 'unmapped'."""
    o = ax.fo(fn)
    if o is None:
        return "unmapped"
    regs = {"x2"}          # registers known to point at args
    saw_branch = False
    for ins in disasm_all(MD, ax.DATA[o:o + 64 * 4], fn):
        m, ops = ins.mnemonic, ins.operands
        if m == "bti":
            continue
        if m in ("ret",):
            return "other"
        if m == "b":       # unconditional tail call => forwarding thunk
            return "thunk"
        if m in ("bl", "blr", "br"):
            return "other"
        # load from a reg holding args at a valid offset.  Membership comes
        # from isa_mnem (which covers the pair/ordered/atomic forms the old
        # tuple omitted: ldp, ldpsw, ldur, ldxr, ...).  The memory operand is
        # located by type rather than assumed to be ops[1], because a pair load
        # `ldp x8, x9, [x2, #off]` carries it at ops[2].
        if isa_mnem.is_load(m) and len(ops) >= 2:
            mem = next((o for o in ops
                        if o.type == capstone.arm64.ARM64_OP_MEM), None)
            if mem is not None:
                base = ins.reg_name(mem.mem.base)
                disp = mem.mem.disp & 0xFFFFFFFF
                if base in regs and disp in ARG_OFFS:
                    return "args"
        # track args register copies: mov xD, xS / add xD, x2, #imm
        if m in ("mov", "orr") and len(ops) == 2 and \
           ops[1].type == capstone.arm64.ARM64_OP_REG:
            if ins.reg_name(ops[1].reg) in regs:
                regs.add(ins.reg_name(ops[0].reg))
        if m == "add" and len(ops) == 3 and ops[1].type == capstone.arm64.ARM64_OP_REG:
            if ins.reg_name(ops[1].reg) in regs:
                regs.add(ins.reg_name(ops[0].reg))
    return "other"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("triage")
    ap.add_argument("--kext")
    ap.add_argument("--show", action="store_true")
    ap.add_argument("--min-frac", type=float, default=0.5)
    args = ap.parse_args(argv)

    d = json.load(open(args.triage))
    per = {}
    for t in d["tables"]:
        if args.kext and t["kext"] != args.kext:
            continue
        classes = [classify(e["fn"]) for e in t["entries"]]
        good = sum(1 for c in classes if c in ("args", "thunk"))
        frac = good / len(classes) if classes else 0
        per.setdefault(t["kext"], []).append((frac, t, classes))

    tot = real = 0
    for kn in sorted(per):
        for frac, t, classes in sorted(per[kn], key=lambda x: -x[0]):
            tot += 1
            ok = frac >= args.min_frac
            real += ok
            if args.show or not ok or frac < 1.0:
                tag = "REAL " if ok else "dub  "
                print(f"{tag}{kn:52s} @{t['va']:#x} n={t['n']:3d} "
                      f"extfrac={frac:.2f} {classes[:6]}")
    print(f"\n{tot} tables, {real} score >= {args.min_frac}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
