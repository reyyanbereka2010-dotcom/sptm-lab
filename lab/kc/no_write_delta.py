#!/usr/bin/env python3
"""Measure the NO_WRITE fix in lab/kext_callers.code_refs_adrp_add.

The resolver materialises `<adrp xD, page> ; <add xD, xD, #off>` as a function
address in code, and aborts the candidate if some instruction between them
*writes* xD (the register is reused, so the add belongs to a later value). It
decided "writes xD" from the first register operand being xD, minus a hand list
NO_WRITE of mnemonics whose first register is a source (stores, compares).

That hand list omitted stnp / stxr / stlxr / stxp / stlxp and every atomic
read-modify-write (ldadd/cas/swp), whose first register is also a source. For a
`stnp xD, xM, [sp]` (or `cas xD, ...`) between the adrp and the add, the old
resolver saw "xD overwritten" and dropped a real reference -- a false negative.

This counts, over the whole kernelcache, adrp windows that the OLD predicate
rejects but the NEW one accepts. Those are references the fix recovers.

Usage: venv/bin/python lab/kc/no_write_delta.py [kernel.decompressed]
"""
import collections
import os
import struct
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "lab"))
sys.path.insert(0, os.path.join(ROOT, "lab/kc"))

import capstone  # noqa: E402
import numpy as np  # noqa: E402
from arm64_sweep import disasm_all  # noqa: E402
from kext_callers import kext_regions  # noqa: E402
from isa_mnem import is_store  # noqa: E402

# Branch-terminating mnemonics for this tool's scan window (kept local: the old
# `kext_callers.BRANCHES` symbol no longer exists there).  Same set as
# lab/kc/semdiff.py, which uses it identically (`m in BRANCHES or m.startswith("b.")`).
BRANCHES = {
    "b", "bl", "br", "blr", "braa", "blraa", "cbz", "cbnz", "tbz", "tbnz",
    "braaz", "blraaz", "brab", "blrab", "brabz", "blrabz", "ret",
}

KERNEL = os.path.join(ROOT, "lab/kc/kernel-24A446.decompressed")
MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = True

OLD_NO_WRITE = {"str", "strb", "strh", "stp", "stur", "sturb", "sturh", "stlr",
                "cmp", "cmn", "tst", "ccmp", "ccmn"}
COMPARE = {"cmp", "cmn", "tst", "ccmp", "ccmn"}


try:  # device-identity guard: prints the image id, refuses $KC_EXPECT
    import kcimage
except ImportError:  # a bare copy still runs, without the guard
    kcimage = None

def old_first_is_src(m):
    return m in OLD_NO_WRITE


def new_first_is_src(m):
    return is_store(m) or m in COMPARE


def regnum(ins, op):
    try:
        name = ins.reg_name(op.reg)
    except Exception:
        return None
    return int(name[1:]) if name and name[0] in "xw" and name[1:].isdigit() else None


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else KERNEL
    if kcimage is not None:
        kcimage.guard(path)
    data = open(path, "rb").read()

    old_drop = new_drop = recovered = 0
    examples = []
    by_mn = collections.Counter()
    for f0, f1, va, kn, sn in kext_regions(data):
        if not sn.endswith("__text") or f1 - f0 < 32:
            continue
        n = (f1 - f0) // 4
        w = np.frombuffer(data, dtype="<u4", offset=f0, count=n)
        idx = np.nonzero((w & np.uint32(0x9F000000)) == np.uint32(0x90000000))[0]
        for i in idx.tolist():
            word = int(w[i])
            rd = word & 0x1F
            base = va + 4 * i
            code = data[f0 + 4 * i:f0 + 4 * (i + 10)]
            # disasm_all, not Cs.disasm: a bare disasm stops at the first
            # undecodable word, so a blocker after a data word would be missed
            # and the window silently under-counted.
            ins = list(disasm_all(MD, code, base))
            for b in ins[1:]:
                m = b.mnemonic
                if m in BRANCHES or m.startswith("b."):
                    break
                if (m == "add" and len(b.operands) == 3
                        and b.operands[0].type == capstone.arm64.ARM64_OP_REG
                        and regnum(b, b.operands[0]) == rd
                        and b.operands[1].type == capstone.arm64.ARM64_OP_REG
                        and regnum(b, b.operands[1]) == rd):
                    break         # valid adrp+add; not a drop
                if (b.operands and b.operands[0].type == capstone.arm64.ARM64_OP_REG
                        and regnum(b, b.operands[0]) == rd):
                    o = old_first_is_src(m)
                    nn = new_first_is_src(m)
                    if not o:
                        old_drop += 1
                        if nn:
                            recovered += 1
                            by_mn[m] += 1
                            if len(examples) < 8:
                                examples.append((kn, base, b.address, m, b.op_str))
                    break
    print(f"kernel: {path}")
    print(f"adrp windows where operand0==xD and OLD predicate says 'xD overwritten':"
          f" {old_drop}")
    print(f"  of those, NEW predicate says 'source, not a write' (reference recovered):"
          f" {recovered}")
    print("  recovered by mnemonic:")
    for m, c in by_mn.most_common():
        print(f"    {m:<10} {c}")
    print("  examples (kext, adrp, blocker insn):")
    for kn, a, ba, m, ops in examples:
        print(f"    [{kn}] adrp {a:#x} <- {m} {ops}  @ {ba:#x}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
