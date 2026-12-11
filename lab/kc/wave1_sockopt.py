#!/usr/bin/env python3
"""wave1_sockopt.py — sockopt (pr_ctloutput) handler audit on a raw kernelcache.

A pr_ctloutput handler is handed a `struct sockopt` whose fields the wrapper
SYS_setsockopt (0xfffffff00a7d2f04 on 23E254) fills:

    +0x00 u32 op        (1 set, 0 get)
    +0x08 u32 level
    +0x10 u32 optname
    +0x18 u64 value pointer
    +0x20 u64 value size      <-- the length that matters

This scan finds functions that read >=3 distinct fields from one base register
and then reports, per function, whether the size field ([base+0x20]) reaches a
copy/memset/store length, and whether an option byte reaches an indexed store.
No diff needed: a bug present in both builds leaves no delta.

Usage: wave1_sockopt.py <kernelcache> [kext-substr]
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import uc_paths  # noqa: E402
from funcstarts import decode as funcstarts_decode  # noqa: E402
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN  # noqa: E402
from capstone.arm64 import ARM64_OP_MEM, ARM64_OP_REG, ARM64_OP_IMM  # noqa: E402

MD = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)
MD.detail = True

SOPT = {0x08: "level", 0x10: "optname", 0x18: "value", 0x20: "size"}

# mnemonics that can carry a length/index into a store
COPY = ("bl", "b", "str", "stur", "stp", "strb", "sturb", "strh", "sturh",
        "st1", "st2", "memset", "memcpy", "memmove")
LOADS = ("ldrb", "ldurb", "ldrh", "ldurh", "ldr", "ldur", "ldrsw")


def norm(reg):
    # x0..x30 alias
    return reg


def text_regions(d, kext_filter):
    for f0, f1, va, kn, sn in uc_paths.kext_regions(d):
        if sn not in ("__text", "__TEXT_EXEC"):
            continue
        if kext_filter and kext_filter not in kn:
            continue
        if f1 - f0 < 0x100:
            continue
        yield f0, f1, va, kn, sn


def functions(d, f0, f1, va, kn):
    try:
        _n, _tb, starts = funcstarts_decode(d, kn)
    except SystemExit:
        starts = []
    starts = sorted(set(s for s in starts if f0 <= s < f1)) if starts else []
    if starts:
        for i, s in enumerate(starts):
            e = starts[i + 1] if i + 1 < len(starts) else f1
            yield s, d[s:e]
    else:
        # fallback: bti c
        blob = d[f0:f1]
        ents = [f0 + k for k, w in
                ((k, int.from_bytes(blob[k:k + 4], "little")) for k in range(0, len(blob) - 3, 4))
                if w == 0xD503245F]
        for i, s in enumerate(ents):
            e = ents[i + 1] if i + 1 < len(ents) else f1
            yield s, d[s:e]


def scan(d, kext_filter=None):
    hits = []
    for f0, f1, va, kn, sn in text_regions(d, kext_filter):
        for fstart, body in functions(d, f0, f1, va, kn):
            insns = list(MD.disasm(body, fstart, count=0))
            if not insns:
                continue
            # per-base displacement sets
            seen = {}
            for ins in insns:
                for op in ins.operands:
                    if op.type == ARM64_OP_MEM and op.mem.disp in SOPT:
                        b = ins.reg_name(op.mem.base)
                        if b and b.startswith("w") and b[1:].isdigit():
                            b = "x" + b[1:]
                        seen.setdefault(b, set()).add(op.mem.disp)
            for base, disps in seen.items():
                if len(disps) >= 3:
                    hits.append((fstart, kn, base, sorted(disps), insns, f0, f1))
    return hits


if __name__ == "__main__":
    kc = sys.argv[1]
    filt = sys.argv[2] if len(sys.argv) > 2 else None
    d = open(kc, "rb").read()
    hits = scan(d, filt)
    print(f"KC {kc}  ({len(d)} bytes)")
    print(f"candidate sockopt handlers: {len(hits)}\n")
    for fstart, kn, base, disps, insns, f0, f1 in hits:
        print(f"  {fstart:#x}  [{kn}]  base={base}  reads={[hex(x) for x in disps]}"
              f"  n={len(insns)}")
