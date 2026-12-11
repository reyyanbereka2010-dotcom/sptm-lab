#!/usr/bin/env python3
"""Find references to a kernel VA that use the adrp + ldr/str [reg, #off] form.

adrp_refs.py only matches `adrp` + `add` pairs, so an access written by the
compiler as `adrp x8, page; ldr w8, [x8, #off]` -- which is how a single-word
global is normally touched -- is invisible to it (verified: it reported 0 refs
for 0xfffffff00ad408e0, which is definitely read at 0xfffffff00a2fb68c).

Usage: va_xrefs.py <kernel.decompressed> <target-va> [--find-writes]
"""
import re
import sys

import capstone

sys.path.insert(0, "/path/to/sptm-lab/lab")
from arm64_sweep import disasm_all  # noqa: E402  (re-syncs past undecodable words)

KBASE = 0xfffffff007004000


def build_segments(data):
    import os
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from dis_va import build_segments as bs
    return bs(data)


def main():
    path, target = sys.argv[1], int(sys.argv[2], 0)
    data = open(path, "rb").read()
    segl = build_segments(data)
    md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
    md.detail = True

    hits = []
    for sva, eva, sfo, nm, name in segl:
        if name not in ("__TEXT_EXEC", "__TEXT"):
            continue
        code = data[sfo: sfo + (eva - sva)]
        adrp = {}
        # disasm_all, NOT md.disasm: a linear Cs.disasm() sweep desyncs at the first
        # undecodable word and silently skips everything after it, which is how this
        # scanner reported 0 references for an address it demonstrably reads (third
        # false zero in this file -- see the notes on the adrp sign mask and the
        # register-id key).
        for insn in disasm_all(md, code, sva):
            m = insn.mnemonic
            if m == "adrp":
                try:
                    reg = insn.operands[0].reg
                    imm = insn.operands[1].imm
                    # capstone hands back the adrp target SIGNED: for a kernel VA it
                    # arrives as e.g. -0xff52c0000 rather than 0xfffffff00ad40000.
                    # Without masking to 64 bits the comparison below can never match
                    # and the scan reports a confident 0 references for a site that
                    # demonstrably exists -- a false zero.
                    adrp[reg] = imm & 0xffffffffffffffff
                except Exception:
                    pass
                continue
            if m.startswith(("ldr", "str", "ldrb", "strb", "ldrh", "strh", "ldrs", "ldur", "stur")):
                ops = insn.op_str
                mm = re.match(r"(w\d+|x\d+), \[(x\d+)(?:, #(0x[0-9a-f]+))?\]", ops)
                if mm:
                    # Key on the NUMERIC register id. The adrp map is keyed by id
                    # (operands[] give ids, not names), so looking this up by
                    # insn.reg_name() never matched anything and the scan reported a
                    # confident 0 for a reference that plainly exists -- the second
                    # false zero in this file, after the signed-adrp one.
                    base_reg = insn.operands[1].mem.base
                    if base_reg in adrp:
                        off = 0
                        try:
                            off = insn.operands[1].mem.disp
                        except Exception:
                            pass
                        if adrp[base_reg] + off == target:
                            hits.append((insn.address, m, ops))

    print(f"target {target:#x}: {len(hits)} reference(s)")
    for a, m, ops in hits[:40]:
        print(f"  {a:#018x}:  {m:8s} {ops}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
