#!/usr/bin/env python3
"""Scan every AppleJPEGDriver 23E254 external-method handler for copies whose
length/source is attacker-controlled, and classify each as bounded/unbounded.

[INPUT]: flat kernelcache.release.iPhone17,5; capstone; kext_callers.
[OUTPUT]: per-handler list of memmove/memcpy calls with source/dest/size
          register provenance, plus immediate comparisons nearby.
[POS]: host-side static analysis only; no device interaction.
"""
import os
import sys

from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN
from capstone.arm64 import ARM64_OP_IMM, ARM64_OP_REG, ARM64_OP_MEM

HERE = os.path.dirname(os.path.abspath(__file__))
LAB = os.path.dirname(HERE)
ROOT = os.path.dirname(LAB)
sys.path.insert(0, LAB)
from kext_callers import kext_regions  # noqa: E402

KC = os.path.join(ROOT, "lab", "kc", "23E254", "23E254__iPhone17,5",
                  "kernelcache.release.iPhone17,5")
data = open(KC, "rb").read()
regions = kext_regions(data)
md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)
md.detail = True

# handler entry, table shape (structIn, structOut, async)
HANDLERS = {
    0: (0xFFFF_FFF0_08D3_4510, 0, 0, 0),
    1: (0xFFFF_FFF0_08D3_5B1C, 0x58, 0x58, 0),
    2: (0xFFFF_FFF0_08D3_451C, 0, 0, 0),
    3: (0xFFFF_FFF0_08D3_6DC4, 0x58, 0x58, 0),
    4: (0xFFFF_FFF0_08D3_71D4, 0x1000, 0x1000, 0),
    5: (0xFFFF_FFF0_08D3_671C, 0x1000, 0x1000, 0),
    6: (0xFFFF_FFF0_08D3_7C10, 0xDA0, 0xDA0, 1),
    7: (0xFFFF_FFF0_08D3_7670, 0xDA0, 0xDA0, 1),
    8: (0xFFFF_FFF0_08D3_3AE8, 4, 0, 0),
    9: (0xFFFF_FFF0_08D3_3B78, 0, 0, 0),
}
MEMCPY = {0xFFFF_FFF0_0A65_8AF0}   # memmove


def foff(va):
    for f0, f1, v0, kn, sn in regions:
        if v0 <= va < v0 + (f1 - f0):
            return f0 + (va - v0)
    return None


def insns(va, n):
    fo = foff(va)
    return list(md.disasm(data[fo:fo + n], va))


def reg_name(op):
    return op.reg


def scan(sel):
    va0, sin, sout, asyn = HANDLERS[sel]
    code = insns(va0, 0x700)
    # map register -> symbolic provenance
    prov = {}
    out = []
    for idx, i in enumerate(code):
        ops = i.operands
        # track add xK, x19, #imm  (source = input + imm)
        if i.mnemonic == "add" and len(ops) == 3 and \
                ops[0].type == ARM64_OP_REG and ops[1].type == ARM64_OP_REG and \
                ops[2].type == ARM64_OP_IMM:
            if ops[1].reg == 19:      # x19 == struct input
                prov[ops[0].reg] = f"input+0x{ops[2].imm:x}"
            elif ops[1].reg in prov:
                prov[ops[0].reg] = prov[ops[1].reg]
        # track ldr wK, [x19, #imm]  (len field)
        if i.mnemonic in ("ldr", "ldrh", "ldrb") and len(ops) >= 2 and \
                ops[0].type == ARM64_OP_REG and ops[1].type == ARM64_OP_MEM and \
                ops[1].mem.base == 19:
            prov[ops[0].reg] = f"in[{ops[1].mem.disp:#x}]"
        if i.mnemonic == "bl" and ops and ops[0].type == ARM64_OP_IMM:
            tgt = ops[0].imm
            if tgt & 0xFFFFFFFF in {m & 0xFFFFFFFF for m in MEMCPY}:
                # gather x0/x1/x2 provenance from recent mov/add
                x0 = prov.get(0, "?")
                x1 = prov.get(1, "?")
                x2 = prov.get(2, "?")
                # look back for mov of these
                out.append((i.address, x0, x1, x2))
        if i.mnemonic in ("mov", "movz", "orr") and len(ops) == 2 and \
                ops[0].type == ARM64_OP_REG and ops[1].type == ARM64_OP_REG and \
                ops[1].reg in prov:
            prov[ops[0].reg] = prov[ops[1].reg]
        if i.mnemonic == "lsr" and len(ops) == 3 and ops[0].type == ARM64_OP_REG \
                and ops[1].type == ARM64_OP_REG and ops[1].reg in prov:
            prov[ops[0].reg] = prov[ops[1].reg] + f">>{ops[2].imm}"
        if i.mnemonic == "and" and len(ops) == 3 and ops[0].type == ARM64_OP_REG \
                and ops[1].type == ARM64_OP_REG and ops[1].reg in prov \
                and ops[2].type == ARM64_OP_IMM:
            prov[ops[0].reg] = prov[ops[1].reg] + f"&{ops[2].imm:#x}"
    return out


if __name__ == "__main__":
    for sel in sorted(HANDLERS):
        va0, sin, sout, asyn = HANDLERS[sel]
        copies = scan(sel)
        # collect all immediate comparisons in the handler
        cmps = [f"0x{i.operands[1].imm:x}" for i in insns(va0, 0x700)
                if i.mnemonic == "cmp" and len(i.operands) == 2
                and i.operands[1].type == ARM64_OP_IMM]
        print(f"sel{sel} handler 0x{va0:x} structIn=0x{sin:x} "
              f"structOut=0x{sout:x} async={asyn}")
        for addr, x0, x1, x2 in copies:
            print(f"    memmove @0x{addr:x}: dst={x0} src={x1} size={x2}")
        if cmps:
            print(f"    cmp immediates: {cmps}")
        if not copies:
            print("    (no memmove in first 0x700 bytes)")
