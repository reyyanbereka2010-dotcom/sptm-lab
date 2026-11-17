#!/usr/bin/env python3
"""Reachable register-indexed STORE scan over every openable-kext method table.

uc_flow_audit.py only flags a store when the *base* register provably carries the
entry buffer.  A store whose index register is a count loaded out of
structureInput (a struct field, not the size) is invisible to that model.  This
tool enumerates every indexed-store instruction in the transitive callee set of
each openable-kext handler, so those shapes can be eyeballed.

It BFS's direct `bl` targets (intra-image) to a bounded depth, disassembles each
reached function (exact LC_FUNCTION_STARTS extent), and records
`str/strb/strh/stur/stp/...` whose memory operand has a register index.  For each
it prints the store and the preceding few instructions (guard context).

Usage:
  openable_idxstore.py <kctriage.json> [--depth 3] [--kext SUB] [--ctx 6]
"""
import argparse
import bisect
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import capstone                                            # noqa: E402
import isa_mnem                                            # noqa: E402
import uc_flow_audit as UA                                 # noqa: E402
import funcstarts                                          # noqa: E402
from dart_kext_analyze import find_fileset_entries         # noqa: E402
from openable_audit import OPENABLE_KEXTS                  # noqa: E402
from arm64_sweep import disasm_all                         # noqa: E402

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = True


def build_global_starts(data):
    starts = set()
    for _fo, _vm, name in find_fileset_entries(data):
        try:
            _n, _b, s = funcstarts.decode(data, name)
        except SystemExit:
            continue
        starts.update(s)
    return sorted(starts)


def fn_body(ctx, va, cap=0x8000):
    ex = ctx.extent(va)
    if not ex:
        return None, None
    lo, hi = ex
    hi = min(hi, lo + cap)
    o = ctx.fo(lo)
    if o is None:
        return None, None
    raw = ctx.data[o:o + (hi - lo)]
    insns = list(disasm_all(MD, raw, lo))
    return lo, insns


def reachable(ctx, entry, depth, seen):
    """Direct bl + tail-call (b) callee closure (addresses only).

    Prior version followed only ``bl``, missing every handler that
    tail-calls into its real implementation via ``b <target>``.
    Now also follows unconditional ``b`` when the target is OUTSIDE the
    current function (i.e. a tail call, not an intra-function branch).
    """
    stack = [(entry, depth)]
    while stack:
        va, d = stack.pop()
        if va in seen or d < 0:
            continue
        seen.add(va)
        fn_lo, insns = fn_body(ctx, va)
        if not insns:
            continue
        ex = ctx.extent(va)
        fn_hi = ex[1] if ex else va + 0x8000
        for ins in insns:
            if ins.operands and \
               ins.operands[0].type == capstone.arm64.ARM64_OP_IMM:
                tgt = ins.operands[0].imm & 0xFFFFFFFFFFFFFFFF
                if ins.mnemonic == "bl":
                    if tgt not in seen:
                        stack.append((tgt, d - 1))
                elif ins.mnemonic == "b" and not (fn_lo <= tgt < fn_hi):
                    if tgt not in seen:
                        stack.append((tgt, d - 1))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("triage")
    ap.add_argument("--depth", type=int, default=3)
    ap.add_argument("--kext", default=None)
    ap.add_argument("--ctx", type=int, default=6)
    ap.add_argument("--json", default=None)
    args = ap.parse_args(argv)

    ctx = UA.Ctx()
    ctx.extents = build_global_starts(ctx.data)

    triage = json.load(open(args.triage))
    tables = [t for t in triage["tables"] if t["kext"] in OPENABLE_KEXTS]
    if args.kext:
        tables = [t for t in tables if args.kext in t["kext"]]

    rows = []
    total_sites = 0
    for t in tables:
        kn = t["kext"]
        for e in t["entries"]:
            fn = e["fn"]
            seen = set()
            reachable(ctx, fn, args.depth, seen)
            for fva in sorted(seen):
                lo, insns = fn_body(ctx, fva)
                if not insns:
                    continue
                for i, ins in enumerate(insns):
                    if not isa_mnem.is_store(ins.mnemonic):
                        continue
                    mem = None
                    for op in ins.operands:
                        if op.type == capstone.arm64.ARM64_OP_MEM:
                            mem = op
                            break
                    if mem is None or not mem.mem.index:
                        continue
                    total_sites += 1
                    idx = ins.reg_name(mem.mem.index)
                    base = ins.reg_name(mem.mem.base)
                    prev = insns[max(0, i - args.ctx):i]
                    ctxs = " | ".join(f"{p.mnemonic} {p.op_str}" for p in prev)
                    rows.append({
                        "kext": kn, "table": hex(t["va"]), "sel": e["sel"],
                        "handler": hex(fn), "fn": hex(fva), "addr": hex(ins.address),
                        "insn": f"{ins.mnemonic} {ins.op_str}",
                        "base": base, "index": idx,
                        "ctx": ctxs,
                    })
    print(f"reachable indexed stores: {len(rows)}")
    for r in rows:
        print(f"\n[{r['kext']}] sel {r['sel']} {r['addr']}  {r['insn']}")
        print(f"    ctx: {r['ctx']}")
    if args.json:
        json.dump(rows, open(args.json, "w"), indent=1)
        print(f"\nwrote {args.json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
