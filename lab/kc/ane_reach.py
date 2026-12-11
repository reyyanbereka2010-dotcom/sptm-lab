#!/usr/bin/env python3
"""ane_reach.py — closed call-graph reachability for the ANE program-load chain.

Closes the indirect-call graph the earlier bl-only walks could not: every 8-byte
word in the kext's __DATA_CONST/__DATA that decodes (kernelcache chained-fixup
encoding, low 30 bits = whole-file offset) to a text address is treated as a
function pointer (vtable slot or IOExternalMethodDispatch entry). Edges are:
  - direct bl/b between functions,
  - pointer word -> pointed-to function (indirect entry).
Then:
  --from VA   reverse-reachability: which functions reach VA,
  and report which of them are pointer-word targets and whether any pointer word
  lies inside the H11ANEInUserClient vtable.

    ~/pwnenv/bin/python lab/kc/ane_reach.py 0xfffffff008972c58
"""
import bisect
import collections
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import capstone  # noqa: E402
import indirect_calls as IC  # noqa: E402

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
KEXT = "com.apple.driver.AppleH11ANEInterface"
UC_VTABLE = 0xfffffff007dcde18
UC_VTABLE_END = UC_VTABLE + 0x900
PACIBSP = 0xD503237F
BTI_C = 0xD503245F


try:  # device-identity guard: prints the image id, refuses $KC_EXPECT
    import kcimage
except ImportError:  # a bare copy still runs, without the guard
    kcimage = None

def text_vas(img):
    """[(vm, fo, fs)] for the kext's __TEXT_EXEC plus the whole-cache map for decoding."""
    out = []
    for _seg, vm, fo, fs, _s in IC.segments(img.data, img.kext(KEXT)):
        if _seg == "__TEXT_EXEC":
            out.append((vm, fo, fs))
    return out


def decode_ptr(img, w):
    """KC rebase word -> text VA (kext or kernel), else None."""
    t = w & 0x3FFFFFFF
    if not (0x4000 < t < 0x4000000) or (w >> 62) != 2:
        return None
    for _name, h in img.fs:
        for _seg, vm, fo, fs, _s in IC.segments(img.data, h):
            if _seg in ("__TEXT_EXEC",) and fo <= t < fo + fs:
                return vm + (t - fo)
    return None


def build(path="lab/kc/kernel-24A446.decompressed"):
    if kcimage is not None:
        kcimage.guard(path)
    img = IC.Image(path=path)
    hdr = img.kext(KEXT)
    execs = [(vm, fo, fs) for _s, vm, fo, fs, _x in IC.segments(img.data, hdr) if _s == "__TEXT_EXEC"]
    vm, fo, fs = execs[0]
    blob = img.data[fo:fo + fs]
    n = len(blob) // 4
    words = [w for (w,) in struct.iter_unpack("<I", blob[:n * 4])]
    # entries: pacibsp OR bti c that immediately follows a ret/pacibsp boundary
    # pacibsp only: `bti c` words are mostly branch landing pads INSIDE functions;
    # counting them as entries fragments the call graph (found the hard way).
    entries = [vm + k * 4 for k, w in enumerate(words) if w == PACIBSP]
    # bl/b edges
    edges = collections.defaultdict(set)      # callee -> set(callers) reversed below
    fwd = collections.defaultdict(set)
    for k, w in enumerate(words):
        op = w >> 26
        if op in (0x25, 0x05):
            imm = w & 0x3FFFFFF
            if imm & (1 << 25):
                imm -= 1 << 26
            t = vm + k * 4 + (imm << 2)
            src = vm + k * 4
            fwd[src].add(t)
    # pointer words in data segments
    ptrs = {}                                  # slot_va -> target_va
    for seg, dvm, dfo, dfs, _x in IC.segments(img.data, hdr):
        if "DATA" not in seg:
            continue
        for k in range(0, (dfs // 8) * 8, 8):
            w = struct.unpack("<Q", img.data[dfo + k:dfo + k + 8])[0]
            tva = decode_ptr(img, w)
            if tva is not None:
                ptrs[dvm + k] = tva
    return img, vm, fo, blob, entries, fwd, ptrs


def pattern_fns(img, vm, blob, entries):
    import bisect as _b
    ins = list(MD.disasm(blob, vm))
    ents = [i.address for i in ins if i.mnemonic == "pacibsp"]
    def fn_of(a):
        i = _b.bisect_right(ents, a) - 1
        return ents[i] if i >= 0 else None
    out = {}
    for t in ins:
        o = t.op_str
        if ("#0xb40" in o) or ("#0x204" in o) or (t.mnemonic == "lsl" and o.endswith("#9")):
            f = fn_of(t.address)
            if f:
                out.setdefault(f, 0)
                out[f] += 1
    return out


def build_ffwd(fwd, entries, ptrs, blob, vm):
    import bisect as _b
    def fn_of(a):
        i = _b.bisect_right(entries, a) - 1
        return entries[i] if i >= 0 else None
    ffwd = collections.defaultdict(set)
    for src, ts in fwd.items():
        f = fn_of(src)
        if f is not None:
            for t in ts:
                tf = fn_of(t) or t
                if tf != f:
                    ffwd[f].add(tf)
    # dispatch edges: adrp/adrp+add table bases, direct ldr [base,#off] and
    # INDEXED ldr [base, idx, lsl #k] (the IOExternalMethodDispatch lookup idiom)
    def adrp_page(w, va):
        if (w & 0x9F000000) != 0x90000000:
            return None
        rd = w & 0x1f
        immlo = (w >> 29) & 3
        immhi = (w >> 5) & 0x7ffff
        imm = (immhi << 2) | immlo
        if imm & (1 << 20):
            imm -= 1 << 21
        return rd, (va & ~0xfff) + (imm << 12)

    # group pointer words into contiguous table runs (entries of 8 or 16 bytes)
    slots = sorted(ptrs.keys())
    runs = []
    cur = [slots[0]] if slots else []
    for a, b in zip(slots, slots[1:]):
        if b - a <= 0x10:
            cur.append(b)
        else:
            runs.append(cur)
            cur = [b]
    if cur:
        runs.append(cur)
    run_of = {}
    for r in runs:
        for a in r:
            run_of[a] = r

    def norm(r):
        r = r.strip()
        return "x" + r[1:] if r.startswith("w") and r[1:].isdigit() else r

    for f in list(ffwd.keys()):
        if f not in entries:
            continue
        i = entries.index(f)
        end = entries[i + 1] if i + 1 < len(entries) else f + 0x400
        ins = list(MD.disasm(blob[f - vm:end - vm], f))
        expr = {}
        for t in ins:
            parts = [norm(x) for x in t.op_str.split(",")]
            d = parts[0] if parts else ""
            if t.mnemonic == "adrp":
                w = struct.unpack("<I", blob[t.address - vm:t.address - vm + 4])[0]
                r = adrp_page(w, t.address)
                if r:
                    expr[r[0]] = r[1]
            elif t.mnemonic == "add" and len(parts) == 3 and parts[2].startswith("#"):
                try:
                    imm = int(parts[2][1:], 0)
                except ValueError:
                    continue
                if parts[1] in expr:
                    expr[d] = expr[parts[1]] + imm
                else:
                    expr.pop(d, None)
            elif t.mnemonic == "ldr" and "[" in t.op_str:
                mem = [norm(x) for x in t.op_str[t.op_str.find("[") + 1:t.op_str.find("]")].split(",")]
                b = mem[0]
                if b in expr:
                    if len(mem) > 1 and mem[1].strip().startswith("#"):
                        try:
                            off = int(mem[1].strip()[1:], 0)
                        except ValueError:
                            off = 0
                        slot = expr[b] + off
                        if slot in ptrs:
                            ffwd[f].add(ptrs[slot])
                    elif len(mem) > 1:                      # INDEXED: base + runtime index
                        r = run_of.get(expr[b])
                        if r:
                            for a in r:
                                ffwd[f].add(ptrs[a])
                if d in expr:
                    expr.pop(d, None)
            elif t.mnemonic in ("bl", "blr", "blraa", "br", "braa", "ret"):
                expr.clear()
            elif d and d in expr:
                expr.pop(d, None)
    return ffwd


def main():
    if "--uc" in sys.argv:
        sys.argv.remove("--uc")
        img, vm, fo, blob, entries, fwd, ptrs = build()
        ffwd = build_ffwd(fwd, entries, ptrs, blob, vm)
        pf = pattern_fns(img, vm, blob, entries)
        print("pattern functions: %d" % len(pf))
        uc_targets = {t for slot, t in ptrs.items() if UC_VTABLE <= slot < UC_VTABLE_END}
        print("UC vtable own methods (pointer-word targets): %d" % len(uc_targets))
        import bisect as _b2
        def fn_of2(a):
            i = _b2.bisect_right(entries, a) - 1
            return entries[i] if i >= 0 else None
        seeds = {fn_of2(t) or t for t in uc_targets}
        seen, stack = set(), list(seeds)
        while stack:
            x = stack.pop()
            if x in seen:
                continue
            seen.add(x)
            for t in ffwd.get(x, ()):
                if t not in seen:
                    stack.append(t)
        inter = sorted(set(pf) & seen)
        print("forward closure from UC methods: %d functions" % len(seen))
        print("INTERSECTION with pattern functions: %d" % len(inter))
        for f in inter:
            print("   fn 0x%x  pattern sites=%d" % (f, pf[f]))
        return 0
    targets = [int(a, 0) for a in sys.argv[1:]] or [0xfffffff008972c58]
    img, vm, fo, blob, entries, fwd, ptrs = build()
    print("entries=%d  bl/b sources=%d  pointer words=%d" % (len(entries), len(fwd), len(ptrs)))

    def fn_of(a):
        i = bisect.bisect_right(entries, a) - 1
        return entries[i] if i >= 0 else None

    ffwd = build_ffwd(fwd, entries, ptrs, blob, vm)
    # adrp+ldr slot loads: caller side of the indirect dispatch
    # (function F loads a __DATA pointer word and calls it -> F -> target edge)
    def adrp_page(w, va):
        if (w & 0x9F000000) != 0x90000000:
            return None
        rd = w & 0x1f
        immlo = (w >> 29) & 3
        immhi = (w >> 5) & 0x7ffff
        imm = (immhi << 2) | immlo
        if imm & (1 << 20):
            imm -= 1 << 21
        return rd, (va & ~0xfff) + (imm << 12)

    dis = {}
    for f in list(ffwd.keys()) + [t for ts in ffwd.values() for t in ts]:
        if f in dis:
            continue
        i = entries.index(f) if f in entries else None
        if i is None:
            continue
        end = entries[i + 1] if i + 1 < len(entries) else f + 0x400
        code = blob[f - vm:end - vm]
        dis[f] = list(MD.disasm(code, f))
    for f, ins in dis.items():
        for k, t in enumerate(ins):
            r = adrp_page(struct.unpack("<I", blob[t.address - vm:t.address - vm + 4])[0], t.address) if t.mnemonic == "adrp" else None
            if not r:
                continue
            for j in range(k + 1, min(k + 8, len(ins))):
                x = ins[j]
                if x.mnemonic == "ldr" and "[" in x.op_str and x.op_str.split(",")[0].strip().lstrip("x") == "":
                    pass
                if x.mnemonic == "ldr" and "[" in x.op_str:
                    mem = x.op_str[x.op_str.find("[") + 1:x.op_str.find("]")].split(",")
                    b = mem[0].strip()
                    off = int(mem[1].strip()[1:], 0) if len(mem) > 1 and mem[1].strip().startswith("#") else 0
                    if b == "x%d" % r[0] and (r[1] + off) in ptrs:
                        ffwd[f].add(ptrs[r[1] + off])
                    break
    # reverse graph
    rev = collections.defaultdict(set)
    for f, ts in ffwd.items():
        for t in ts:
            rev[t].add(f)

    for tgt in targets:
        import bisect as _b3
        def fn_of3(a):
            i = _b3.bisect_right(entries, a) - 1
            return entries[i] if i >= 0 else None
        t0 = fn_of3(tgt) or tgt
        seen, stack = {t0}, [t0]
        chain = []
        while stack:
            x = stack.pop()
            for p in rev.get(x, ()):
                if p not in seen:
                    seen.add(p)
                    stack.append(p)
        print("   caller chain (fn -> callers):")
        for f in sorted(seen):
            print("     0x%x  <- %s" % (f, sorted(hex(p) for p in rev.get(f, ()))))
        # entry points: functions in `seen` that are pointer targets, OR any ptr word
        # pointing INTO a seen function's range
        entries_hit = []
        for slot, tva in ptrs.items():
            f = fn_of(tva)
            if f in seen or tva in seen:
                inuc = UC_VTABLE <= slot < UC_VTABLE_END
                entries_hit.append((slot, tva, f, inuc))
        print("\n== reverse reachability from 0x%x: %d functions" % (tgt, len(seen)))
        uc = [e for e in entries_hit if e[3]]
        print("   pointer-word entry points into the reached set: %d  (inside H11ANEInUserClient vtable: %d)"
              % (len(entries_hit), len(uc)))
        for slot, tva, f, inuc in entries_hit[:40]:
            mark = "  <== UC-VTABLE" if inuc else ""
            print("     slot 0x%x -> 0x%x (fn 0x%x)%s" % (slot, tva, f or 0, mark))
        # also: which user-client own methods reach the target?
        uc_slots = {14, 86, 87, 172, 173, 178, 186, 190, 191, 203, 209, 210, 216, 223, 0, 1, 7}
        vt = {}
        for slot, tva, f, inuc in entries_hit:
            if inuc:
                vt[(slot - UC_VTABLE) // 8] = tva
        print("   UC vtable slots reaching the target:", sorted(vt.keys()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
