#!/usr/bin/env python3
"""Scan an external-method handler on 23E254 for copies and indexed stores whose
length/index derives from caller-controlled structure input.

[INPUT]: flat kernelcache.release.iPhone17,5; kext_regions/va_of; capstone;
         exact function bounds from funcattr (LC_FUNCTION_STARTS).
[OUTPUT]: for a handler VA, the disassembly window with, for each `bl` to a
          copy-like helper, the provenance of x0/x1/x2; plus every store whose
          base is `reg + f(input)`.
[POS]: host-side static analysis; no device interaction. The scanned extent is
       the EXACT function (func_extent -> funcattr), not the span to the next
       `pacibsp` word, which under- or over-covered a `bti c`-framed function.

Usage: uc23_copyscan.py <handler_va_hex> [<span_hex>]
       uc23_copyscan.py --table <table_va_hex>   (scan every selector handler)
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
import funcattr  # noqa: E402  (exact function bounds; see func_extent)

KB = 0xFFFF_FFF0_0700_4000
KC = os.path.join(ROOT, "lab", "kc", "23E254", "23E254__iPhone17,5",
                  "kernelcache.release.iPhone17,5")
data = open(KC, "rb").read()
_FA = funcattr.FuncAttr(data=data)
regions = kext_regions(data)
md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)
md.detail = True
md.skipdata = True

KNOWN_MOVE = {0xFFFF_FFF0_0A65_8AF0, 0xFFFF_FFF0_0A65_8AE0}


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
    return "?"


def fixup(word):
    return KB + (word & 0xFFFFFFFF)


def rn(op):
    return md.reg_name(op.reg)


def regof(md, i, op):
    return i.reg_name(op.reg)


_CACHE = {}


def copy_kind(va):
    """Classify a callee: does it look like a bulk copy/set helper?"""
    if va in KNOWN_MOVE:
        return "memmove"
    if va in _CACHE:
        return _CACHE[va]
    fo = foff(va)
    if fo is None:
        _CACHE[va] = None
        return None
    body = data[fo:fo + 0x500]
    ins = list(md.disasm(body, va))
    mn = [i.mnemonic for i in ins]
    has_loop = any(m in ("subs", "b.ne", "b.hi", "b.lo", "b.hs", "b.ls", "cbnz",
                         "cbz") for m in mn)
    has_ldrb = "ldrb" in mn
    has_strb = "strb" in mn
    has_ldp = "ldp" in mn and "stp" in mn
    has_ret = any(m in ("ret", "retab") for m in mn)
    # copy loop heuristics
    kind = None
    if has_ret and has_loop and has_ldrb and has_strb:
        kind = "copy[byte]"
    elif has_ret and has_loop and has_ldp and not any(
            m in ("bl", "blr", "blraa", "braa") for m in mn):
        kind = "copy[stp]"
    elif has_ret and has_loop and "strb" in mn and "ldrb" not in mn:
        kind = "set"
    _CACHE[va] = kind
    return kind


def track_insn(i, prov):
    """Update a symbolic provenance map. prov[regname] = symbolic string."""
    ops = i.operands
    m = i.mnemonic
    if m in ("ldr", "ldrh", "ldrb", "ldur", "ldursh", "ldurh", "ldurb"):
        if len(ops) >= 2 and ops[0].type == ARM64_OP_REG and \
                ops[1].type == ARM64_OP_MEM:
            base = md.reg_name(ops[1].mem.base) if ops[1].mem.base else None
            disp = ops[1].mem.disp
            dst = md.reg_name(ops[0].reg)
            if base and base in prov:
                prov[dst] = f"{prov[base]}[{disp:#x}]"
            elif base == "x2":   # args
                prov[dst] = f"args[{disp:#x}]"
            elif base and base.startswith("x"):
                prov[dst] = f"{base}[{disp:#x}]"
        return
    if m in ("str", "strh", "strb", "stur", "sturh", "sturb", "stp", "stnp"):
        return  # stores handled by caller
    if m in ("mov", "movz", "movk"):
        if len(ops) == 2 and ops[0].type == ARM64_OP_REG and \
                ops[1].type == ARM64_OP_REG:
            src = md.reg_name(ops[1].reg)
            dst = md.reg_name(ops[0].reg)
            if src in prov:
                prov[dst] = prov[src]
        return
    if m in ("add", "adds", "sub", "subs"):
        if len(ops) == 3 and ops[0].type == ARM64_OP_REG and \
                ops[1].type == ARM64_OP_REG:
            src = md.reg_name(ops[1].reg)
            dst = md.reg_name(ops[0].reg)
            if ops[2].type == ARM64_OP_IMM:
                if src in prov:
                    prov[dst] = f"{prov[src]}+{ops[2].imm:#x}"
                elif src == "x2":
                    prov[dst] = f"args+{ops[2].imm:#x}"
            elif ops[2].type == ARM64_OP_REG:
                idx = md.reg_name(ops[2].reg)
                if src in prov or idx in prov or src == "x2":
                    prov[dst] = (f"({prov.get(src, src)} + "
                                 f"{prov.get(idx, idx)})")
        return
    if m in ("lsl", "lsr", "asr", "uxtw", "sxtw", "uxtb", "sxtb", "sxth", "uxth"):
        if len(ops) >= 2 and ops[0].type == ARM64_OP_REG and \
                ops[1].type == ARM64_OP_REG:
            src = md.reg_name(ops[1].reg)
            dst = md.reg_name(ops[0].reg)
            if src in prov:
                suffix = ""
                if len(ops) == 3 and ops[2].type == ARM64_OP_IMM:
                    suffix = f"<{m}#{ops[2].imm}>"
                else:
                    suffix = f"<{m}>"
                prov[dst] = prov[src] + suffix
        return
    if m in ("and", "orr", "ubfx", "sbfx", "and"):
        if len(ops) == 3 and ops[0].type == ARM64_OP_REG and \
                ops[1].type == ARM64_OP_REG and ops[2].type == ARM64_OP_IMM:
            src = md.reg_name(ops[1].reg)
            dst = md.reg_name(ops[0].reg)
            if src in prov:
                prov[dst] = f"{prov[src]}&{ops[2].imm:#x}"
        return


def func_extent(va):
    """(file_offset, byte_length) of the function containing va.

    Bounds come from LC_FUNCTION_STARTS (funcattr.py). The old version ended the
    body at the next `pacibsp` word alone: it cut a `bti c`-framed function short
    at the *next* function's `pacibsp` prologue and, when the following function
    was itself `bti c`-framed, ran past the real end. The `pacibsp` scan is kept
    only for the case the decoder cannot place va.
    """
    entry, end, _kext = _FA.fn_bounds(va)
    fo = foff(entry) if entry is not None else foff(va)
    if fo is None:
        return None, 0
    if end is not None:
        efo = foff(end)
        if efo is not None and efo > fo:
            return fo, efo - fo
    end = fo + 0x6000
    for o in range(fo + 8, end, 4):
        if u32(o) == 0xD503237F:      # pacibsp
            end = o
            break
    return fo, end - fo


def scan_handler(va, span=None, verbose=False, follow=3):
    """Scan a handler (and any function it tail-calls via `b` outside its own
    extent) for copies to copy-like helpers and register-indexed stores.
    At entry x2 = args (2022 ABI), x0 = this."""
    fo, n = func_extent(va)
    if fo is None:
        print(f"  {va:#x}: not in image")
        return []
    prov = {"x2": "args", "x0": "this"}
    hits = []
    queue = [(va, fo, n, 0)]
    seen = set()
    while queue:
        cur, cfo, cn, depth = queue.pop(0)
        if cur in seen:
            continue
        seen.add(cur)
        ins = list(md.disasm(data[cfo:cfo + cn], cur))
        for i in ins:
            if i.id == 0:          # skipdata placeholder
                continue
            ops = i.operands
            m = i.mnemonic
            if verbose:
                print(f"    {i.address:016x}  {m:<8} {i.op_str}")
            if m in ("bl", "blr", "blraa") and ops and \
                    ops[0].type == ARM64_OP_IMM:
                tgt = ops[0].imm & 0xFFFFFFFFFFFFFFFF
                k = copy_kind(tgt)
                if k:
                    hits.append(("copy", i.address, k,
                                 prov.get("x0", "?"), prov.get("x1", "?"),
                                 prov.get("x2", "?"), f"0x{tgt:x}"))
            if m in ("str", "strb", "strh", "stur", "stp", "stnp"):
                for op in ops:
                    if op.type == ARM64_OP_MEM and op.mem.index:
                        base = md.reg_name(op.mem.base) if op.mem.base else None
                        idx = md.reg_name(op.mem.index)
                        b = prov.get(base, base)
                        x = prov.get(idx, idx)
                        if ("args[" in x or "args+" in x or "[" in x) and \
                                any(ch.isdigit() for ch in x):
                            hits.append(("store", i.address, m, b, x, "",
                                         i.op_str))
                            break
            if m == "b" and ops and ops[0].type == ARM64_OP_IMM:
                tgt = ops[0].imm & 0xFFFFFFFFFFFFFFFF
                if foff(tgt) is not None and not (cur <= tgt < cur + cn):
                    if depth < follow and nm(tgt).split("/")[0] == \
                            nm(cur).split("/")[0]:
                        tfo, tn = func_extent(tgt)
                        queue.append((tgt, tfo, tn, depth + 1))
            track_insn(i, prov)
    return hits


def decode_table(va, maxn=64):
    fo = foff(va)
    rows = []
    for i in range(maxn):
        e = fo + i * 0x28
        tfo = u64(e) & 0xFFFFFFFF
        if foff(KB + tfo) is None:
            break
        rows.append((i, KB + tfo))
    return rows


if __name__ == "__main__":
    if sys.argv[1] == "--table":
        tv = int(sys.argv[2], 16)
        rows = decode_table(tv)
        print(f"table 0x{tv:x}: {len(rows)} entries")
        for sel, fn in rows:
            h = scan_handler(fn)
            if h:
                print(f"sel {sel} fn 0x{fn:x} ({nm(fn)}):")
                for kind, addr, a, b, c, d, e in h:
                    print(f"   [{kind}] @0x{addr:x} {a} b={b} c={c} "
                          f"d={d} e={e}")
    else:
        va = int(sys.argv[1], 16)
        span = int(sys.argv[2], 16) if len(sys.argv) > 2 else 0x1400
        h = scan_handler(va, span, verbose=("-v" in sys.argv))
        print(f"handler 0x{va:x} ({nm(va)}): {len(h)} hit(s)")
        for kind, addr, a, b, c, d, e in h:
            print(f"   [{kind}] @0x{addr:x} a={a} b={b} c={c} d={d} e={e}")
