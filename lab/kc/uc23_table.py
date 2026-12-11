#!/usr/bin/env python3
"""Decode an IOExternalMethodDispatch2022 table on 23E254 and resolve the real
handler behind each per-selector thunk.

[INPUT]: flat kernelcache.release.iPhone17,5; kext_regions/va_of; capstone.
[OUTPUT]: per entry, structIn/structOut/scalar/async/entitlement and the thunk
          VA; resolves the thunk's tail `b`/`bl` to the real handler.
[POS]: host-side static analysis; no device interaction.

Usage: uc23_table.py <table_va_hex> [<max_entries>]
"""
import os
import struct
import sys

from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN
from capstone.arm64 import ARM64_OP_IMM, ARM64_OP_REG, ARM64_OP_MEM

HERE = os.path.dirname(os.path.abspath(__file__))
LAB = os.path.dirname(HERE)
ROOT = os.path.dirname(LAB)
sys.path.insert(0, LAB)
from kext_callers import kext_regions  # noqa: E402

KB = 0xFFFF_FFF0_0700_4000
KC = os.path.join(ROOT, "lab", "kc", "23E254", "23E254__iPhone17,5",
                  "kernelcache.release.iPhone17,5")
data = open(KC, "rb").read()
regions = kext_regions(data)
md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)
md.detail = True


def u32(o):
    return struct.unpack_from("<I", data, o)[0]


def u64(o):
    return struct.unpack_from("<Q", data, o)[0]


def foff(va):
    for f0, f1, v0, kn, sn in regions:
        if v0 <= va < v0 + (f1 - f0):
            return f0 + (va - v0)
    return None


def nm(va):
    for f0, f1, v0, kn, sn in regions:
        if v0 <= va < v0 + (f1 - f0):
            return f"{kn.split('.')[-1]}/{sn}+0x{va - v0:x}"
    return "?not-in-image"


def fixup(word):
    return KB + (word & 0xFFFFFFFF)


def text_hi_lo():
    # global text range
    lo = hi = None
    for f0, f1, v0, kn, sn in regions:
        if sn.endswith("__text"):
            lo = f0 if lo is None else min(lo, f0)
            hi = f1 if hi is None else max(hi, f1)
    return lo, hi


TLO, THI = text_hi_lo()


def is_text_fo(tfo):
    return TLO <= tfo < THI


def decode(table_va, maxn=64):
    fo = foff(table_va)
    print(f"table @ 0x{table_va:x} ({nm(table_va)})")
    rows = []
    for i in range(maxn):
        e = fo + i * 0x28
        tfo = u64(e) & 0xFFFFFFFF
        if not is_text_fo(tfo):
            break
        fn = KB + tfo
        si, sin, so, sout = u32(e + 8), u32(e + 12), u32(e + 16), u32(e + 20)
        asyn = u32(e + 24)
        ent = u64(e + 32)
        entva = fixup(ent) if ent else 0
        rows.append((i, fn, si, sin, so, sout, asyn, entva))
    print(f"  {len(rows)} entries")
    for (i, fn, si, sin, so, sout, asyn, entva) in rows:
        es = ""
        if entva:
            ef = foff(entva)
            if ef:
                end = data.find(b"\x00", ef, ef + 96)
                es = data[ef:end].decode("utf8", "replace")
        print(f"  sel {i:2d} fn 0x{fn:x} sIn={si} stIn=0x{sin:x} "
              f"sOut={so} stOut=0x{sout:x} async={asyn} ent={es!r}")
    # thunk resolution
    print("  -- thunk tails --")
    for (i, fn, *_r) in rows:
        tfo = foff(fn)
        tgt = None
        regs = {}
        for x in md.disasm(data[tfo:tfo + 0x60], fn):
            if x.mnemonic in ("b", "bl") and x.operands and \
                    x.operands[0].type == ARM64_OP_IMM:
                tgt = x.operands[0].imm
                break
            if x.mnemonic in ("br", "ret"):
                break
        if tgt:
            print(f"  sel {i:2d} thunk 0x{fn:x} -> handler 0x{tgt:x}  ({nm(tgt)})")
        else:
            print(f"  sel {i:2d} thunk 0x{fn:x} -> (no tail branch found)")
    return rows


if __name__ == "__main__":
    tv = int(sys.argv[1], 16)
    mx = int(sys.argv[2]) if len(sys.argv) > 2 else 64
    decode(tv, mx)
