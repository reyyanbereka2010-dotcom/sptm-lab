#!/usr/bin/env python3
"""T-ACCEL-TABLE: audit the 12 IOSurfaceAcceleratorClient selectors.

Builds the direct-call closure (bl within the kext __text) rooted at the 12
handler addresses decoded from the stride-0x30 selector map at
`0xfffffff007e42e70`, then reports every register-indexed store
(`[xBase, xIdx(, lsl #n)]`) and every direct call out of the closure that leaves
the kext. The purpose is the one decisive question of G11:

  in the 12 selectors' callee closure, is there a store indexed/lengthed by
  structureInput without a dominating bound?

Every `bl`/`b` target outside the kext __text is also resolved: targets in the
kext `__auth_stubs` are decoded to their `__auth_got` slot and the slot's
chained-fixup word is decoded (`target = BASE + (low 32 bits)`; the image's
single LC_DYLD_CHAINED_FIXUPS blob has imports_count=0, so every word is a
rebase/auth-rebase, never a bind) and named.  Other out-of-kext targets are
named from the symbol table directly.

NOTE: capstone reports `adrp` immediates and some branch targets with
sign-extension artifacts; all instruction immediates used as addresses are
masked with `& 0xFFFFFFFFFFFFFFFF` before use.

Usage:
  accel_table_audit.py <kernel.decompressed> [--kext NAME] [--maxfn N]
"""
import argparse
import bisect
import json
import os
import re
import struct
import sys

import capstone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

from funcstarts import decode as decode_funcstarts           # noqa: E402
from kext_func_diff import get_section, kext_sections        # noqa: E402

BASE = 0xfffffff007004000
TABLE = 0xfffffff007e42e70
NENTRY = 12
STRIDE = 0x30

STORES = {"str", "strb", "strh", "stur", "sturb", "sturh", "stp", "stgp"}


def handlers(d, syms):
    out = []
    for i in range(NENTRY):
        w = struct.unpack_from("<Q", d, TABLE + i * STRIDE + 8 - BASE)[0]
        fn = BASE + (w & 0xFFFFFFFF)
        out.append((i, fn, syms.get(fn, "")))
    return out


def image_v2f(d):
    """Full-image VA -> file offset map from the top-level Mach-O segments."""
    ncmds = struct.unpack_from("<I", d, 16)[0]
    off = 32
    segs = []
    for _ in range(ncmds):
        cmd, size = struct.unpack_from("<II", d, off)
        if cmd == 0x19:
            va, vs, fo, fs = struct.unpack_from("<QQQQ", d, off + 24)
            segs.append((va, vs, fo, fs))
        off += size

    def v2f(va):
        for va0, vs, fo, fs in segs:
            if fs > 0 and va0 <= va < va0 + fs:
                return fo + (va - va0)
        return None

    return v2f


def stub_slot(md, d, v2f, stub):
    """Decode an arm64e `__auth_stubs` entry to its GOT slot VA.

    The idiom is `adrp x17, page ; add x17, x17, #off ; ldr x16, [x17] ;
    braa x16, x17` (or an `ldr` form).  Returns the slot VA, or None.
    """
    fo = v2f(stub)
    if fo is None:
        return None
    page = None
    for i in md.disasm(d[fo:fo + 16], stub):
        if i.mnemonic == "adrp":
            page = i.operands[1].imm & 0xFFFFFFFFFFFFFFFF
        elif page is not None and i.mnemonic == "add":
            return page + (i.operands[2].imm & 0xFFFFFFFFFFFFFFFF)
        elif page is not None and i.mnemonic == "ldr":
            return page + (i.operands[1].mem.disp & 0xFFFFFFFFFFFFFFFF)
    return None


def resolve_import(md, d, v2f, stub, syms):
    """Resolve a stub to (slot, word, target_va).  imports_count==0 means every
    GOT word is a rebase: target = BASE + (word & 0xFFFFFFFF)."""
    slot = stub_slot(md, d, v2f, stub)
    if slot is None:
        return None
    fo = v2f(slot)
    if fo is None:
        return None
    w = struct.unpack_from("<Q", d, fo)[0]
    return slot, w, BASE + (w & 0xFFFFFFFF)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("kernel")
    ap.add_argument("--kext", default="com.apple.driver.AppleM2ScalerCSCDriver")
    ap.add_argument("--symbols", default=None,
                    help="symbol JSON (addr -> name); default: auto-discover "
                         "<kernel>.symbols.plus.json next to the real file")
    ap.add_argument("--json", default=None)
    a = ap.parse_args()

    d = open(a.kernel, "rb").read()
    syms = {}
    cands = [a.symbols] if a.symbols else []
    for k in (a.kernel, os.path.realpath(a.kernel)):
        cands.append(k + ".symbols.plus.json")
    for p in cands:
        if p and os.path.exists(p):
            syms = {int(k): v for k, v in json.load(open(p)).items()}
            break

    nm, kbase, starts = decode_funcstarts(d, a.kext)
    S = sorted(set(starts))
    _n, sections, _r = kext_sections(d, a.kext)
    taddr, text = get_section(d, sections, "__TEXT_EXEC", "__text")
    tend = taddr + len(text)

    md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
    md.detail = True

    # map fn start -> index; find end of a fn as next start
    def fn_end(va):
        i = bisect.bisect_right(S, va)
        return S[i] if i < len(S) else tend

    # cached disassembly per fn
    cache = {}

    def insns_of(va):
        if va in cache:
            return cache[va]
        end = fn_end(va)
        code = d[va - BASE:end - BASE]
        try:
            ins = list(md.disasm(code, va))
        except Exception:
            ins = []
        cache[va] = ins
        return ins

    roots = handlers(d, syms)
    hs = {fn for _i, fn, _n in roots}

    # BFS over direct bl/b targets inside the kext
    seen = set(hs)
    frontier = list(hs)
    calls_out = {}
    while frontier:
        nxt = []
        for fn in frontier:
            for ins in insns_of(fn):
                if ins.mnemonic in ("bl", "b"):
                    t = ins.operands[0]
                    if t.type == capstone.arm64.ARM64_OP_IMM:
                        tv = t.imm & 0xFFFFFFFFFFFFFFFF
                        if taddr <= tv < tend:
                            if tv not in seen:
                                seen.add(tv)
                                nxt.append(tv)
                        else:
                            calls_out.setdefault(fn, []).append((ins.address, tv))
        frontier = nxt

    # indexed stores inside the closure
    pat = re.compile(r"^\[x\d+, x\d+(, lsl #\d+)?\]")
    idx_stores = []
    all_stores = 0
    for fn in sorted(seen):
        for ins in insns_of(fn):
            if ins.mnemonic in STORES:
                all_stores += 1
                inner = ins.op_str[ins.op_str.find("[") + 1:ins.op_str.find("]")]
                parts = [p.strip() for p in inner.split(",")]
                if len(parts) >= 2 and parts[1].startswith("x"):
                    idx_stores.append((ins.address, fn, ins.mnemonic, ins.op_str))

    # resolve every out-of-kext call target: auth-stub -> auth_got -> rebase
    v2f = image_v2f(d)
    stub_ranges = [(sa, sa + ss) for seg, sn, sa, ss, _fo in sections
                   if sn == "__auth_stubs" and ss]

    sym_addrs = sorted(syms)

    def near_name(va):
        i = bisect.bisect_right(sym_addrs, va) - 1
        if i < 0:
            return ""
        return f"{syms[sym_addrs[i]]}+0x{va - sym_addrs[i]:x}"

    def in_stub(va):
        return any(lo <= va < hi for lo, hi in stub_ranges)

    imports = {}

    def resolve(tv):
        if tv in imports:
            return imports[tv]
        if in_stub(tv):
            r = resolve_import(md, d, v2f, tv, syms)
            if r is not None:
                slot, w, tgt = r
                imports[tv] = {"kind": "auth_stub", "slot": hx(slot),
                               "word": hx(w), "target": hx(tgt),
                               "name": syms.get(tgt, ""),
                               "near": near_name(tgt)}
                return imports[tv]
            imports[tv] = {"kind": "auth_stub", "target": hx(tv), "name": "",
                           "near": near_name(tv)}
            return imports[tv]
        imports[tv] = {"kind": "direct", "target": hx(tv),
                       "name": syms.get(tv, ""), "near": near_name(tv)}
        return imports[tv]

    for fn, v in calls_out.items():
        for _at, tv in v:
            resolve(tv)

    print(f"kext            : {a.kext}")
    print(f"kext __text     : {taddr:#x}..{tend:#x}")
    print(f"roots (handlers): {len(hs)}")
    print(f"closure (direct): {len(seen)} functions")
    print(f"stores in closure: {all_stores}")
    print(f"register-indexed stores in closure: {len(idx_stores)}")
    print()
    print("=== register-indexed stores ===")
    for addr, fn, m, o in sorted(idx_stores):
        nmf = syms.get(fn, "")
        print(f"  {addr:#x} fn={fn:#x} {m} {o}   {nmf}")
    print()
    print("=== calls leaving the kext (name/address) ===")
    for fn in sorted(calls_out):
        print(f"  from {fn:#x} {syms.get(fn,'')}")
        for addr, tv in calls_out[fn]:
            imp = imports.get(tv, {})
            extra = ""
            if imp.get("kind") == "auth_stub" and imp.get("slot"):
                extra = (f"  [slot {imp['slot']} word {imp['word']}"
                         f" -> {imp['target']} {imp['name']}]")
            print(f"     {addr:#x} -> {tv:#x} {syms.get(tv,'')}{extra}")

    print()
    print("=== resolved out-of-kext imports ===")
    for tv in sorted(imports):
        imp = imports[tv]
        if imp.get("kind") == "auth_stub" and imp.get("slot"):
            nmv = imp["name"] or imp["near"]
            print(f"  {tv:#x} -> {imp['target']}  {nmv}")

    if a.json:
        json.dump({
            "roots": [{"idx": i, "fn": hx(f), "name": n} for i, f, n in roots],
            "closure_n": len(seen),
            "all_stores": all_stores,
            "indexed_stores": [
                {"addr": hx(a_), "fn": hx(f), "mnem": m, "op": o,
                 "name": syms.get(f, "")} for a_, f, m, o in idx_stores],
            "calls_out": {hx(f): [{"at": hx(at), "to": hx(to), "name": syms.get(to, "")}
                                  for at, to in v] for f, v in calls_out.items()},
            "imports": {hx(tv): imp for tv, imp in imports.items()},
        }, open(a.json, "w"), indent=1)
    return 0


def hx(v):
    return f"0x{v:x}"


if __name__ == "__main__":
    sys.exit(main())
