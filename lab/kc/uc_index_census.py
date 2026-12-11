#!/usr/bin/env python3
"""uc_index_census.py — data-dependent store indices inside the UC-reachable set.

No stride keying (the earlier census keyed on 0xb40/0x204/lsl #9 and therefore only
found the ANE record family). This pass asks the general question for every function
reachable from H11ANEInUserClient:

    is a store addressed as  base + idx*scale  where idx was LOADED FROM MEMORY
    (data-dependent), rather than produced by an induction counter?

For each hit it reports the function, the store, the index-load site, the scale, and
whether a conditional branch comparing the index register occurred between the load
and the store (a candidate bounds check).

    ~/pwnenv/bin/python lab/kc/uc_index_census.py [--top N]
"""
import argparse
import bisect
import collections
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import capstone  # noqa: E402
import ane_reach as AR  # noqa: E402

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
CALLEE_SAVED = {"x%d" % i for i in range(19, 29)}


def norm(r):
    r = r.strip()
    return "x" + r[1:] if r.startswith("w") and r[1:].isdigit() else r


def scan_fn(f, end, blob, vm):
    """Return [(store_va, ins, idx_reg, scale, load_va, guarded)] for one function."""
    out = []
    src = {}          # reg -> 'load' | 'imm' | 'induction' | 'addr' | None
    load_at = {}      # reg -> load site
    addr_idx = {}     # reg -> index register, for base+idx*scale addresses
    cmp_seen = set()  # regs compared since load
    base_of = {}      # reg -> base-address register lineage marker (unused, kept simple)
    code = blob[f - vm:end - vm]
    for t in MD.disasm(code, f):
        parts = [norm(p) for p in t.op_str.split(",")]
        d = parts[0] if parts else ""
        m = t.mnemonic
        if m in ("bl", "blr", "blraa", "braa", "braaz", "br", "ret"):
            for r in list(src):
                if r not in CALLEE_SAVED and not r.startswith("sp"):
                    src.pop(r, None)
                    load_at.pop(r, None)
            cmp_seen.clear()
            continue
        if m in ("ldr", "ldrb", "ldrh", "ldrsw", "ldur", "ldurb", "ldurh", "ldp", "ldpsw"):
            src[d] = "load"
            load_at[d] = t.address
            if m == "ldp" and len(parts) >= 2:
                src[parts[1]] = "load"
                load_at[parts[1]] = t.address
            continue
        if m == "mov" and len(parts) == 2 and parts[1].startswith("#"):
            src[d] = "imm"
            load_at.pop(d, None)
            continue
        if m == "mov" and len(parts) == 2:
            if parts[1] in src:
                src[d] = src[parts[1]]
                if parts[1] in load_at:
                    load_at[d] = load_at[parts[1]]
            else:
                src.pop(d, None)
                load_at.pop(d, None)
            continue
        if m in ("add", "sub") and len(parts) >= 4 and not parts[2].startswith("#"):
            # add xA, xBase, xIdx, sxtw|lsl|uxtw -- a data-dependent address
            idx = parts[2]
            if idx in src and src[idx] == "load":
                src[d] = "addr"
                addr_idx[d] = idx
                load_at[d] = load_at.get(idx)
            else:
                src.pop(d, None)
                addr_idx.pop(d, None)
            continue
        if m in ("add", "sub") and len(parts) >= 3 and parts[2].startswith("#"):
            s = src.get(parts[1])
            if s == "load":
                src[d] = "load"
                load_at[d] = load_at.get(parts[1])
            elif s == "imm":
                src[d] = "imm"
            elif s == "induction":
                src[d] = "induction"
            else:
                # add xA, xBase, xIdx, sxtw  -- address computation, not a value
                src.pop(d, None)
            continue
        if m in ("and", "orr", "lsl", "lsr", "asr", "uxtw", "ubfx", "ubfiz") and len(parts) >= 2:
            s = src.get(parts[1])
            if s == "load":
                src[d] = "load"
                load_at[d] = load_at.get(parts[1])
            else:
                src.pop(d, None)
                load_at.pop(d, None)
            continue
        if m in ("csel", "csinc", "csinv") and len(parts) >= 2:
            if parts[1] in src:
                src[d] = src[parts[1]]
                if parts[1] in load_at:
                    load_at[d] = load_at[parts[1]]
                if parts[1] in addr_idx:
                    addr_idx[d] = addr_idx[parts[1]]
            else:
                src.pop(d, None)
                addr_idx.pop(d, None)
            continue
        if m in ("cmp", "cmn", "tst", "subs", "adds"):
            for p in parts[1:]:
                if p in src and src[p] == "load":
                    cmp_seen.add(p)
            continue
        if m in ("cbz", "cbnz", "tbz", "tbnz"):
            if d in src and src[d] == "load":
                cmp_seen.add(d)
            continue
        if m in ("str", "strb", "strh", "stur", "sturb", "sturh", "stp") and "[" in t.op_str:
            mem = [norm(x) for x in t.op_str[t.op_str.find("[") + 1:t.op_str.find("]")].split(",")]
            idx = None
            scale = 0
            if len(mem) >= 3 and mem[1] in src and src[mem[1]] == "load":
                idx = mem[1]
                for part in mem[2:]:
                    if "lsl" in part:
                        try:
                            scale = int(part.split("#")[1], 0)
                        except (IndexError, ValueError):
                            scale = 0
            if idx is None and len(mem) >= 2 and mem[1] in src and src[mem[1]] == "load" and not mem[1].startswith("#"):
                idx = mem[1]
            if idx:
                out.append((t.address, "%s %s" % (m, t.op_str), idx, scale,
                            load_at.get(idx), idx in cmp_seen))
            elif mem[0] in src and src[mem[0]] == "addr":
                idx = addr_idx[mem[0]]
                out.append((t.address, "%s %s" % (m, t.op_str), idx, -1,
                            load_at.get(idx), idx in cmp_seen))
            continue
        if d and d in src:
            src.pop(d, None)
            load_at.pop(d, None)
            addr_idx.pop(d, None)
    return out


def control(va, want_store):
    img, vm, fo, blob, entries, fwd, ptrs = AR.build()
    i = bisect.bisect_right(entries, va) - 1
    f = entries[i]
    end = entries[i + 1] if i + 1 < len(entries) else f + 0x800
    hs = scan_fn(f, end, blob, vm)
    print("control fn 0x%x: %d hits" % (f, len(hs)))
    for h in hs:
        print("   store 0x%x %-30s idx=%s scale=%d load@%s guarded=%s"
              % (h[0], h[1], h[2], h[3], hex(h[4]) if h[4] else "-", h[5]))
    print("expected store 0x%x present: %s" % (want_store, any(h[0] == want_store for h in hs)))
    return 0 if any(h[0] == want_store for h in hs) else 1


def main():
    if "--control" in sys.argv:
        i = sys.argv.index("--control")
        return control(int(sys.argv[i + 1], 0), int(sys.argv[i + 2], 0))
    ap = argparse.ArgumentParser()
    ap.add_argument("--top", type=int, default=30)
    args = ap.parse_args()
    img, vm, fo, blob, entries, fwd, ptrs = AR.build()
    ffwd = AR.build_ffwd(fwd, entries, ptrs, blob, vm)

    def fn_of(a):
        i = bisect.bisect_right(entries, a) - 1
        return entries[i] if i >= 0 else None

    uc_targets = {t for slot, t in ptrs.items() if AR.UC_VTABLE <= slot < AR.UC_VTABLE_END}
    seeds = {fn_of(t) or t for t in uc_targets}
    closure, stack = set(), list(seeds)
    while stack:
        x = stack.pop()
        if x in closure:
            continue
        closure.add(x)
        for t in ffwd.get(x, ()):
            if t not in closure:
                stack.append(t)
    print("UC closure: %d functions" % len(closure))

    hits = []
    for f in sorted(closure):
        if f not in entries:
            continue
        i = entries.index(f)
        end = entries[i + 1] if i + 1 < len(entries) else f + 0x400
        for h in scan_fn(f, end, blob, vm):
            hits.append((f, end) + h)
    print("data-dependent store indices: %d in %d functions"
          % (len(hits), len({h[0] for h in hits})))
    ung = [h for h in hits if not h[6]]
    print("without a comparison on the index before the store: %d" % len(ung))
    for h in ung[:args.top]:
        print("   fn 0x%-12x store 0x%-12x %-28s idx=%s scale=%d load@%s"
              % (h[0], h[2], h[3], h[4], h[5], hex(h[6]) if h[6] else "-"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
