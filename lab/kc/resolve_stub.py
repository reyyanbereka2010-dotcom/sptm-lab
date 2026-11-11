#!/usr/bin/env python3
"""Resolve an IOSurface kext import stub to its real target via chained fixups.

The kexts in this kernelcache are built with `-fixup_chains`: an external call
goes through a local stub that does

    adrp x17, <slot_page> ; add x17, x17, #off ; ldr x16, [x17] ; braa x16, x17

and the 8-byte word at the slot is `base + (word & 0xFFFFFFFF)`. Decoding that
word names the imported function, which is how the IOSurface allocator (
`IOSurfaceRootUserClient` size 0x148, notify-node size) can be identified when
the kext itself has no symbols.

Usage: venv/bin/python lab/kc/resolve_stub.py [stub-va ...]
"""
import bisect
import json
import os
import sys

BASE = 0xFFFF_FFF0_0700_4000
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "lab"))
sys.path.insert(0, os.path.join(ROOT, "lab/kc"))

import capstone  # noqa: E402
from arm64_sweep import disasm_all  # noqa: E402
from kext_callers import kext_regions  # noqa: E402

KERNEL = os.path.join(ROOT, "lab/kc/kernel-24A446.decompressed")
SYMS = os.path.join(ROOT, "lab/kc/kernel-24A446.decompressed.symbols.json")
MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = True

# Stub entry points referenced from the IOSurface notify/alloc paths.
DEFAULT = [0xfffffff009c6ff6c, 0xfffffff009c700fc, 0xfffffff009c7003c,
           0xfffffff009c6fecc, 0xfffffff009c7014c, 0xfffffff009c7016c,
           0xfffffff009c6ff0c, 0xfffffff009c6ff2c]


def slot_of(data, regions, stub_va):
    """Decode a stub's adrp+add to the [{slot}] it loads from."""
    for f0, f1, va, kn, sn in regions:
        if not (va <= stub_va < va + (f1 - f0)):
            continue
        code = data[f0 + (stub_va - va):f0 + (stub_va - va) + 32]
        # disasm_all, not Cs.disasm: stops-at-first-bad-word would silently end
        # the window before the `add`, and the whole remainder of the section
        # was being materialised just to read its first four instructions.
        ins = list(disasm_all(MD, code, stub_va))
        page = None
        for x in ins[:4]:
            if x.mnemonic == "adrp":
                page = x.operands[1].imm & 0xFFFFFFFFFFFFFFFF
            elif x.mnemonic == "add" and page is not None:
                return (page + x.operands[2].imm) & 0xFFFFFFFFFFFFFFFF, kn
        return None, kn
    return None, None


def main():
    data = open(KERNEL, "rb").read()
    regions = kext_regions(data)
    syms = {int(a): n for a, n in json.load(open(SYMS)).items()}
    addrs = sorted(syms)

    def near(a):
        i = bisect.bisect_right(addrs, a) - 1
        return (syms[addrs[i]], a - addrs[i]) if i >= 0 else ("?", 0)

    for stub in (sys.argv[1:] and [int(x, 16) for x in sys.argv[1:]] or DEFAULT):
        slot, kn = slot_of(data, regions, stub)
        if slot is None:
            print(f"{stub:#x}: (stub not found)")
            continue
        off = None
        for f0, f1, va, kk, sn in regions:
            if va <= slot < va + (f1 - f0):
                off = f0 + (slot - va)
                sec = sn
                break
        if off is None:
            print(f"{stub:#x} -> slot {slot:#x}: (slot not in any section)")
            continue
        w = int.from_bytes(data[off:off + 8], "little")
        tgt = BASE + (w & 0xFFFFFFFF)
        n, d = near(tgt)
        print(f"stub {stub:#x} [{kn}]\n"
              f"    slot {slot:#x} ({sec}) word {w:#018x}\n"
              f"    -> {tgt:#x}  {n} + {d:#x}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
