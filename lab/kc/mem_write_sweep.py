#!/usr/bin/env python3
"""Scoping sweep: in-kernel `memcpy`/`memset`/`bcopy` into a constant stack
destination whose length can exceed the frame.

Same frame model as `stack_copyin.py` (entry-sp coordinates, `safe_top` = lowest
callee-saved store).  The only difference is the callee and the register holding
the destination:

    memcpy 0xaa84d30   x0=dst  x1=src  x2=n
    memset 0xaa84ee0   x0=dst  x1=val  x2=n   (bzero; the leaf moves x2<-x1)
    bcopy  0xaa84d20   x1=dst  x2=n           (swap thunk `mov x3,x0; mov x0,x1;
                                               mov x1,x3` falling into the
                                               0xaa84d30 core; caller passes
                                               src=x0, dst=x1)

This is a *scoping* pass (which sites are stack-destined at all, and how many are
constant-length), not the G15 writeup.  Constant-length sites with
`dst + len > safe_top` are printed as candidates for hand-verification;
symbolic-length sites are counted, never claimed safe.

Lengths are decided with `stack_copyin.Func.eval_len`: exact constant folding
(csel/csinc/csneg/csinv of constants, movz/movk chains) plus sound clamp/guard
bounds (`cmp`+`csel` min-clamps, forced cmp+b.cond guard chains) -- the folded
value / bound is reported in the row (`len`, `len_kind`, `len_bound`).

CLI:
  --class memcpy,memset,bcopy   subset of the known classes to sweep
                                (default: memcpy,memset = original behaviour)
  --json OUT                    write rows to OUT.  A single class writes the
                                rows array; several classes write an object
                                keyed by class.  Without --json each class is
                                written to /tmp/sweep_<class>.json as before.
"""
import sys

sys.path.insert(0, "lab/kc")
import alloc_undersize as A  # noqa: E402
import stack_copyin as S  # noqa: E402

TARGETS = {
    # memcpy: x0=dst, x1=src, x2=n (verified in the leaf before the copy loop)
    "memcpy": (0xFFFF_FFF0_0AA8_4D30, "x0", "x2"),
    # 0xaa84ee0 is bzero(dst, n): the leaf does `mov x2, x1; eor x1, x1, x1`
    # before its zero-fill loop, so the caller passes the length in x1.
    "memset": (0xFFFF_FFF0_0AA8_4EE0, "x0", "x1"),
    # 0xaa84d20 is the bcopy(src, dst, n) thunk: it swaps x0/x1 (src->x1,
    # dst->x0) with x3 as scratch and falls into the 0xaa84d30 core, so at the
    # call site the destination is in x1 and the length in x2.
    "bcopy": (0xFFFF_FFF0_0AA8_4D20, "x1", "x2"),
}


def classify_p(data, regions, site, dst_reg, len_reg, cache):
    fs = A.func_start(data, regions, site)
    if fs is None:
        return None
    if fs in cache:
        fn = cache[fs]
    else:
        fn = S.Func(data, regions, fs)
        cache[fs] = fn
    if site not in fn.by_addr:
        return None
    dst, dst_desc = fn.eval_reg(site, dst_reg)
    ln, ln_desc, ln_kind = fn.eval_len(site, len_reg)
    safe_top, frame_top, style = S.frame_map(fn)
    res = {"site": site, "func": fs, "dst_desc": dst_desc, "len_desc": ln_desc,
           "len_kind": ln_kind, "style": style,
           "safe_top": safe_top, "frame_top": frame_top,
           "dst": sorted(dst) if dst is not None else None,
           "len": sorted(ln) if ln is not None else None,
           "len_bound": max(ln) if ln else None}
    if dst is None:
        res["kind"] = "dst-symbolic"
        return res
    res["kind"] = "dst-const"
    if safe_top is None or len(dst) != 1:
        res["extent"] = None
        return res
    off = S.signed(dst.pop())
    res["extent"] = safe_top - off
    res["dst_off"] = off
    return res


def main():
    import argparse
    import json
    from collections import Counter

    ap = argparse.ArgumentParser(
        description="memcpy/memset/bcopy -> constant-stack-destination sweep")
    ap.add_argument("--json", metavar="OUT",
                    help="write results to OUT (single class: rows array; "
                         "several classes: object keyed by class).  Without "
                         "it each class goes to /tmp/sweep_<class>.json "
                         "(original behaviour).")
    ap.add_argument("--class", dest="classes", metavar="LIST",
                    help="comma-separated subset of %s (default: memcpy,memset)"
                         % ",".join(sorted(TARGETS)))
    args = ap.parse_args()

    classes = [c.strip() for c in (args.classes.split(",") if args.classes
                                   else ["memcpy", "memset"]) if c.strip()]
    bad = [c for c in classes if c not in TARGETS]
    if bad:
        ap.error("unknown class(es): %s (known: %s)"
                 % (",".join(bad), ",".join(sorted(TARGETS))))

    data = open(A.KERNEL, "rb").read()
    regions = A.kext_regions(data)
    idx = A.build_index(data, regions)
    out = {}
    for name in classes:
        addr, dst_reg, len_reg = TARGETS[name]
        sites = sorted(idx.get(addr, []))
        cache = {}
        rows = []
        for s in sites:
            try:
                r = classify_p(data, regions, s, dst_reg, len_reg, cache)
            except Exception as e:
                r = {"site": s, "kind": "error", "why": repr(e)}
            if r is None:
                r = {"site": s, "kind": "undecidable"}
            rows.append(r)
        st = [r for r in rows if r.get("kind") == "dst-const"]
        cl = [r for r in st if r.get("len")]
        viol = [r for r in cl if r.get("extent") is not None
                and max(r["len"]) > r["extent"]]
        print(f"\n=== {name} {addr:#x}  sites {len(sites)}  "
              f"{dict(Counter(r['kind'] for r in rows))}")
        print(f"    dst-const {len(st)}  const-len {len(cl)}  "
              f"symbolic-len {len(st)-len(cl)}  violations {len(viol)}")
        print("    decided by: %s" % dict(Counter(
            r.get("len_kind") for r in cl)))
        for r in viol:
            print(f"    VIOL {r['site']:#x} func {r['func']:#x} "
                  f"dst_off {r.get('dst_off'):#x} "
                  f"len {[hex(x) for x in r['len']]} ext {r.get('extent'):#x} "
                  f"style {r['style']}")
        if args.json:
            out[name] = rows
        else:
            json.dump(rows, open(f"/tmp/sweep_{name}.json", "w"), indent=1,
                      default=str)
    if args.json:
        payload = out[classes[0]] if len(classes) == 1 else out
        json.dump(payload, open(args.json, "w"), indent=1, default=str)
        print(f"\nwrote {args.json}"
              + ("" if len(classes) > 1 else " (%s rows)" % classes[0]))


if __name__ == "__main__":
    main()
