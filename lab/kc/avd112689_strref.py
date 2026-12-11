#!/usr/bin/env python3
"""
[INPUT]: a kernelcache, a search string, and an optional kext name. Uses
         kext_regions (lab/kext_callers) for file-offset<->VA mapping and
         decode (lab/kc/funcstarts) for function attribution.
[OUTPUT]: the VA of every occurrence of the string, and every `adrp+add`
         (or `adrp+ldr`) code site in __text that materializes one of those VAs,
         with the containing function entry VA.
[POS]: the assert/format strings of an Apple kext are the fastest handle on a
       security fix: the fix's string is only present in the fixed build, so
       locating its xrefs re-derives the patched call site without symbols.

Usage:
  avd112689_strref.py <kc> <kext> <substring> [--max N]
  avd112689_strref.py <kc> <kext> --va <hex>     # xref an explicit VA
"""
import os
import struct
import sys

import capstone

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)
sys.path.insert(0, os.path.dirname(_HERE))

from kext_callers import kext_regions          # noqa: E402
from funcstarts import decode as decode_starts  # noqa: E402

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = True


def va_of(regs, fo):
    for f0, f1, base, kn, sn in regs:
        if f0 <= fo < f1:
            return base + (fo - f0), kn, sn
    return None, None, None


def kext_text(data, regs, kext):
    for f0, f1, base, kn, sn in regs:
        if kn == kext and sn == "__text":
            return base, data[f0:f1]
    raise SystemExit(f"{kext}: no __text")


def find_xrefs(base, text, target):
    """adrp Xn, page ; add Xn, Xn, #off  ->  VA == target."""
    words = {}
    hits = []
    insns = list(MD.disasm(text, base))
    for i, x in enumerate(insns):
        if x.mnemonic == "adrp":
            try:
                rd = x.operands[0].reg
                page = x.operands[1].imm
            except Exception:
                continue
            words[x.address] = (rd, page)
        elif x.mnemonic in ("add", "ldr", "adds"):
            # add Xd, Xn, #imm  with Xn == the adrp dest set immediately before
            if x.mnemonic == "add" and len(x.operands) == 3:
                dst, src, imm = x.operands
                if (dst.type == capstone.arm64.ARM64_OP_REG
                        and src.type == capstone.arm64.ARM64_OP_REG
                        and imm.type == capstone.arm64.ARM64_OP_IMM):
                    prev = insns[i - 1] if i else None
                    if prev is not None and prev.address in words:
                        rd, page = words[prev.address]
                        if rd == src.reg and page + imm.imm == target:
                            hits.append((x.address, x.mnemonic, x.op_str))
    return hits


def main(argv):
    kc, kext, pat = argv[0], argv[1], None
    if "--va" in argv:
        explicit = int(argv[argv.index("--va") + 1], 16)
    else:
        pat = argv[2]
        explicit = None
    data = open(kc, "rb").read()
    regs = kext_regions(data)
    targets = []
    if explicit is not None:
        targets = [explicit]
        print(f"explicit VA {explicit:#x}")
    else:
        pb = pat.encode()
        start = 0
        while True:
            i = data.find(pb, start)
            if i < 0:
                break
            va, kn, sn = va_of(regs, i)
            print(f"string @ fo {i:#x}  va {va if va is None else hex(va)}  "
                  f"{kn} {sn}")
            if va is not None:
                targets.append(va)
            start = i + 1
    if not targets:
        raise SystemExit("no string target found")
    tbase, text = kext_text(data, regs, kext)
    try:
        _nm, _b, starts = decode_starts(data, kext)
        starts = sorted({s - tbase for s in starts if tbase <= s < tbase + len(text)})
    except SystemExit:
        starts = []
    for t in targets:
        hits = find_xrefs(tbase, text, t)
        print(f"\nxrefs to {t:#x}: {len(hits)}")
        for addr, mn, ops in hits[:40]:
            off = addr - tbase
            fn = None
            for s in starts:
                if s <= off:
                    fn = s
                else:
                    break
            fva = tbase + fn if fn is not None else None
            print(f"  {addr:#x}  {mn} {ops}   fn={fva if fva is None else hex(fva)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
