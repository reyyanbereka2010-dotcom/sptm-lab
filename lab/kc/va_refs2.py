#!/usr/bin/env python3
"""Find code references that compute a target VA: adrp+add and adrp+ldr/str
page+offset forms, plus movz/movk chains. Validated tool (replaces the adrp+ldr
-only scan that produced false zeros for table VAs referenced by adrp+add).

Usage: va_refs2.py <kernel.decompressed> <target_va> [--limit N]
"""
import re
import sys

import capstone

sys.path.insert(0, "/path/to/sptm-lab/lab")
sys.path.insert(0, "/path/to/sptm-lab/lab/kc")
from arm64_sweep import disasm_all  # noqa: E402
from dis_va import build_segments  # noqa: E402


def main():
    path, target = sys.argv[1], int(sys.argv[2], 0)
    limit = 40
    if "--limit" in sys.argv:
        limit = int(sys.argv[sys.argv.index("--limit") + 1])
    data = open(path, "rb").read()
    segl = build_segments(data)
    md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
    md.detail = True
    hits = []
    for sva, eva, sfo, kname, secname in segl:
        if secname not in ("__TEXT_EXEC", "__TEXT", "__text"):
            continue
        code = data[sfo:sfo + (eva - sva)]
        adrp = {}
        recent_add = None
        for ins in disasm_all(md, code, sva):
            m = ins.mnemonic
            if m == "adrp":
                try:
                    reg = ins.operands[0].reg
                    imm = ins.operands[1].imm
                    adrp[reg] = imm & 0xffffffffffffffff
                except Exception:
                    pass
            elif m == "add" and len(ins.operands) == 3:
                try:
                    if ins.operands[1].type == capstone.arm64.ARM64_OP_REG and \
                       ins.operands[2].type == capstone.arm64.ARM64_OP_IMM:
                        base = ins.operands[1].reg
                        if base in adrp:
                            v = adrp[base] + ins.operands[2].imm
                            if v == target:
                                hits.append((ins.address, "adrp+add", f"{ins.op_str}"))
                except Exception:
                    pass
            elif m.startswith(("ldr", "str", "ldrb", "strb", "ldrh", "strh", "ldur", "stur", "ldp", "stp")):
                for i, op in enumerate(ins.operands):
                    if op.type == capstone.arm64.ARM64_OP_MEM and op.mem.base in adrp:
                        off = op.mem.disp
                        if off >= 0 and adrp[op.mem.base] + off == target:
                            hits.append((ins.address, m, ins.op_str))
                            break
            elif m in ("mov", "movz") and len(ins.operands) == 2:
                try:
                    if ins.operands[1].type == capstone.arm64.ARM64_OP_IMM and \
                       (ins.operands[1].imm & 0xffffffffffffffff) == target:
                        hits.append((ins.address, m, ins.op_str))
                except Exception:
                    pass
    print(f"target {target:#x}: {len(hits)} reference(s)")
    for a, m, ops in hits[:limit]:
        print(f"  {a:#018x}:  {m:8s} {ops}")


if __name__ == "__main__":
    main()
