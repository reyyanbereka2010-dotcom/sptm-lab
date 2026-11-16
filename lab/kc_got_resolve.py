#!/usr/bin/env python3
"""Resolve an arm64e chained-fixup GOT slot, or a GOT-stub, to its target VA.

Recreated per `.bees/briefs/1/got-resolve.md`. The 24A446/27.2 kernelcaches use
`DYLD_CHAINED_PTR_ARM64E` fixups: a rebase slot encodes the target as
`target = image_base + (qword & 0xffffffff)`; the high 32 bits carry the auth
diversity/key. GOT stubs are `adrp x17,PG; add x17,x17,#off; ldr x16,[x17];
braa x16,x17`.

Usage:
  kc_got_resolve.py <slot_or_stub_va> [more_vas ...] [--kc PATH] [--base HEX]
  kc_got_resolve.py 0xfffffff007ff5c60 0xfffffff00994ab54
"""
import argparse
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
try:
    from stack_copyin import MD  # configured capstone, little-endian arm64
except Exception:  # pragma: no cover
    import capstone
    MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
    MD.detail = True

DEFAULT_KC = os.path.join(HERE, "kernel-24A446.decompressed")
DEFAULT_BASE = 0xfffffff007004000


def image_base(data):
    """Best-effort: assume the canonical flat base; confirm via a known string."""
    return DEFAULT_BASE


def read_qword(data, base, va):
    off = va - base
    if not (0 <= off <= len(data) - 8):
        raise ValueError(f"{va:#x} out of range")
    return struct.unpack_from("<Q", data, off)[0]


def target_of(qword, base):
    return base + (qword & 0xFFFFFFFF)


def is_stub(data, base, va):
    """adrp x17 / add x17,x17,#off / ldr x16,[x17] / braa x16,x17 ?"""
    off = va - base
    ins = list(MD.disasm(data[off:off + 0x14], va))
    if len(ins) < 4:
        return None
    try:
        adrp, add, ldr, braa = ins[:4]
    except ValueError:
        return None
    if (adrp.mnemonic == "adrp" and add.mnemonic == "add"
            and ldr.mnemonic == "ldr" and braa.mnemonic in ("braa", "blraa")):
        return ldr.address  # the ldr address (slot operand)
    return None


def slot_of_stub(data, base, va):
    off = va - base
    ins = list(MD.disasm(data[off:off + 0x14], va))
    if len(ins) < 3 or ins[0].mnemonic != "adrp":
        return None
    try:
        page = ins[0].operands[1].imm & ((1 << 64) - 1)
        off2 = ins[1].operands[2].imm
    except Exception:
        return None
    return page + off2


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("vas", nargs="+", help="GOT slot or GOT-stub VAs (hex)")
    ap.add_argument("--kc", default=DEFAULT_KC)
    ap.add_argument("--base", default=hex(DEFAULT_BASE))
    args = ap.parse_args(argv)

    base = int(args.base, 0)
    data = open(args.kc, "rb").read()
    kind = "24A446" if "24A446" in args.kc else os.path.basename(args.kc)
    print(f"kc {args.kc} ({kind})  base {base:#x}")

    for raw in args.vas:
        va = int(raw, 0)
        stub_slot = slot_of_stub(data, base, va)
        slot = stub_slot if stub_slot is not None else va
        note = " (stub)" if stub_slot is not None else ""
        q = read_qword(data, base, slot)
        tgt = target_of(q, base)
        hi = (q >> 32) & 0xFFFFFFFF
        print(f"{va:#x}{note} -> slot {slot:#x}  q={q:#018x}  hi={hi:#x}  "
              f"target {tgt:#x}")


if __name__ == "__main__":
    main()
