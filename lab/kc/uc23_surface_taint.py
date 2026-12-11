#!/usr/bin/env python3
"""Trace caller-controlled data from an IOExternalMethodDispatch2022 args struct
into memory operations inside each IOSurfaceRootUserClient selector handler.

[INPUT]: flat kernelcache.release.iPhone17,5; kext_callers/kext_regions; capstone.
[OUTPUT]: per selector, the handler's helper and every memory op whose length,
          index, or destination derives from structureInput (args+0x30) or a
          scalarInput value (args+0x20). Flags stores/copies whose destination
          is a value read out of caller data (arbitrary-address write shape).
[POS]: host-side static analysis; no device interaction. Complements uc23_table
       (dispatch bounds) and uc23_copyscan (generic copy walker).

Usage: uc23_surface_taint.py [<table_va_hex>] [<max_entries>]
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
md.skipdata = True

MEMCPY = 0xFFFF_FFF0_0A65_8AF0

# arg-struct field names (empirical 2022 layout)
A = {
    0x10: "outObj", 0x20: "scalarIn", 0x28: "scalarInCnt",
    0x30: "structIn", 0x38: "inSize", 0x40: "structInDesc",
    0x48: "scalarOut", 0x50: "scalarOutCnt", 0x58: "structOut",
    0x60: "outSize", 0x68: "structOutDesc", 0x70: "varOut",
    0x78: "varOutPtr",
}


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


def u32(o):
    return struct.unpack_from("<I", data, o)[0]


def u64(o):
    return struct.unpack_from("<Q", data, o)[0]


def extent(va, cap=0x800):
    """Bytes from va to the next pacibsp prologue."""
    fo = foff(va)
    if fo is None:
        return None, 0
    end = fo + cap
    for o in range(fo + 8, min(end, len(data) - 4), 4):
        if u32(o) == 0xD503237F:
            return fo, o - fo
    return fo, end - fo


def reg(i, op):
    return md.reg_name(op.reg)


def step(prov, i):
    """Advance provenance for one instruction. Returns list of events."""
    ev = []
    m = i.mnemonic
    ops = i.operands
    if m in ("ldp",) and len(ops) >= 3 and ops[0].type == ARM64_OP_REG and \
            ops[1].type == ARM64_OP_REG and ops[2].type == ARM64_OP_MEM:
        base = md.reg_name(ops[2].mem.base) if ops[2].mem.base else None
        disp = ops[2].mem.disp
        for k, o in enumerate((ops[0], ops[1])):
            d = reg(i, o)
            dsp = disp + k * 8
            if base is None:
                prov[d] = f"abs[{dsp:#x}]"
                continue
            b = prov.get(base, base)
            if b == "args" and dsp in A:
                prov[d] = A[dsp]
            elif b == "scalarIn":
                prov[d] = f"SC[{dsp:#x}]"
                ev.append(("VAL", i.address, f"{d}=scalarIn[{dsp:#x}]"))
            elif b == "structIn":
                prov[d] = f"IN[{dsp:#x}]"
                ev.append(("VAL", i.address, f"{d}=structIn[{dsp:#x}]"))
            else:
                prov[d] = f"{b}[{dsp:#x}]"
        return ev
    if m in ("ldr", "ldrh", "ldrb", "ldur", "ldursh", "ldurh", "ldurb",
             "ldrsw", "ldursw", "ldar", "ldxr") and len(ops) >= 2 and \
            ops[0].type == ARM64_OP_REG and ops[1].type == ARM64_OP_MEM:
        base = md.reg_name(ops[1].mem.base) if ops[1].mem.base else None
        disp = ops[1].mem.disp
        dst = reg(i, ops[0])
        if base is None:                       # absolute address load
            prov[dst] = f"abs[{disp:#x}]"
            return ev
        b = prov.get(base, base)
        if b == "args" and disp in A:
            tag = A[disp]
            prov[dst] = tag
            if tag == "scalarIn":
                ev.append(("PTR", i.address, f"{dst}=scalarIn ptr"))
        elif b == "scalarIn":
            prov[dst] = f"SC[{disp:#x}]"       # a caller u64 value
            ev.append(("VAL", i.address, f"{dst}=scalarIn[{disp:#x}]"))
        elif b == "structIn":
            prov[dst] = f"IN[{disp:#x}]"       # caller-supplied bytes
            ev.append(("VAL", i.address, f"{dst}=structIn[{disp:#x}]"))
        elif b == "structOut":
            prov[dst] = f"OUT[{disp:#x}]"
        elif b == "structInDesc":
            prov[dst] = f"DESC[{disp:#x}]"
        else:
            prov[dst] = f"{b}[{disp:#x}]"
        return ev
    if m in ("str", "strb", "strh", "stur", "sturb", "sturh", "stp", "stnp",
             "stlr", "stxr"):
        for op in ops:
            if op.type != ARM64_OP_MEM:
                continue
            base = md.reg_name(op.mem.base) if op.mem.base else None
            idx = md.reg_name(op.mem.index) if op.mem.index else None
            bp = prov.get(base, base)
            ip = prov.get(idx, idx) if idx else ""
            danger = any(t in str(bp) for t in ("IN[", "SC[", "abs[", "DESC["))
            danger = danger or any(t in str(ip) for t in ("IN[", "SC[", "abs["))
            if danger:
                ev.append(("WRITE-IN", i.address,
                           f"{m} [{base}{(','+idx) if idx else ''}] "
                           f"base={bp} idx={ip} :: {i.op_str}"))
        return ev
    if m in ("mov", "movz", "movk", "orr", "csel", "cset", "csinc") and \
            len(ops) == 2 and ops[0].type == ARM64_OP_REG and \
            ops[1].type == ARM64_OP_REG:
        prov[reg(i, ops[0])] = prov.get(reg(i, ops[1]), reg(i, ops[1]))
        return ev
    if m in ("add", "adds", "sub", "subs", "and", "ands") and len(ops) == 3 and \
            ops[0].type == ARM64_OP_REG and ops[1].type == ARM64_OP_REG:
        dst = reg(i, ops[0])
        src = prov.get(reg(i, ops[1]), reg(i, ops[1]))
        if ops[2].type == ARM64_OP_IMM:
            prov[dst] = f"({src}+{ops[2].imm:#x})" if m != "sub" else \
                        f"({src}-{ops[2].imm:#x})"
        elif ops[2].type == ARM64_OP_REG:
            o = prov.get(reg(i, ops[2]), reg(i, ops[2]))
            prov[dst] = f"({src}+{o})"
        return ev
    if m in ("lsl", "lsr", "asr", "uxtw", "sxtw", "uxtb", "sxtb", "uxth",
             "sxth", "ubfx", "sbfx", "bfxil") and len(ops) >= 2 and \
            ops[0].type == ARM64_OP_REG and ops[1].type == ARM64_OP_REG:
        dst = reg(i, ops[0])
        src = prov.get(reg(i, ops[1]), reg(i, ops[1]))
        prov[dst] = f"{src}<{m}>"
        return ev
    return ev


def init_from_stub(sfo, sn):
    """Symbolically run a stub to its tail branch; return (target, prov)."""
    prov = {"x0": "this", "x1": "u", "x2": "args"}
    ins = list(md.disasm(data[sfo:sfo + sn], sfo and (KB + (sfo - 0)) or 0))
    # we need VAs, so redo with va
    return prov


def analyze(sel, fn):
    print(f"--- sel {sel} handler 0x{fn:x} ({nm(fn)})")
    hfo, hn = extent(fn, cap=0x600)
    prov = {"x0": "this", "x1": "?", "x2": "args"}
    events = []
    tail = None
    for i in md.disasm(data[hfo:hfo + hn], fn):
        if i.id == 0:
            continue
        if i.mnemonic in ("b", "bl") and i.operands and \
                i.operands[0].type == ARM64_OP_IMM:
            t = i.operands[0].imm & 0xFFFFFFFFFFFFFFFF
            if i.mnemonic == "b":
                tail = (t, dict(prov))
                break
            else:
                events.append(("CALL", i.address,
                               f"bl 0x{t:x} x0={prov.get('x0')} "
                               f"x1={prov.get('x1')} x2={prov.get('x2')} "
                               f"x3={prov.get('x3')} x4={prov.get('x4')}"))
                for r in ("x0", "x1", "x2", "x3", "x4", "x5", "x6", "x7"):
                    prov.pop(r, None)
                continue
        if i.mnemonic in ("blr", "blraa", "braa"):
            events.append(("INDIRECT", i.address, i.op_str))
            for r in ("x0", "x1", "x2", "x3", "x4", "x5", "x6", "x7"):
                prov.pop(r, None)
            continue
        events += step(prov, i)
    for e in events:
        print(f"    {e[0]:9s} @0x{e[1]:x}  {e[2]}")
    if tail is None:
        return
    t, prov = tail
    print(f"    tail -> 0x{t:x} ({nm(t)}) args: " +
          " ".join(f"{k}={v}" for k, v in prov.items()
                   if k in ("x0", "x1", "x2", "x3", "x4", "x5", "x6", "x7")))
    tfo, tn = extent(t, cap=0x800)
    if tfo is None:
        return
    tev = []
    for i in md.disasm(data[tfo:tfo + tn], t):
        if i.id == 0:
            continue
        if i.mnemonic in ("bl", "blraa", "blr") and i.operands and \
                i.operands[0].type == ARM64_OP_IMM:
            tgt = i.operands[0].imm & 0xFFFFFFFFFFFFFFFF
            if tgt == MEMCPY:
                tev.append(("MEMCPY", i.address,
                            f"dst={prov.get('x0')} src={prov.get('x1')} "
                            f"len={prov.get('x2')}"))
            for r in ("x0", "x1", "x2", "x3", "x4", "x5", "x6", "x7"):
                prov.pop(r, None)
            continue
        if i.mnemonic in ("blr", "blraa"):
            tev.append(("INDIRECT", i.address, i.op_str))
            for r in ("x0", "x1", "x2", "x3", "x4", "x5", "x6", "x7"):
                prov.pop(r, None)
            continue
        tev += step(prov, i)
    for e in tev:
        print(f"    [H] {e[0]:9s} @0x{e[1]:x}  {e[2]}")


def main():
    table = 0xFFFF_FFF0_0818_24B8
    if len(sys.argv) > 1:
        table = int(sys.argv[1], 16)
    mx = int(sys.argv[2]) if len(sys.argv) > 2 else 64
    fo = foff(table)
    for i in range(mx):
        e = fo + i * 0x28
        t = u64(e) & 0xFFFFFFFF
        if foff(KB + t) is None:
            break
        si, sin, so, sout = u32(e + 8), u32(e + 12), u32(e + 16), u32(e + 20)
        print(f"\n===== sel {i} sIn={si} stIn={sin:#x} sOut={so} "
              f"stOut={sout:#x}")
        analyze(i, KB + t)


if __name__ == "__main__":
    main()
