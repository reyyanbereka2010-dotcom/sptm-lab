#!/usr/bin/env python3
"""Audit consumers of the IOSurface compressed-plane region fields.

The F1OOB validator (24A446 IOSurface kext, __TEXT_EXEC fn 0x9c41888) stores
  [plane+0x34] = DataRegionBytesPerSlice
  [plane+0x38] = HeaderRegionBytesPerSlice
after validating each, then computes `(data + header) * SliceCount` in 32 bits
and compares it to the allocation size -- a 32-bit truncation. This script finds
every load of [reg+0x34] / [reg+0x38] in the IOSurface kext's __TEXT_EXEC and
flags the ones whose value feeds an arithmetic op (a potential address
computation). If the only hit is the validator itself, the wrapped geometry is
stored/returned but never used to address memory by this kext.

The scan window and segment extents come from the Mach-O load commands of the
IOSurface kext in this kernelcache:
  __TEXT_EXEC vm=0xfffffff009c3b890 size=0x34f5c

Run: /usr/bin/python3 lab/kc/plane_region_consumers.py
"""
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from arm64_sweep import disasm_all  # noqa: E402

from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

ROOT = Path(__file__).resolve().parents[2]
KC = ROOT / "lab/kc/kernel-24A446.decompressed"
BASE = 0xFFFF_FFF0_0700_4000
# IOSurface.kext __TEXT_EXEC (Mach-O LC_SEGMENT_64 in this kernelcache).
LO = 0xFFFF_FFF0_09C3_B890
SIZE = 0x34F5C
HI = LO + SIZE
ARITH = {"mul", "madd", "msub", "lsl", "add", "sub", "umull", "smull", "adds"}


def is_stop(mnemonic: str) -> bool:
    """True when a def-use window must close (call / branch / return)."""
    if mnemonic in ("ret", "br", "blr", "svc"):
        return True
    if mnemonic in ("bl", "blraa", "blraaz", "braa", "braaz"):
        return True
    # Unconditional/conditional branches: b, b.eq, b.lo, cbz, cbnz, tbz, tbnz.
    return mnemonic == "b" or mnemonic.startswith("b.") or mnemonic in (
        "cbz", "cbnz", "tbz", "tbnz",
    )


def base_off(op: str):
    m = re.search(r"\[(\w+)(?:,\s*#(0x[0-9a-f]+))?\]", op)
    return (m.group(1), m.group(2)) if m else (None, None)


def dests(op: str):
    """Destination registers of a load (one, or two for ldp)."""
    regs = []
    for part in op.split(","):
        part = part.strip()
        if part.startswith(("w", "x")) and "[" not in part:
            regs.append(part)
        else:
            break
    return regs


def main() -> int:
    data = KC.read_bytes()
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    ins = list(disasm_all(md, data[LO - BASE:HI - BASE], LO))
    print(f"__TEXT_EXEC {LO:#x}..{HI:#x} ({SIZE:#x} bytes) -> {len(ins)} instructions")

    hits = 0
    feed = []
    for i, cur in enumerate(ins):
        if cur.mnemonic not in ("ldr", "ldur", "ldrsw", "ldp", "ldpsw"):
            continue
        base, off = base_off(cur.op_str)
        # Stack locals are not plane objects.
        if base in ("sp", "fp", "x29", "w29"):
            continue
        # The wrapped fields are +0x34 (data) and +0x38 (header). A single
        # load must target one of those; a pair (ldp) may also start at +0x30,
        # which covers +0x34.
        if cur.mnemonic.startswith("ldp"):
            if off not in ("0x30", "0x34"):
                continue
        elif off not in ("0x34", "0x38"):
            continue
        # Pre-indexed loads (`ldr x8, [x16, #0x38]!`) are vtable/method-pointer
        # fetches, not struct field reads on a plane object.
        if "!" in cur.op_str:
            continue
        hits += 1
        for d in dests(cur.op_str):
            for j in range(i + 1, min(i + 9, len(ins))):
                n = ins[j]
                if is_stop(n.mnemonic):
                    break
                if re.search(r"\b" + re.escape(d) + r"\b", n.op_str) and n.mnemonic in ARITH:
                    feed.append((cur, d, n, off))
                    break

    print(f"region-field loads: {hits}")
    print(f"loads whose value feeds arithmetic: {len(feed)}")
    for cur, d, n, off in feed:
        print(f"  {cur.address:#x}  {cur.mnemonic} {cur.op_str}  ; +{off} ({d})"
              f"  -> {n.mnemonic} {n.op_str}")

    only_validator = bool(feed) and all(
        cur.address == 0xFFFF_FFF0_09C4_2E68 for cur, _, _, _ in feed
    )
    print(f"only the validator consumes the fields: {only_validator}")
    return 0 if only_validator else 1


if __name__ == "__main__":
    sys.exit(main())
