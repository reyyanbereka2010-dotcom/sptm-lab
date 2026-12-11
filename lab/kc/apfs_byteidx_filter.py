#!/usr/bin/env python3
"""No-diff audit, fixed: normalize 32/64-bit register aliases.

The bug this targets (verified APFS purgeable site) is:

    ldrb w8, [x21, #0x30]     ; writes W8
    cbz  w8, <bail>
    add  x11, x20, #0x48
    ldr  x10, [x11, x8, lsl #3]   ; indexes with X8  <-- same register, different name

capstone reports ARM64_REG_W8 and ARM64_REG_X8 as distinct ids, so a matcher
keyed on raw ids silently misses exactly the shape we care about. Normalize
every register to its 64-bit x-name before tracking or matching.
"""
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN
from capstone.arm64 import ARM64_OP_MEM, ARM64_OP_REG

KC = "lab/kc/kernel-24A446.decompressed"
TEXT_FO_LO, TEXT_FO_HI = 0x2FCE340, 0x3121844   # apfs __text
BASE = 0xFFFFFFF007004000
WINDOW = 10

d = open(KC, "rb").read()
md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)
md.detail = True
insns = list(md.disasm(d[TEXT_FO_LO:TEXT_FO_HI], TEXT_FO_LO + BASE, count=0))


def norm(r):
    """w8 -> x8 so aliases compare equal."""
    n = md.reg_name(r) or ""
    if n.startswith("w") and n[1:].isdigit():
        return "x" + n[1:]
    return n


CONSTRAIN = ("cmp", "cmn", "subs", "cmn", "ands", "and", "tst", "bic", "ubfx", "ubfm", "csel")
writes, flags = {}, []

for i, ins in enumerate(insns):
    m = ins.mnemonic
    # Only real bounds checks invalidate a register. A zero/bit test is NOT a
    # bounds check -- the verified APFS purgeable bug is guarded by exactly
    # `cbz w8` (rejects 0 only), so treating cbz/tbz/tbnz as validation would
    # disqualify the very shape we are hunting.
    if m in CONSTRAIN:
        for op in ins.operands:
            if op.type == ARM64_OP_REG:
                writes.pop(norm(op.reg), None)

    if m.startswith(("ldr", "ldur", "str", "stur")):
        for op in ins.operands:
            if op.type == ARM64_OP_MEM and op.mem.index:
                key = norm(op.mem.index)
                w = writes.get(key)
                if w and w[1] == "byte" and (i - w[0]) <= WINDOW:
                    flags.append((i, w[0], key))
                # a load writing a register records it (str does not)
        _, rd = ins.regs_access()
        if m.startswith(("ldr", "ldur")):
            for r in rd:
                writes[norm(r)] = (i, "byte" if m in ("ldrb", "ldurb") else "ptr")
        continue

    _, rd = ins.regs_access()
    for r in rd:
        writes[norm(r)] = (i, "byte" if m in ("ldrb", "ldurb") else "other")

print(f"hits with a byte-load index: {len(flags)}\n")
for use_i, src_i, reg in flags:
    print(f"--- {reg}: ldrb @ {insns[src_i].address:#x} -> indexed access @ {insns[use_i].address:#x} ---")
    for k in range(max(0, src_i - 4), min(len(insns), use_i + 3)):
        mk = "  <<<" if k in (src_i, use_i) else ""
        print(f"   {insns[k].address:#x}: {insns[k].mnemonic:<8} {insns[k].op_str}{mk}")
    print()
