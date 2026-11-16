#!/usr/bin/env python3
"""Scoping sweep: in-kernel `memcpy`/`memset`/`bcopy` into a constant stack
destination whose length can exceed the frame.

Same frame model as `stack_copyin.py` (entry-sp coordinates, `safe_top` = lowest
callee-saved store).  The only difference is the callee and the register holding
the destination:

    memcpy 0xaa84d30   x0=dst  x1=src  x2=n
    memset 0xaa84ee0   x0=dst  x1=val  x2=n

This is a *scoping* pass (which sites are stack-destined at all, and how many are
constant-length), not the G15 writeup.  Constant-length sites with
`dst + len > safe_top` are printed as candidates for hand-verification;
symbolic-length sites are counted, never claimed safe.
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
    ln, ln_desc = fn.eval_reg(site, len_reg)
    safe_top, frame_top, style = S.frame_map(fn)
    res = {"site": site, "func": fs, "dst_desc": dst_desc, "len_desc": ln_desc,
           "style": style, "safe_top": safe_top, "frame_top": frame_top,
           "dst": sorted(dst) if dst is not None else None,
           "len": sorted(ln) if ln is not None else None}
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
    data = open(A.KERNEL, "rb").read()
    regions = A.kext_regions(data)
    idx = A.build_index(data, regions)
    for name, (addr, dst_reg, len_reg) in TARGETS.items():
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
        from collections import Counter
        st = [r for r in rows if r.get("kind") == "dst-const"]
        cl = [r for r in st if r.get("len")]
        viol = [r for r in cl if r.get("extent") is not None
                and max(r["len"]) > r["extent"]]
        print(f"\n=== {name} {addr:#x}  sites {len(sites)}  "
              f"{dict(Counter(r['kind'] for r in rows))}")
        print(f"    dst-const {len(st)}  const-len {len(cl)}  "
              f"symbolic-len {len(st)-len(cl)}  violations {len(viol)}")
        for r in viol:
            print(f"    VIOL {r['site']:#x} func {r['func']:#x} "
                  f"dst_off {r.get('dst_off'):#x} "
                  f"len {[hex(x) for x in r['len']]} ext {r.get('extent'):#x} "
                  f"style {r['style']}")
        import json
        json.dump(rows, open(f"/tmp/sweep_{name}.json", "w"), indent=1,
                  default=str)


if __name__ == "__main__":
    main()
