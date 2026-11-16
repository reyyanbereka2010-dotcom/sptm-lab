#!/usr/bin/env python3
"""G15 refinement: per-local extent for constant-destination `copyin` sites.

`stack_copyin.py` bounds a copy against the *frame* (`safe_top`, the lowest
callee-saved store).  That leaves an intra-frame caveat: a copy that stays inside
the frame but overruns a *neighbouring local* is not caught.  This script adds
the missing check — the destination buffer's own declared size — derived from
the zero-initialisation that covers it.

A destination's local extent is taken from, in order of preference:

  1. a `memset`/`bzero` call (`0xaa84ee0`) whose x0 resolves to the destination
     and whose x1 is a constant size  ->  [dst, dst + size)
  2. the vectorised zero-init idiom `movi v0.2d,#0; str/stp q0,q0,[sp,#k]`
     whose region starts exactly at the destination  ->  [dst, dst + width)
  3. otherwise the frame bound (`safe_top - dst`), i.e. the current behaviour.

The check is `len <= local_extent`.  A site whose length exceeds its own local
extent (while still fitting the frame) is the intra-frame-overlap candidate the
G15 caveat names.
"""
import argparse
import json
import sys
from collections import Counter

sys.path.insert(0, "lab/kc")
import alloc_undersize as A  # noqa: E402
import stack_copyin as S  # noqa: E402

BZERO = 0xFFFF_FFF0_0AA8_4EE0
MD = S.MD


def _regs_of(ins):
    return [S.canon(ins.reg_name(o.reg)) for o in ins.operands if o.type == 1]


def _zero_store_width(ins, mnem, v0_zero):
    """Bytes written by a zero store, or 0 if the store is not a zero store.

    Capstone reports both `wzr` and `xzr` as `xzr`, so the register *width* is
    read from the assembly text, not the normalised register name.
    """
    ops = [tok.strip() for tok in ins.op_str.split(",")]
    if not ops:
        return 0
    first = ops[0]
    if mnem == "stp":
        if len(ops) < 2:
            return 0
        second = ops[1]
        if first in ("xzr", "wzr") and second in ("xzr", "wzr"):
            return 8 if (first == "wzr" or second == "wzr") else 16
        if v0_zero and first == "q0" and second == "q0":
            return 32
        return 0
    if mnem in ("str", "stur"):
        if first == "xzr":
            return 8
        if first == "wzr":
            return 4
        if v0_zero and first == "q0":
            return 16
        return 0
    if mnem == "strh":
        return 2 if first in ("xzr", "wzr") else 0
    if mnem == "strb":
        return 1 if first in ("xzr", "wzr") else 0
    return 0


def zero_regions(fn):
    """List of (start_off, size) zero-init regions in entry-sp coordinates."""
    regions = []
    v0_zero = False
    for ins in fn.ins:
        m = ins.mnemonic
        d = fn.sp_at(ins.address)
        # track `movi v0, #0`
        if m == "movi" and len(ins.operands) >= 1 and ins.operands[0].type == 1:
            if S.canon(ins.reg_name(ins.operands[0].reg)) == "v0" and "#0000" in ins.op_str:
                v0_zero = True
            continue
        if m in ("stp", "str", "stur", "strh", "strb") and d is not None:
            mo = S.mem_op(ins)
            if mo is None or not mo.base:
                continue
            width = _zero_store_width(ins, m, v0_zero)
            if width:
                base = S.canon(ins.reg_name(mo.base))
                bv, _ = fn.eval_reg(ins.address, base)
                if bv is not None and len(bv) == 1:
                    regions.append((S.signed(next(iter(bv)) + mo.disp), width))
        if m == "bl" and ins.operands and ins.operands[0].type == 2:
            tgt = ins.operands[0].imm & S.M64
            if tgt == BZERO and d is not None:
                dn, _ = fn.eval_reg(ins.address, "x0")
                sz, _ = fn.eval_reg(ins.address, "x1")
                if dn is not None and sz is not None and len(dn) == 1 and len(sz) == 1:
                    regions.append((S.signed(next(iter(dn))),
                                    next(iter(sz))))
    return regions


def merge(regions):
    """Merge overlapping/adjacent zero-init intervals into maximal regions."""
    spans = sorted((s, s + n) for s, n in regions if n > 0)
    out = []
    for lo, hi in spans:
        if out and lo <= out[-1][1]:
            out[-1] = (out[-1][0], max(out[-1][1], hi))
        else:
            out.append((lo, hi))
    return out


def local_extent(fn, dst_off, frame_ext):
    """Size of the destination local, or `frame_ext` if undecidable.

    The extent is measured from the *merged* zero-init region that contains the
    destination: `end - dst_off`.  Reading per-store instead of merging reports a
    partial first store (e.g. one `str q0`) as the whole buffer and is a false
    positive (verified against `0xa213d08`, `0xa3d37b0`).
    """
    for lo, hi in merge(zero_regions(fn)):
        if lo <= dst_off < hi:
            ext = hi - dst_off
            if 0 < ext <= frame_ext:
                return ext, True
    return frame_ext, False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json")
    args = ap.parse_args()

    data = open(A.KERNEL, "rb").read()
    regions = A.kext_regions(data)
    idx = A.build_index(data, regions)
    sites = sorted(idx.get(S.COPYIN, []))
    cache = {}
    rows = []
    for s in sites:
        try:
            r = S.classify(data, regions, None, s, cache)
        except Exception as e:
            rows.append({"site": s, "kind": "error", "why": repr(e)})
            continue
        if r is None or r.get("kind") != "dst-const" or not r.get("len") \
                or r.get("extent") is None or len(r.get("dst") or []) != 1:
            rows.append(r or {"site": s, "kind": "undecidable"})
            continue
        fn = cache[r["func"]]
        dst_off = r["dst_off"]
        ext, from_local = local_extent(fn, dst_off, r["extent"])
        ln = max(r["len"])
        r["local_extent"] = ext
        r["local_known"] = from_local
        r["local_violation"] = ln > ext
        rows.append(r)

    concrete = [r for r in rows if r.get("kind") == "dst-const" and r.get("len")]
    known = [r for r in concrete if r.get("local_known")]
    newviol = [r for r in concrete if r.get("local_violation")]
    narrowed = [r for r in concrete if r.get("local_known")
                and r["local_extent"] < r["extent"]]
    print(f"copyin constant-dst sites            : {len([r for r in rows if r.get('kind')=='dst-const'])}")
    print(f"  with a concrete length             : {len(concrete)}")
    print(f"  destination local size resolvable  : {len(known)}")
    print(f"  local extent narrower than frame   : {len(narrowed)}")
    print(f"  len > own-local-extent (candidates): {len(newviol)}")
    for r in sorted(newviol, key=lambda x: x["site"]):
        print(f"    VIOL {r['site']:#x} func {r['func']:#x} dst_off {r['dst_off']:#x} "
              f"len {[hex(x) for x in r['len']]} local {r['local_extent']:#x} "
              f"frame {r['extent']:#x} style {r['style']}")
    if args.json:
        json.dump(rows, open(args.json, "w"), indent=1, default=str)


if __name__ == "__main__":
    main()
