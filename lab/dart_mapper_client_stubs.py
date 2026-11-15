#!/usr/bin/env python3
"""docs/design/BYPASS_DESIGN.md §10 step 4 (d), phase 4: resolve IODARTFamily auth stubs.

The __TEXT_EXEC code calls across kext boundaries through an arm64e
authentication-stub table (adrp x17, <ptr>; ldr x16, [x17]; braa x16, x17).
Each stub body is disassembled to find the pointer slot it dereferences;
the slot is a chained fixup naming the callee.

Usage: dart_mapper_client_stubs.py <kernel.decompressed> <stubcode>...
"""
import json
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from arm64_sweep import disasm_all

import capstone  # noqa: E402

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from kc_rebase import walk_fixups, decode, find_kc_base  # noqa: E402
from dart_kext_analyze import find_fileset_entries  # noqa: E402

KC = sys.argv[1]
SYMPATH = KC + ".symbols.json"
data = open(KC, "rb").read()
syms = {int(k): v for k, v in json.load(open(SYMPATH)).items()}
locations, n_entries = walk_fixups(data)
kc_base = find_kc_base(data)

fo, kvm, nm = next(e for e in find_fileset_entries(data)
                   if "iodartfamily" in e[2].lower())

md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
md.detail = True


def slot_of(stub):
    """Disassemble the stub body at vm address `stub`; return its load slot."""
    off = fo + (stub - kvm)
    raw = data[off: off + 16]
    regs = {}
    slot = None
    for insn in disasm_all(md, raw, stub):
        if insn.mnemonic == "adrp" and len(insn.operands) == 2:
            imm = insn.operands[1].imm
            if imm < 0:  # capstone may sign-extend top-bit-set page addresses
                imm += 1 << 64
            regs[md.reg_name(insn.operands[0].reg)] = imm
        elif insn.mnemonic == "add" and len(insn.operands) >= 2:
            dst = md.reg_name(insn.operands[0].reg)
            imm = None
            for op in insn.operands[1:]:
                if op.type == capstone.arm64.ARM64_OP_IMM:
                    imm = op.imm
                    break
            if dst in regs and imm is not None:
                regs[dst] += imm
        elif insn.mnemonic == "ldr":
            src = insn.operands[1]
            if src.type == capstone.arm64.ARM64_OP_MEM:
                base = md.reg_name(src.mem.base)
                if base in regs:
                    slot = regs[base] + src.mem.disp
    return slot


for arg in sys.argv[2:]:
    stub = int(arg, 16)
    slot = slot_of(stub)
    off = fo + (slot - kvm)
    if off not in locations:
        print(f"  stub {stub:#x} -> slot {slot:#x}: no fixup at fileoff {off:#x}")
        continue
    t, clevel, d, ad, k, nxt, a2 = decode(locations[off])
    tgt = kc_base + t
    sym = syms.get(tgt)
    note = ""
    if sym is None:
        below = [a for a in syms if a <= tgt]
        if below:
            b = max(below)
            note = f"  (nearest below: {syms[b]!r}+{tgt - b:#x})"
        else:
            note = "  (no symbol below)"
        sym = "<unnamed>"
    print(f"  stub {stub:#x} -> slot {slot:#x} -> {tgt:#x}  {sym!r}{note}")
