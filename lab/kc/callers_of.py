#!/usr/bin/env python3
"""Whole-image scan for direct branches (bl/b) to a set of target VAs.

Outputs: target -> [ (from_va, mnemonic, kext_entry) ].

Usage: callers_of.py <kernel.decompressed> <target_va> [target_va ...]
"""
import struct
import sys

import capstone

sys.path.insert(0, "/path/to/sptm-lab/lab")
sys.path.insert(0, "/path/to/sptm-lab/lab/kc")
from arm64_sweep import disasm_all  # noqa: E402
from dis_va import build_segments  # noqa: E402


def main():
    path = sys.argv[1]
    targets = set(int(a, 0) for a in sys.argv[2:])
    data = open(path, "rb").read()
    segl = build_segments(data)
    md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
    md.detail = True
    res = {t: [] for t in targets}
    for sva, eva, sfo, kname, secname in segl:
        if secname not in ("__TEXT_EXEC", "__TEXT", "__text", "__TEXT_BOOT_EXEC"):
            continue
        code = data[sfo:sfo + (eva - sva)]
        for ins in disasm_all(md, code, sva):
            if ins.mnemonic not in ("bl", "b"):
                continue
            ops = ins.operands
            if not ops or ops[0].type != capstone.arm64.ARM64_OP_IMM:
                continue
            t = ops[0].imm & 0xffffffffffffffff
            if t in res:
                res[t].append((ins.address, ins.mnemonic, kname, secname))
    for t in sorted(res):
        print(f"## {t:#x}: {len(res[t])} refs")
        for a, mn, k, s in res[t]:
            print(f"   {a:#x} {mn} [{k}/{s}]")


if __name__ == "__main__":
    main()
