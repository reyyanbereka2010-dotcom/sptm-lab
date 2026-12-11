#!/usr/bin/env python3
"""Store-shape scan over every dispatch-table handler reachable from a table.

From-scratch, whole-image.  For each (kext, table, entry) in the kctriage
inventory we take the handler's exact function extent from LC_FUNCTION_STARTS
(never a backward `bti c` guess) and disassemble it, then report two separate
store populations:

  IDX      stores with a register-offset address (Xt,[Xn,Xm,LSL #k]) -- the
           shape that becomes an OOB write if Xm is attacker-sized.  Tagged
           IDX and, per store, with the index/base provenance and a bound
           verdict (see below).
  IMM      stores with an immediate displacement only (Xt,[Xn,#imm]) -- by far
           the larger population and the one the old scan never looked at.
           Tagged IMM-OBJ (base resolved to a non-stack object) or IMM-STACK
           (base is sp/x29 or derived from it), with the base-register
           provenance that produced the tag.

Bound verdicts (register-indexed stores only).  For every indexed store we look
for bounds on the index register:

  * guard  -- `cmp/cmn/subs/adds/tst` on the index followed within two
              instructions by a conditional branch, or `cbz/cbnz/tbz/tbnz` on
              the index;
  * clamp  -- `and/bic/ubfx/ubfiz/sbfx/sbfiz/bfxil` of the index with an
              immediate.

  linear   the old test: the bound appears earlier in the instruction listing
           (a backward slice inside the extent, path-insensitive);
  cfg      the bound's basic block dominates the store's basic block in the
           CFG built from direct branches inside the LC_FUNCTION_STARTS extent,
           and -- for a guard -- at least one successor of the guard block
           cannot reach the store (i.e. the check can actually skip it).

Both verdicts are reported per store; `--json` carries both so the linear-vs-CFG
verdict changes can be counted.  Output is a ranked candidate list, not a
verdict: bounds must still be checked by hand.

Usage: handler_scan.py <kctriage.json> [--kext N] [--min-idx 1] [--min-imm 1]
                      [--show-args] [--show-imm] [--json OUT]
"""
__import__('sys').path.append(__import__('os').path.dirname(__import__('os').path.dirname(__import__('os').path.abspath(__file__))))
from arm64_sweep import disasm_all  # noqa: E402
import argparse
import bisect
import collections
import json
import os
import sys

import capstone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from kext_names import KextNameError, resolve_kext_name  # noqa: E402

import ax                                      # noqa: E402
import arm64_cfg as CFG                        # noqa: E402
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
# Subsets used by the dominance test: a *comparison* can guard a branch; a
# *clamp* bounds a register without one.
CMP_OPS = frozenset(("cmp", "cmn", "subs", "adds", "tst", "ccmp", "ccmn"))
# Masking ops bound the *result* by an immediate: they count as a clamp on the
# register they write, whether or not that register was a source.  `bfi`/
# `bfxil` are deliberately absent: they insert bits into an existing value and
# do not bound it.
CLAMP_OPS = frozenset(("and", "ands", "bic", "ubfx", "ubfiz", "sbfx", "sbfiz"))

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

ARGNUMS = frozenset(range(8))
# Provenance tags that mean "the base is (or is derived from) this thread's
# stack", i.e. the store cannot be an attacker-indexed object write.
STACK_PROV = frozenset(("SP", "FP", "SP-DERIVED", "FP-DERIVED", "MEM-STACK"))


def _num(name):
    """Normalise a register name to an x-register number (-1 = sp)."""
    if not name:
        return None
    if name in ("sp", "wsp"):
        return -1
    if name in ("xzr", "wzr"):
        return None
    if name in ("fp", "x29", "w29"):
        return 29
    if name in ("lr", "x30", "w30"):
        return 30
    if name[0] in "xw" and name[1:].isdigit():
        return int(name[1:])
    return None


def _written(ins):
    out = set()
    for op in ins.operands:
        if op.type == capstone.arm64.ARM64_OP_REG and op.access & capstone.CS_AC_WRITE:
            n = _num(ins.reg_name(op.reg))
            if n is not None:
                out.add(n)
    return out


def _reads(ins):
    """Registers read by `ins`, including base/index inside a memory operand.

    capstone's ARM64 decoder marks the first operand of `cmp`/`cmn`/`subs`/
    `adds` as WRITE (the alias destination is the flags/xzr), so a pure
    `access & READ` test would never see the compared register and every
    comparison would look like a bound on nothing.
    """
    out = set()
    cmpish = ins.mnemonic in CMP_OPS
    for op in ins.operands:
        if op.type == capstone.arm64.ARM64_OP_REG:
            if op.access & capstone.CS_AC_READ or cmpish:
                n = _num(ins.reg_name(op.reg))
                if n is not None:
                    out.add(n)
        elif op.type == capstone.arm64.ARM64_OP_MEM:
            for r in (op.mem.base, op.mem.index):
                if r:
                    n = _num(ins.reg_name(r))
                    if n is not None:
                        out.add(n)
    return out


def _has_imm(ins):
    return any(op.type == capstone.arm64.ARM64_OP_IMM for op in ins.operands)


def _mem_base_num(ins):
    for op in ins.operands:
        if op.type == capstone.arm64.ARM64_OP_MEM and op.mem.base:
            return _num(ins.reg_name(op.mem.base))
    return None


def _prov_reg(insns, pos, reg, depth=0):
    """Provenance of `reg` at instruction index `pos`, by backward def scan.

    Returns one of SP / FP / SP-DERIVED / FP-DERIVED / ARG / GLOBAL /
    MEM-STACK / MEM-OBJ / ALLOC / REGDEF / UNKNOWN.  The first writer at or
    before `pos` decides, with `mov` chains followed `depth` levels deep (the
    scan is local provenance, not a sound reaching-definition analysis; the
    store itself is still reported either way).
    """
    if reg is None:
        return "UNKNOWN"
    if reg == -1:
        return "SP"
    if reg == 29:
        return "FP"
    for j in range(pos - 1, max(-1, pos - 240), -1):
        d = insns[j]
        if reg not in _written(d):
            continue
        m = d.mnemonic
        if m in ("adrp", "adr"):
            return "GLOBAL"
        if m == "mov" and depth < 3:
            srcs = sorted(_reads(d))
            if -1 in srcs:
                return "SP-DERIVED"
            if 29 in srcs:
                return "FP-DERIVED"
            if srcs and srcs[-1] in ARGNUMS:
                return "ARG"
            if srcs:
                return _prov_reg(insns, j, srcs[-1], depth + 1)
            return "REGDEF"
        if m in ("add", "sub", "adds", "subs", "orr", "and", "lsl", "lsr", "asr"):
            if -1 in _reads(d) and m in ("add", "sub", "adds", "subs"):
                return "SP-DERIVED"
            return "REGDEF"
        if is_load(m):
            mb = _mem_base_num(d)
            return "MEM-STACK" if mb in (-1, 29) else "MEM-OBJ"
        if m in ("bl", "blr") or m.startswith("blra"):
            return "ALLOC"
        return "REGDEF"
    return "ARG" if reg in ARGNUMS else "UNKNOWN"


def _scan_bounds(insns, rng, idxreg):
    hits = []
    if idxreg is None:
        return hits
    for j in rng:
        ins = insns[j]
        m = ins.mnemonic
        if m in CMP_OPS and idxreg in _reads(ins):
            for k in (j + 1, j + 2):
                if k < len(insns) and CFG.is_cond_branch(insns[k].mnemonic):
                    hits.append((ins.address, "guard", j))
                    break
        elif m in ("cbz", "cbnz", "tbz", "tbnz") and idxreg in _reads(ins):
            hits.append((ins.address, "guard", j))
        elif m in CLAMP_OPS and idxreg in _written(ins) and _has_imm(ins):
            hits.append((ins.address, "clamp", j))
    return hits


def _bounds_for(insns, pos, idxreg):
    """Bounds on `idxreg` that appear before instruction index `pos`."""
    return _scan_bounds(insns, range(pos), idxreg)


def _bounds_after(insns, pos, idxreg):
    """Bounds on `idxreg` that appear after instruction index `pos`."""
    return _scan_bounds(insns, range(pos + 1, len(insns)), idxreg)


def _dominance(insns, lo, hi, stores):
    """Attach linear + CFG bound verdicts to every indexed store."""
    order, blocks = CFG.build(insns, lo, hi)
    if not order:
        return stores
    dom = CFG.dominators(order, blocks)
    idxmap = {a: i for i, a in enumerate(order)}
    pos_of = {ins.address: i for i, ins in enumerate(insns)}
    reach_cache = {}

    def can_reach_block(src, dst):
        key = (src, dst)
        if key not in reach_cache:
            reach_cache[key] = CFG.can_reach(order, blocks, src, dst)
        return reach_cache[key]

    for st in stores:
        idxreg = st["index_num"]
        hits = _bounds_for(insns, pos_of.get(st["addr"], 0), idxreg)
        sblk = CFG.block_of(order, st["addr"])
        linear = bool(hits)
        cfg_ok = False
        best = None
        loop = None
        for (a, kind, j) in hits:
            gblk = CFG.block_of(order, a)
            if gblk is None or sblk is None:
                continue
            if not CFG.dominates(dom, idxmap, gblk, sblk):
                continue
            if kind == "guard":
                # the check must be able to skip the store
                esc = any(not can_reach_block(s, sblk) for s in blocks[gblk].succ)
                if not esc:
                    continue
            cfg_ok = True
            best = (a, kind)
            break
        if not cfg_ok:
            # A check *after* the store on a cycle through it is a loop-carried
            # bound (induction variable).  Reported, never credited as a
            # dominating guard: nothing on the entry path to the first
            # iteration enforces it.
            for (a, kind, j) in _bounds_after(insns, pos_of.get(st["addr"], 0), idxreg):
                gblk = CFG.block_of(order, a)
                if gblk is None or sblk is None:
                    continue
                if can_reach_block(sblk, gblk) and can_reach_block(gblk, sblk):
                    loop = "%#x/%s" % (a, kind)
                    break
        st["linear_bounded"] = linear
        st["cfg_bounded"] = cfg_ok
        st["cfg_bound"] = ("%#x/%s" % best) if best else None
        st["loop_bound"] = loop
        st["changed"] = (linear != cfg_ok)
    return stores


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
    """Return dict with both store populations, arg reads, and load counts."""
    o = ax.fo(fn)
    if o is None:
        return None
    nbytes = max(4, hi - fn)
    nbytes = min(nbytes, 0x8000)
    insns = list(disasm_all(MD, ax.DATA[o:o + nbytes], fn))
    res = {"idx_store": [], "imm_store": [], "arg_reads": {}, "stores": 0,
           "loads": 0, "calls": [], "bounds_ops": 0, "insns": insns}
    for pos, ins in enumerate(insns):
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
            if mem is None:
                continue
            store = is_store(m)
            if store:
                res["stores"] += 1
            else:
                res["loads"] += 1
            base = ins.reg_name(mem.mem.base) if mem.mem.base else None
            idx = ins.reg_name(mem.mem.index) if mem.mem.index else None
            disp = mem.mem.disp
            if store and idx:
                bnum, inum = _num(base), _num(idx)
                res["idx_store"].append({
                    "addr": ins.address, "mnem": m,
                    "mem": "%s,%s,#%d" % (base, idx, disp),
                    "base": base, "index": idx,
                    "base_num": bnum, "index_num": inum,
                    "base_prov": _prov_reg(insns, pos, bnum),
                    "index_prov": _prov_reg(insns, pos, inum),
                })
            elif store and base:
                bnum = _num(base)
                prov = _prov_reg(insns, pos, bnum)
                res["imm_store"].append({
                    "addr": ins.address, "mnem": m,
                    "mem": "%s,#%d" % (base, disp), "base": base,
                    "base_num": bnum, "base_prov": prov,
                    "kind": "IMM-STACK" if prov in STACK_PROV else "IMM-OBJ",
                })
            if base in ("x2",) and disp in ARG_OFFS and is_load(m):
                res["arg_reads"][ARG_OFFS[disp]] = res["arg_reads"].get(ARG_OFFS[disp], 0) + 1
    return res


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("triage")
    ap.add_argument("--kext")
    ap.add_argument("--min-idx", type=int, default=1)
    ap.add_argument("--min-imm", type=int, default=1,
                    help="also report handlers with at least N immediate-offset "
                         "stores (default 1; set 0 to hide the imm-only set)")
    ap.add_argument("--show-args", action="store_true")
    ap.add_argument("--show-imm", action="store_true",
                    help="print the individual immediate-offset stores")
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
    scanned = 0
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
            scanned += 1
            if len(r["idx_store"]) < args.min_idx and len(r["imm_store"]) < args.min_imm:
                continue
            if r["idx_store"]:
                _dominance(r["insns"], lo, hi, r["idx_store"])
            imm_prov = collections.Counter(x["base_prov"] for x in r["imm_store"])
            n_obj = sum(1 for x in r["imm_store"] if x["kind"] == "IMM-OBJ")
            idx_detail = [{k: v for k, v in x.items() if k != "insns"}
                          for x in r["idx_store"]]
            out.append({
                "kext": kn, "table": t["va"], "sel": e["sel"],
                "fn": e["fn"], "decl_si": e["scalarIn"],
                "decl_sisz": e["structIn"], "decl_so": e["scalarOut"],
                "decl_sosz": e["structOut"], "extent": [lo, hi],
                "n_idx": len(r["idx_store"]),
                "idx_store": [(x["addr"], x["mnem"], x["mem"]) for x in r["idx_store"]],
                "idx_detail": idx_detail,
                "n_imm": len(r["imm_store"]),
                "n_imm_obj": n_obj,
                "n_imm_stack": len(r["imm_store"]) - n_obj,
                "imm_store": [(x["addr"], x["mnem"], x["mem"], x["kind"],
                               x["base_prov"]) for x in r["imm_store"]],
                "imm_prov": dict(imm_prov),
                "arg_reads": r["arg_reads"], "stores": r["stores"],
                "loads": r["loads"], "bounds_ops": r["bounds_ops"],
                "ncalls": len(r["calls"]),
                "bound_verdicts": {
                    "linear_bounded": sum(1 for x in r["idx_store"] if x["linear_bounded"]),
                    "cfg_bounded": sum(1 for x in r["idx_store"] if x["cfg_bounded"]),
                    "cfg_unbounded": sum(1 for x in r["idx_store"] if not x["cfg_bounded"]),
                    "changed": sum(1 for x in r["idx_store"] if x["changed"]),
                },
            })

    out.sort(key=lambda x: (-x["n_idx"], -x["n_imm"], x["kext"]))
    n_idx_h = sum(1 for x in out if x["n_idx"])
    n_imm_h = sum(1 for x in out if x["n_imm"])
    n_both = sum(1 for x in out if x["n_idx"] and x["n_imm"])
    tot_idx = sum(x["n_idx"] for x in out)
    tot_imm = sum(x["n_imm"] for x in out)
    tot_obj = sum(x["n_imm_obj"] for x in out)
    prov = collections.Counter()
    for x in out:
        prov.update(x["imm_prov"])
    lin = sum(x["bound_verdicts"]["linear_bounded"] for x in out)
    cfg = sum(x["bound_verdicts"]["cfg_bounded"] for x in out)
    unb = sum(x["bound_verdicts"]["cfg_unbounded"] for x in out)
    chg = sum(x["bound_verdicts"]["changed"] for x in out)
    chg_h = sum(1 for x in out if x["bound_verdicts"]["changed"])
    l2c = sum(1 for x in out for s in x["idx_detail"]
              if s["linear_bounded"] and not s["cfg_bounded"])
    c2l = sum(1 for x in out for s in x["idx_detail"]
              if s["cfg_bounded"] and not s["linear_bounded"])
    loopb = sum(1 for x in out for s in x["idx_detail"]
                if not s["cfg_bounded"] and s.get("loop_bound"))

    print(f"tables: {len(d['tables'])}   entries: {sum(len(t['entries']) for t in d['tables'])}"
          f"   handlers scanned: {scanned}")
    print(f"handlers with >= {args.min_idx} indexed stores: {n_idx_h}"
          f"   (register-indexed stores: {tot_idx})")
    print(f"handlers with >= {args.min_imm} immediate-offset stores: {n_imm_h}"
          f"   (immediate-offset stores: {tot_imm}; both populations: {n_both})")
    print(f"IMM split: IMM-OBJ={tot_obj}  IMM-STACK={tot_imm - tot_obj}")
    print("IMM base provenance: " +
          ", ".join(f"{k}={v}" for k, v in sorted(prov.items(), key=lambda kv: -kv[1])))
    print(f"bound verdicts on {tot_idx} indexed stores: "
          f"linear_bounded={lin} cfg_bounded={cfg} cfg_unbounded={unb} "
          f"(of the unbounded, loop-carried check but no dominating guard={loopb})")
    print(f"verdict changes linear->cfg: {chg} stores in {chg_h} handlers "
          f"(linear_bounded->cfg_unbounded={l2c}, cfg_bounded->linear_unbounded={c2l})")

    for x in out:
        ar = ",".join(f"{k}x{v}" for k, v in sorted(x["arg_reads"].items()))
        print(f"\n{x['kext']:46s} sel {x['sel']:3d} fn {x['fn']:#x} "
              f"idx={x['n_idx']} imm={x['n_imm']} (obj={x['n_imm_obj']},"
              f"stack={x['n_imm_stack']}) stores={x['stores']} bounds={x['bounds_ops']}")
        print(f"    decl si={x['decl_si']} sisz={x['decl_sisz']} "
              f"so={x['decl_so']} sosz={x['decl_sosz']}   args: {ar or '-'}")
        for s in x["idx_detail"][:8]:
            v = ("CFG" if s["cfg_bounded"] else
                 ("linear-only" if s["linear_bounded"] else "unbounded"))
            print(f"      {s['addr']:#x}  IDX {s['mnem']:5s} [{s['mem']}]"
                  f"  base={s['base_prov']} index={s['index_prov']}  bound={v}")
        if args.show_imm:
            for a, m, mem, kind, p in x["imm_store"][:8]:
                print(f"      {a:#x}  {kind} {m:5s} [{mem}]  base={p}")
    if args.json:
        json.dump(out, open(args.json, "w"), indent=1)
        print(f"\nwrote {args.json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
