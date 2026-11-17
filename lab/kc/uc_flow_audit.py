#!/usr/bin/env python3
"""Interprocedural buffer-size audit for an app-reachable user-client table.

`uc_size_audit.py` checks only the handler's own body.  Most handlers in this
kernel delegate the actual `structureOutput` fill to a helper, so a real
over-write can hide one or two calls deep.  This tool follows those calls.

Model.  A register holds (kind, offset) where kind is
    SOUT  the entry's structureOutput pointer (declared size stO)
    SIN   the entry's structureInput  pointer (declared size stS)
    SIZE  a caller-supplied length (structureInputSize / scalar count)
    CONST a literal
At each `bl`/`b` the x0..x7 tags are handed to the callee positionally.  Inside
a callee a tagged pointer starts at offset 0 and is tracked through mov/add/sub.

A finding is a store whose end offset exceeds the declared size of the *entry*
buffer that reached it, or an imported (kext-external) call that receives a
buffer pointer plus a SIZE-derived length (copy-shaped call with caller length).

Usage:
  uc_flow_audit.py <kext> <table-va> [--count 60] [--stride 0x28] [--depth 3]
"""
import argparse
import bisect
import struct
import sys

import capstone

import os
_HERE = os.path.dirname(os.path.abspath(__file__))
_REPO = os.path.dirname(os.path.dirname(_HERE))
sys.path.insert(0, os.path.join(_REPO, 'lab'))
sys.path.insert(0, _HERE)

import uc_paths                                     # noqa: E402
import funcstarts                                   # noqa: E402
import isa_mnem                                     # noqa: E402
from dart_kext_analyze import find_fileset_entries  # noqa: E402
from arm64_sweep import disasm_all  # noqa: E402

DATA = os.path.join(_HERE, 'kernel-24A446.decompressed')
CHAIN_BASE = 0xfffffff007004000
VARIABLE = 0xffffffff
STATS = {"fns": set(), "stores": 0, "insns": 0, "store_addrs": set(), "insn_addrs": set()}

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = True

STORE = {"str", "strb", "strh", "stur", "sturb", "sturh", "stp", "stnp"}
ARGS_REG = "x2"
ARG_FIELDS = {0x20: ("SCIN", 0), 0x28: ("SIZE", 0), 0x30: ("SIN", 0),
              0x38: ("SIZE", 0), 0x40: ("SIND", 0), 0x48: ("SCOUT", 0),
              0x50: ("SIZE", 0), 0x58: ("SOUT", 0), 0x60: ("SIZE", 0),
              0x68: ("SOUTD", 0)}


class Ctx:
    def __init__(self):
        data = open(DATA, "rb").read()
        self.data = data
        self.regions = list(uc_paths.kext_regions(data))
        self.extents = []

    def fo(self, va):
        for f0, f1, v, kn, sn in self.regions:
            if v <= va < v + (f1 - f0):
                return f0 + (va - v)
        return None

    def kext_of(self, va):
        for f0, f1, v, kn, sn in self.regions:
            if v <= va < v + (f1 - f0):
                return kn, sn
        return None

    def extent(self, va):
        i = bisect.bisect_right(self.extents, va) - 1
        if i < 0:
            return None
        lo = self.extents[i]
        hi = self.extents[i + 1] if i + 1 < len(self.extents) else lo + 0x600
        if va >= hi:
            return None
        return lo, hi


def reg_width(ins, op):
    nm = ins.reg_name(op.reg)
    if not nm:
        return 8
    if nm[0] == "w":
        return 4
    if nm[0] == "b":
        return 1
    if nm[0] == "h":
        return 2
    if nm[0] == "s":
        return 4
    if nm[0] == "d":
        return 8
    if nm[0] == "q":
        return 16
    return 8


def store_size(ins, ops):
    m = ins.mnemonic
    if m in ("strb", "sturb"):
        return 1
    if m in ("strh", "sturh"):
        return 2
    regs = [op for op in ops if op.type == capstone.arm64.ARM64_OP_REG]
    if m in ("stp", "stnp"):
        return sum(reg_width(ins, r) for r in regs[:2]) or 16
    return reg_width(ins, regs[0]) if regs else 8


def analyze(ctx, fn, entry_map, decl, depth, seen, out, label):
    """Worklist CFG walk with per-register buffer tags."""
    if depth < 0:
        return
    ex = ctx.extent(fn)
    if not ex:
        return
    STATS["fns"].add(fn)
    key = (fn, tuple(sorted(entry_map.items())), depth)
    if key in seen:
        return
    seen.add(key)
    lo, hi = ex
    o = ctx.fo(lo)
    if o is None:
        return
    raw = ctx.data[o:o + min(hi - lo, 0x1000)]
    code = {i.address: i for i in disasm_all(MD, raw, lo)}
    if not code:
        return

    def one(addr):
        return code.get(addr)

    def store_size_local(ins, ops):
        return store_size(ins, ops)

    todo = [(lo, dict(entry_map))]
    visited = set()
    steps = 0
    while todo and steps < 3000:
        addr, reg = todo.pop()

        def g(r):
            return reg.get(r, (None, 0))

        while steps < 3000:
            ins = one(addr)
            if ins is None:
                break
            steps += 1
            STATS["insns"] += 1; STATS["insn_addrs"].add((fn, addr))
            visited.add(addr)
            m, ops = ins.mnemonic, ins.operands
            nxt = addr + ins.size
            d = ins.reg_name(ops[0].reg) if ops and ops[0].type == capstone.arm64.ARM64_OP_REG else None

            if m in ("ldr", "ldur", "ldrb", "ldrh", "ldrsw", "ldp") and ops:
                mem = next((op for op in ops if op.type == capstone.arm64.ARM64_OP_MEM), None)
                regs = [ins.reg_name(op.reg) for op in ops
                        if op.type == capstone.arm64.ARM64_OP_REG]
                tag = (None, 0)
                if mem is not None and mem.mem.base:
                    base = ins.reg_name(mem.mem.base)
                    if g(base)[0] == "ARGS" and mem.mem.disp in ARG_FIELDS:
                        tag = ARG_FIELDS[mem.mem.disp]
                for r in regs:
                    reg[r] = tag
                addr = nxt
                continue

            if m == "mov" and len(ops) == 2 and d:
                if ops[1].type == capstone.arm64.ARM64_OP_REG:
                    reg[d] = g(ins.reg_name(ops[1].reg))
                elif ops[1].type == capstone.arm64.ARM64_OP_IMM:
                    reg[d] = ("CONST", ops[1].imm)
                addr = nxt
                continue
            if m in ("movz", "movk") and d:
                reg[d] = ("CONST", ops[1].imm if len(ops) > 1 else 0)
                addr = nxt
                continue
            if m in ("add", "sub") and len(ops) == 3 and d:
                k, off = g(ins.reg_name(ops[1].reg))
                if ops[2].type == capstone.arm64.ARM64_OP_IMM:
                    v = ops[2].imm * (-1 if m == "sub" else 1)
                    reg[d] = (k, off + v if k else 0)
                else:
                    t2 = g(ins.reg_name(ops[2].reg))[0] if ops[2].type == capstone.arm64.ARM64_OP_REG else None
                    if k in ("SOUT", "SIN") and t2 in ("SIZE", "SCIN"):
                        reg[d] = ("VAR", 0)      # buffer + attacker-controlled offset
                    else:
                        reg[d] = (k, 0)
                addr = nxt
                continue
            if m in ("lsl", "lsr", "asr", "and", "orr", "eor", "mul", "madd",
                     "umull", "sxtw", "uxtw", "ubfx", "sbfx", "csel", "cset") and d:
                k = g(ins.reg_name(ops[1].reg))[0] if len(ops) > 1 and ops[1].type == capstone.arm64.ARM64_OP_REG else None
                reg[d] = (k, 0)
                addr = nxt
                continue

            if isa_mnem.is_store(m):
                STATS["stores"] += 1; STATS["store_addrs"].add((fn, addr))
                mem = next((op for op in ops if op.type == capstone.arm64.ARM64_OP_MEM), None)
                if mem is not None:
                    base = ins.reg_name(mem.mem.base) if mem.mem.base else None
                    idx = ins.reg_name(mem.mem.index) if mem.mem.index else None
                    k, off = g(base) if base else (None, 0)
                    if idx and g(idx)[0] in ("SIZE", "SCIN"):
                        out.append(f"{label}: user-indexed store {addr:#x} {m} {ins.op_str} (index from {g(idx)[0]})")
                    else:
                        dsz = decl.get(k) if decl else None
                        if dsz is not None and dsz != VARIABLE:
                            end = off + mem.mem.disp + store_size_local(ins, ops)
                            if end > dsz:
                                out.append(f"{label}: {addr:#x} {m} {ins.op_str} ends {end:#x} > {k} {dsz:#x}")
                        elif k in ("SOUT", "SIN"):
                            out.append(f"{label}: variable-size {k} store {addr:#x} {m} {ins.op_str} off={off + mem.mem.disp:#x}")
                        if k == "VAR":
                            out.append(f"{label}: USER-OFFSET store {addr:#x} {m} {ins.op_str} "
                                       f"(buffer + length-derived offset)")
                addr = nxt
                continue

            # ---- control flow ----
            if m in ("bl", "blr") or (m == "b" and ops and ops[0].type == capstone.arm64.ARM64_OP_IMM):
                if ops and ops[0].type == capstone.arm64.ARM64_OP_IMM:
                    tgt = ops[0].imm & 0xFFFFFFFFFFFFFFFF
                else:
                    tgt = None
                tags = {f"x{i}": g(f"x{i}") for i in range(8)}
                buf = [(a, t) for a, t in tags.items() if t[0] in ("SOUT", "SIN")]
                if buf and tgt is None:
                    out.append(f"{label}: {addr:#x} indirect call, buffer arg(s) "
                               f"{[a for a, _ in buf]} not followed")
                if buf and tgt is not None:
                    kc = ctx.kext_of(tgt)
                    if kc is None:
                        if len(buf) == 1:
                            a, (k, off) = buf[0]
                            sz = None
                            for cand in ("x2", "x1", "x3"):
                                if tags[cand][0] == "SIZE":
                                    sz = "SIZE"
                                elif tags[cand][0] == "CONST":
                                    sz = tags[cand][1]
                            out.append(f"{label}: {addr:#x} imported call {tgt:#x} "
                                       f"{a}={k}+{off:#x} size={sz}")
                    else:
                        nm = {a: t for a, t in tags.items() if t[0]}
                        analyze(ctx, tgt, nm, decl, depth - 1, seen, out, label)
                if m == "b":
                    break                     # tail call / function exit
                # caller-saved registers are clobbered by the call
                for i in range(19):
                    reg[f"x{i}"] = (None, 0)
                addr = nxt
                continue
            if m in ("cbz", "cbnz", "tbz", "tbnz") or m.startswith("b."):
                if ops and ops[0].type == capstone.arm64.ARM64_OP_IMM and m.startswith("b."):
                    t = ops[0].imm & 0xFFFFFFFFFFFFFFFF
                elif len(ops) > 1 and ops[-1].type == capstone.arm64.ARM64_OP_IMM:
                    t = ops[-1].imm & 0xFFFFFFFFFFFFFFFF
                else:
                    t = None
                if t is not None and lo <= t < hi and t not in visited:
                    todo.append((t, dict(reg)))
                addr = nxt
                continue
            if m in ("ret", "retab", "retaa"):
                break
            addr = nxt


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("kext")
    ap.add_argument("table", type=lambda s: int(s, 0))
    ap.add_argument("--count", type=int, default=60)
    ap.add_argument("--stride", type=lambda s: int(s, 0), default=0x28)
    ap.add_argument("--depth", type=int, default=3)
    args = ap.parse_args()

    ctx = Ctx()
    for _o, _vm, name in find_fileset_entries(ctx.data):
        if name == args.kext:
            _n, _b, s = funcstarts.decode(ctx.data, name)
            ctx.extents = sorted(s)
            break
    if not ctx.extents:
        sys.exit("no function starts")

    to = ctx.fo(args.table)
    if to is None:
        sys.exit("table not mapped")

    for sel in range(args.count):
        e = ctx.data[to + sel * args.stride: to + sel * args.stride + args.stride]
        fnraw, siC, stS, soC, stO = struct.unpack_from("<QIIII", e, 0)
        fn = (fnraw & 0xFFFFFFFF) + CHAIN_BASE
        out = []
        decl = {"SOUT": stO, "SIN": stS}
        analyze(ctx, fn, {"x2": ("ARGS", 0)}, decl, args.depth, set(), out, f"sel{sel}")
        if out:
            hdr = f"\nsel {sel:2d} fn={fn:#x} stS={stS:#x} stO={stO:#x}"
            print(hdr)
            for line in dict.fromkeys(out):
                print("   ", line)
    print(f"\n== done: {len(STATS['fns'])} functions, {len(STATS['insn_addrs'])} distinct "
          f"instructions, {len(STATS['store_addrs'])} distinct store sites")


if __name__ == "__main__":
    main()
