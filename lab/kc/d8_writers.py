#!/usr/bin/env python3
"""List every store to [x?, #0xd8] in a kext's __text, mapped to its containing symbol.

Purpose: for the 0x148 reclaim candidates, answer "which function writes +0xd8, and is that
function reachable from a user-triggerable path (external method / start / property set)?"

Uses the same kext/segment resolution as func_dump.py, so the address space matches the
symbols JSON.

Usage: d8_writers.py <kernel.decompressed> <symbols.json> <kext-substring> [disp]
"""
import bisect
import json
import sys

import capstone
from capstone.arm64 import ARM64_OP_MEM, ARM64_OP_REG

_here = __file__.rsplit("/", 1)[0]
sys.path.insert(0, _here)
sys.path.insert(0, _here.rsplit("/", 1)[0])
from kext_callers import kext_regions          # noqa: E402
from kext_func_diff import get_section, kext_sections  # noqa: E402


def main():
    kc, symjson, want = sys.argv[1], sys.argv[2], sys.argv[3]
    disp = int(sys.argv[4], 0) if len(sys.argv) > 4 else 0xd8
    data = open(kc, "rb").read()

    syms = json.load(open(symjson))
    addrs = sorted(int(k) for k in syms)

    def nearest(a):
        i = bisect.bisect_right(addrs, a) - 1
        return syms[str(addrs[i])] if i >= 0 else "?"

    md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
    md.detail = True

    hits = []
    seen = set()
    for fo, fo_end, va, name, sect in kext_regions(data):
        if want.lower() not in name.lower() or sect != "__text":
            continue
        if (name, va) in seen:
            continue
        seen.add((name, va))
        text = data[fo:fo_end]
        print(f"### {name} __text {hex(va)} .. {hex(va + len(text))}  ({len(text)} bytes)")
        n = 0
        for ins in md.disasm(text, va):
            if not ins.mnemonic.startswith("st"):
                continue
            for o in ins.operands:
                if o.type == ARM64_OP_MEM and o.mem.disp == disp:
                    src = ins.operands[0]
                    srcn = ins.reg_name(src.reg) if src.type == ARM64_OP_REG else "?"
                    idx = "" if o.mem.index == 0 else "+" + ins.reg_name(o.mem.index)
                    hits.append((ins.address, name, nearest(ins.address),
                                 f"{ins.mnemonic} {srcn}, [{ins.reg_name(o.mem.base)}{idx}, #{disp:#x}]"))
                    n += 1
        print(f"    stores: {n}")

    print(f"\n=== {len(hits)} store(s) to +{disp:#x} ===")
    for a, kext, fn, txt in hits:
        print(f"{hex(a)}  {fn:58s} {txt}")


if __name__ == "__main__":
    main()
