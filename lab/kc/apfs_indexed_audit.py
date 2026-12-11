#!/usr/bin/env python3
"""No-diff audit: find indexing whose index comes from an unvalidated byte load.

Rationale: the verified APFS purgeable bug has this shape --

    ldrb w8, [x21, #0x30]      ; class byte, NOT validated
    cbz  w8, <bail>            ; only 0 rejected
    add  x11, x20, #0x48
    ldr  x10, [x11, x8, lsl #3]
    str  x10, [x11, x8, lsl #3]

A diff-based sweep cannot see this class of bug when it exists in BOTH builds.
This scan is diff-free: it flags the *shape*, anywhere in the kext.

Heuristic: a register last written by a byte/word LOAD, still unconstrained
(no cmp/tst/subs/and-mask, no conditional branch on it), used as the index
register of an indexed load/store within N instructions.

capstone 5.x caveat: csel/csinc/csneg carry their condition in ins.cc, not as
an operand -- read `ins.cc` rather than assuming 4 operands.
"""
import sys
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN
from capstone.arm64 import ARM64_OP_REG, ARM64_OP_IMM, ARM64_OP_MEM

KC = "lab/kc/kernel-24A446.decompressed"
TEXT_FO_LO, TEXT_FO_HI = 0x2FCE340, 0x3121844   # com.apple.filesystems.apfs __text
BASE = 0xFFFFFFF007004000
WINDOW = 8

d = open(KC, "rb").read()
blob = d[TEXT_FO_LO:TEXT_FO_HI]
va0 = TEXT_FO_LO + BASE

md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)
md.detail = True

def regs_of(ins):
    return set(r for r in ins.regs_access()[0]) if ins.regs_access() else set()

CONSTRAIN = ("cmp", "cmn", "subs", "sub", "ands", "and", "tst", "bic", "ubfx", "ubfm", "lsr", "lsl", "asr")

writes = {}          # reg -> (idx, kind) kind in {"byte_load","other"}
flags = []

insns = list(md.disasm(blob, va0, count=0))
for i, ins in enumerate(insns):
    m = ins.mnemonic
    # invalidate constraints: any compare/mask touching a tracked reg
    if m in CONSTRAIN:
        for op in ins.operands:
            if op.type == ARM64_OP_REG:
                writes.pop(op.reg, None)
    # conditional branch on a tracked reg also counts as a check
    if m.startswith("b.") or m.startswith("cb") or m.startswith("tb"):
        for op in ins.operands:
            if op.type == ARM64_OP_REG:
                writes.pop(op.reg, None)

    # detect indexed load/store [Xn, Xm, lsl #s]
    if m.startswith("ldr") or m.startswith("ldur") or m.startswith("str") or m.startswith("stur"):
        for op in ins.operands:
            if op.type == ARM64_OP_MEM and op.mem.index:
                idx = op.mem.index
                w = writes.get(idx)
                if w and w[1] == "byte_load" and (i - w[0]) <= WINDOW:
                    src = insns[w[0]]
                    flags.append((ins.address, src.address, src.mnemonic, ins.mnemonic))
        # fallthrough: a load also writes its dest
    try:
        rd, _ = ins.regs_access()
    except Exception:
        rd = []
    for r in rd:
        kind = "byte_load" if m in ("ldrb", "ldurb", "ldrh", "ldurh", "ldr") else "other"
        writes[r] = (i, kind)

print(f"scanned {len(insns)} instructions in apfs __text")
print(f"flagged sites (unvalidated byte-load used as index): {len(flags)}\n")
for site, srca, srcm, usem in flags[:40]:
    print(f"  use @ {site:#x}  ({usem})   index from {srcm} @ {srca:#x}")
