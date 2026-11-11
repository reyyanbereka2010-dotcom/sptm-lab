#!/usr/bin/env python3
"""Trace the IOSurfaceRootUserClient purge gate: [client+0xf0] and vtable+0x2b8.

The notify-node purge method lives at vtable slot 0x2b8 (0x9c613ac) and runs its
list walk only when `[client+0xf0] & 1` is set. This scans the IOSurface kext for
(a) stores that write +0xf0, and (b) indirect calls through vtable+0x2b8, so the
question "does normal teardown purge?" can be answered from code, not assumed.

Usage: venv/bin/python lab/kc/iosurface_purge_gate.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "lab"))
sys.path.insert(0, os.path.join(ROOT, "lab/kc"))

import capstone  # noqa: E402
from arm64_sweep import disasm_all  # noqa: E402
from kext_callers import kext_regions  # noqa: E402
from isa_mnem import is_store  # noqa: E402

KERNEL = os.path.join(ROOT, "lab/kc/kernel-24A446.decompressed")
MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = True
KEXT = "com.apple.iokit.IOSurface"


# `[sp, #0xf0]` / `[x29, #0xf0]` is a stack-frame slot, not a field of the
# client object.  A store to it does NOT touch the purge gate, so counting it
# would report an unrelated prologue/save as "teardown writes +0xf0".
STACK_BASES = ("sp", "wsp", "fp", "x29")


def report_lines(insns):
    """Scan one decoded function list and return the report lines.

    Pure (no I/O) so the +0xf0 store census and the vtable-slot walk can be
    regression-tested against known encodings.
    """
    out = []
    for i, ins in enumerate(insns):
        mem = [op for op in ins.operands
               if op.type == capstone.arm64.ARM64_OP_MEM]
        if not mem:
            continue
        m = mem[0].mem
        disp = m.disp
        base = ins.reg_name(m.base) if m.base else "?"
        if base in STACK_BASES:
            continue
        # (a) any store touching +0xf0
        if is_store(ins.mnemonic) and disp == 0xf0:
            out.append(f"STORE +0xf0  {ins.address:#x}  {ins.mnemonic} {ins.op_str}")
        # (b) vtable slot 0x2b8 load, and the call right after
        if ins.mnemonic.startswith("ldr") and disp == 0x2b8 and m.index == 0:
            ctx = []
            for nxt in insns[i + 1:i + 5]:
                ctx.append(f"{nxt.address:#x} {nxt.mnemonic} {nxt.op_str}")
                if nxt.mnemonic.startswith("blr") or nxt.mnemonic.startswith("braa"):
                    break
            out.append(f"CALL slot 0x2b8  {ins.address:#x}  {ins.mnemonic} {ins.op_str}"
                       f"  base={base}")
            out.extend("      " + c for c in ctx)
    return out


def main():
    data = open(KERNEL, "rb").read()
    for f0, f1, va, kn, sn in kext_regions(data):
        if kn != KEXT or not sn.endswith("__text"):
            continue
        insns = list(disasm_all(MD, data[f0:f1], va))
        for line in report_lines(insns):
            print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
