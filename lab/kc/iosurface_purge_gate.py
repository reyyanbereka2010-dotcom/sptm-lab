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

# A branch/return ends the local register state; drop any tracked pre-index
# write-back so a stale shift cannot leak into a later function's addressing.
def _is_control_flow(mnemonic):
    return mnemonic == "b" or mnemonic in ("br", "blr", "bl", "ret") \
        or mnemonic.startswith("b.") or mnemonic in ("cbz", "cbnz", "tbz", "tbnz")


def _regs_written(ins):
    """Registers this instruction writes, via capstone's own liveness info."""
    try:
        _, w = ins.regs_access()
        return {ins.reg_name(r) for r in w}
    except Exception:
        return set()


def report_lines(insns):
    """Scan one decoded function list and return the report lines.

    Pure (no I/O) so the +0xf0 store census and the vtable-slot walk can be
    regression-tested against known encodings.

    The offset of a field access is not always the literal `disp`.  The purge
    walk is emitted as a pre-indexed head-pointer idiom:

        ldr x16, [x21, #0xf8]!     ; x21 += 0xf8
        sturb wzr, [x21, #-8]      ; clears *(x20 + 0xf0)

    so a literal ``disp == 0xf0`` filter misses the write that clears the
    purge gate.  A small, bounded base-displacement tracker folds those
    pre-index write-backs into the effective offset; it is cleared on any
    write to the base register and at every branch boundary.
    """
    out = []
    shift = {}   # base register -> displacement accumulated from pre-index `!`
    for i, ins in enumerate(insns):
        mem = [op for op in ins.operands
               if op.type == capstone.arm64.ARM64_OP_MEM]
        if not mem:
            if _is_control_flow(ins.mnemonic):
                shift.clear()
            else:
                for r in _regs_written(ins):
                    shift.pop(r, None)
            continue
        m = mem[0].mem
        base = ins.reg_name(m.base) if m.base else "?"
        wrote = _regs_written(ins)
        if base not in STACK_BASES:
            disp = m.disp + shift.get(base, 0)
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
        # A pre-index memory op (`...[xN, #imm]!`) updates its base in place by
        # the same `imm`, so the next use of xN carries the accumulated shift.
        if base not in STACK_BASES and getattr(ins, "writeback", False) \
                and "]!" in ins.op_str:
            shift[base] = shift.get(base, 0) + m.disp
            wrote.discard(base)
        for r in wrote:
            shift.pop(r, None)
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
