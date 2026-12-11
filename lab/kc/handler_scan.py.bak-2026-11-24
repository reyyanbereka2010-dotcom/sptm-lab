#!/usr/bin/env python3
"""Store-shape scan over every dispatch-table handler reachable from a table.

From-scratch, whole-image.  For each (kext, table, entry) in the kctriage
inventory we take the handler's exact function extent from LC_FUNCTION_STARTS
(never a backward `bti c` guess) and disassemble it, then report:

  IDX_STORE   stores with a register-offset address (Xt,[Xn,Xm,LSL #k]) -- the
              shape that becomes an OOB write if Xm is attacker-sized.
  ARG_*       reads of IOExternalMethodArguments fields (structureInput, sizes,
              scalarInput, ...): context for whether the handler trusts a
              nested length.
  MEMCPY-ish  `bl` targets that are called with a size register set from an
              argument size (heuristic).

Output is a ranked candidate list, not a verdict: bounds must be checked by hand.

Usage: handler_scan.py <kctriage.json> [--kext N] [--min-idx 1] [--show-args]
"""
__import__('sys').path.append(__import__('os').path.dirname(__import__('os').path.dirname(__import__('os').path.abspath(__file__))))
from arm64_sweep import disasm_all  # noqa: E402
import argparse
import bisect
import json
import os
import sys

import capstone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from kext_names import KextNameError, resolve_kext_name  # noqa: E402

import ax                                      # noqa: E402
from dart_kext_analyze import find_fileset_entries  # noqa: E402
from kext_callers import kext_regions          # noqa: E402
from isa_mnem import is_store, is_load         # noqa: E402
import funcstarts                              # noqa: E402

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = True

# Instructions that implement a bounds / index check on a handler's path.
# Written in the form capstone actually emits: `ubfm`/`sbfm` are always
# disassembled as the `ubfx`/`ubfiz`/`sbfx`/`sbfiz` alias, and there is no
# `cmpn` mnemonic (the negation compare is `cmn`).  The historical tuple used
# `cmpn`/`ubfm`/`sbfm`, which can never match, and omitted `cmn`/`subs`/`adds`
# and the signed field ops -- so a handler whose only checks were `cmn`/`subs`
# reported `bounds=0` and was under-ranked.
BOUND_OPS = frozenset((
    "cmp", "cmn", "ccmp", "ccmn", "tst", "subs", "adds", "bic",
    "and", "ands", "ubfx", "ubfiz", "sbfx", "sbfiz", "bfxil",
))

ARG_OFFS = {0x20: "scalarInput", 0x28: "scalarInputCount",
            0x30: "structureInput", 0x38: "structureInputSize",
            0x40: "structureInputDescriptor", 0x48: "scalarOutput",
            0x50: "scalarOutputCount", 0x58: "structureOutput",
            0x60: "structureOutputSize", 0x68: "structureOutputDescriptor"}
STORE = {"str", "strb", "strh", "stur", "sturb", "sturh", "stp"}
LOAD = {"ldr", "ldrb", "ldrh", "ldrsw", "ldur", "ldurb", "ldurh", "ldursw", "ldp"}
# The scan uses isa_mnem.is_store / is_load (which include the SVE/SME, vector,
# ordered, and atomic read-modify-write families) instead of these historical
# hand lists, so a store/load form cannot be silently missed.


def build_starts(data):
    starts = {}
    for fo, vm, name in find_fileset_entries(data):
        try:
            _n, _b, s = funcstarts.decode(data, name)
        except SystemExit:
            s = []
        starts[name] = s
    return starts


def func_extent(starts, fn):
    i = bisect.bisect_right(starts, fn) - 1
    if i < 0:
        return fn, fn + 4
    lo = starts[i]
    hi = starts[i + 1] if i + 1 < len(starts) else lo + 0x4000
    return lo, hi


def scan_fn(fn, hi):
    """Return dict with indexed stores, arg reads, and store/load counts."""
    o = ax.fo(fn)
    if o is None:
        return None
    nbytes = max(4, hi - fn)
    nbytes = min(nbytes, 0x8000)
    res = {"idx_store": [], "arg_reads": {}, "stores": 0, "loads": 0,
           "calls": [], "bounds_ops": 0}
    for ins in disasm_all(MD, ax.DATA[o:o + nbytes], fn):
        m = ins.mnemonic
        ops = ins.operands
        if m in BOUND_OPS:
            res["bounds_ops"] += 1
        if m in ("bl", "blr") and ops and ops[0].type == capstone.arm64.ARM64_OP_IMM:
            res["calls"].append(ops[0].imm)
        if (is_store(m) or is_load(m)) and len(ops) >= 2:
            mem = None
            for op in ops:
                if op.type == capstone.arm64.ARM64_OP_MEM:
                    mem = op
                    break
            if mem is not None:
                if is_store(m):
                    res["stores"] += 1
                else:
                    res["loads"] += 1
                base = ins.reg_name(mem.mem.base)
                idx = ins.reg_name(mem.mem.index) if mem.mem.index else None
                disp = mem.mem.disp
                if idx and is_store(m):
                    res["idx_store"].append(
                        (ins.address, m, f"{base},{idx},#{disp}"))
                if base in ("x2",) and disp in ARG_OFFS and is_load(m):
                    res["arg_reads"][ARG_OFFS[disp]] = res["arg_reads"].get(ARG_OFFS[disp], 0) + 1
    return res


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("triage")
    ap.add_argument("--kext")
    ap.add_argument("--min-idx", type=int, default=1)
    ap.add_argument("--show-args", action="store_true")
    ap.add_argument("--json", default=None)
    args = ap.parse_args(argv)

    data = open(ax.KC, "rb").read()
    starts = build_starts(data)
    d = json.load(open(args.triage))

    # Resolve a short --kext name against the triage file's bundle ids; an
    # unresolved name used to skip every table and print nothing (false negative).
    known = {t["kext"] for t in d["tables"]}
    want = None
    if args.kext:
        try:
            want = resolve_kext_name(args.kext, known)
        except KextNameError as exc:
            sys.exit(f"kext not in triage file: {args.kext!r} ({exc})")
        if want not in known:
            sys.exit(f"kext not in triage file: {args.kext!r}")
    out = []
    for t in d["tables"]:
        kn = t["kext"]
        if want and kn != want:
            continue
        st = starts.get(kn, [])
        if not st:
            continue
        for e in t["entries"]:
            lo, hi = func_extent(st, e["fn"])
            r = scan_fn(e["fn"], hi)
            if r is None:
                continue
            if len(r["idx_store"]) < args.min_idx:
                continue
            out.append({"kext": kn, "table": t["va"], "sel": e["sel"],
                        "fn": e["fn"], "decl_si": e["scalarIn"],
                        "decl_sisz": e["structIn"], "decl_so": e["scalarOut"],
                        "decl_sosz": e["structOut"], "extent": [lo, hi],
                        "n_idx": len(r["idx_store"]), "idx_store": r["idx_store"],
                        "arg_reads": r["arg_reads"], "stores": r["stores"],
                        "loads": r["loads"], "bounds_ops": r["bounds_ops"],
                        "ncalls": len(r["calls"])})

    out.sort(key=lambda x: (-x["n_idx"], len(x["arg_reads"]), x["kext"]))
    print(f"handlers with >= {args.min_idx} indexed stores: {len(out)}")
    for x in out:
        ar = ",".join(f"{k}x{v}" for k, v in sorted(x["arg_reads"].items()))
        print(f"\n{x['kext']:46s} sel {x['sel']:3d} fn {x['fn']:#x} "
              f"idx={x['n_idx']} stores={x['stores']} bounds={x['bounds_ops']}")
        print(f"    decl si={x['decl_si']} sisz={x['decl_sisz']} "
              f"so={x['decl_so']} sosz={x['decl_sosz']}   args: {ar or '-'}")
        for a, m, x2 in x["idx_store"][:8]:
            print(f"      {a:#x}  {m:5s} [{x2}]")
    if args.json:
        json.dump(out, open(args.json, "w"), indent=1)
        print(f"\nwrote {args.json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
