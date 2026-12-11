#!/usr/bin/env python3
"""Scan every instruction in one kext for a given immediate displacement.

Prints (va, mnemonic, op_str) for any load/store/atomic whose addressing
immediate equals the requested offset. Used to enumerate every access to
`client+0xd8` inside com.apple.iokit.IOSurface.

Usage: x0_origin_scan.py <kernel.decompressed> <kext-name> <imm-hex> [--kind ld|st|any]
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import capstone  # noqa: E402
import kext_func_diff as K  # noqa: E402

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("kernel")
    ap.add_argument("kext")
    ap.add_argument("imm", type=lambda s: int(s, 0))
    ap.add_argument("--kind", default="any", choices=["ld", "st", "any"])
    a = ap.parse_args()

    data = open(a.kernel, "rb").read()
    _bid, sections, _regs = K.kext_sections(data, a.kext)

    # collect all executable text sections
    texts = []
    for (k, _seg, sec, f0, f1, va) in sections:
        if sec in ("__text",):
            texts.append((f0, f1, va, None, sec))

    if not texts:
        print("no __text found for", a.kext)
        return 1

    hits = []
    for (f0, f1, va, seg, sec) in texts:
        blob = data[f0:f1]
        for insn in MD.disasm(blob, va):
            for op in insn.operands:
                if op.type != capstone.arm64.ARM64_OP_MEM:
                    continue
                if op.mem.disp != a.imm:
                    continue
                m = insn.mnemonic
                is_ld = m in ("ldr", "ldrb", "ldrh", "ldrsb", "ldrsh", "ldrsw", "ldp",
                              "ldur", "ldurb", "ldurh", "ldursw", "ldar", "ldarb", "ldaxr", "ldxr")
                is_st = m in ("str", "strb", "strh", "stp", "stur", "sturb", "sturh",
                              "stlr", "stlrb", "stlxr", "stxr")
                if a.kind == "ld" and not is_ld:
                    continue
                if a.kind == "st" and not is_st:
                    continue
                hits.append((insn.address, m, insn.op_str, seg, sec))

    print(f"# {a.kext}: {len(hits)} accesses with disp=={a.imm:#x}")
    for va, m, ops, seg, sec in sorted(hits):
        print(f"{va:#018x}:  {m:8s} {ops}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
