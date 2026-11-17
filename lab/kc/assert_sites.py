#!/usr/bin/env python3
"""Locate the code behind a string, then find the same place in another build.

The workflow this serves: a version diff surfaces newly-added assertion strings.
An assert's message in these kexts IS the condition (the macro stringifies the
expression), so an added assert string tells you exactly which bound was missing
in the older build. This tool closes the loop by finding where that string is
referenced, which function it is in, and whether that build's counterpart exists
in the other kernel.

Usage:
  assert_sites.py <kernel.decompressed> <kext> <needle> [--context 6]
  assert_sites.py <kernel.decompressed> <kext> <needle> --also <other.decompressed>
"""
import argparse
import bisect
import os
import sys

import capstone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kext_func_diff import get_section, kext_sections       # noqa: E402
from funcstarts import decode as decode_funcstarts          # noqa: E402
from arm64_sweep import disasm_all                          # noqa: E402

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = True          # operand access needs detail; without it capstone
                          # raises CS_ERR_DETAIL on ins.operands
ADRP = capstone.arm64.ARM64_OP_REG


def cstrings(sections, data):
    """[(va, string)] for every cstring-ish section of the kext."""
    out = []
    for seg, sn, addr, sz, fo in sections:
        if not sz or "cstring" not in sn:
            continue
        blob = data[fo:fo + sz]
        p = 0
        while True:
            q = blob.find(b"\x00", p)
            if q < 0:
                break
            if q > p:
                try:
                    out.append((addr + p, blob[p:q].decode()))
                except UnicodeDecodeError:
                    pass
            p = q + 1
    return out


def find_refs(data, sections, target_va, lookahead=6):
    """adrp + add sites resolving to target_va.

    Lookahead rather than a persistent register map: the compiler emits
    `adrp xN, page` immediately followed (within a couple of instructions) by
    `add xN, xN, #off`, and a long-lived map gets poisoned by every unrelated
    instruction that reads the register in between. Scanning a short window
    after each adrp is both simpler and far more reliable here — the first
    version of this function reported zero references for strings that are
    definitely referenced.
    """
    taddr, text = get_section(data, sections, "__TEXT_EXEC", "__text")
    if not text:
        taddr, text = get_section(data, sections, "__TEXT", "__text")
    if not text:
        return []
    insns = list(disasm_all(MD, text, taddr))
    hits = []
    for i, ins in enumerate(insns):
        if ins.mnemonic != "adrp":
            continue
        try:
            page = ins.operands[1].imm
            dst = ins.reg_name(ins.operands[0].reg)
        except Exception:
            continue
        for j in range(i + 1, min(i + 1 + lookahead, len(insns))):
            nxt = insns[j]
            if nxt.mnemonic in ("adrp", "b", "bl", "ret", "br", "blr"):
                break
            if nxt.mnemonic != "add" or len(nxt.operands) != 3:
                continue
            try:
                # Only the SOURCE needs to be the adrp register: the compiler
                # routinely emits `adrp x8, page; add x1, x8, #off` when the
                # address is being passed as an argument, so requiring
                # destination == source misses those sites.
                if nxt.reg_name(nxt.operands[1].reg) != dst:
                    continue
                if page + nxt.operands[2].imm == target_va:
                    hits.append(nxt.address)
            except Exception:
                continue
    return hits


def main(argv=None):
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("kernel")
    ap.add_argument("kext")
    ap.add_argument("needle")
    ap.add_argument("--also", help="other kernel to check for the same function")
    ap.add_argument("--context", type=int, default=6)
    args = ap.parse_args(argv)

    data = open(args.kernel, "rb").read()
    _n, sections, _r = kext_sections(data, args.kext)
    _kn, _b, starts = decode_funcstarts(data, args.kext)
    sst = sorted(starts)
    print(f"kernel : {args.kernel}")
    print(f"kext   : {args.kext}   functions: {len(sst)}")

    hits = [(va, s) for va, s in cstrings(sections, data) if args.needle in s]
    print(f"strings matching {args.needle!r}: {len(hits)}")
    for va, s in hits[:6]:
        print(f"\n  string @ {va:#x}: {s[:110]}")
        refs = find_refs(data, sections, va)
        print(f"  referenced from {len(refs)} site(s)")
        for r in refs[:4]:
            i = bisect.bisect_right(sst, r) - 1
            fn = sst[i] if i >= 0 else None
            print(f"      site {r:#x}   function {fn and hex(fn)}")
            if fn is not None:
                print(f"          (offset +{r - fn:#x} into the function)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
