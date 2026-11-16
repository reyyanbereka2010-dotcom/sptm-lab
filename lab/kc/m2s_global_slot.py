#!/usr/bin/env python3
"""Global scan for virtual dispatch through vptr+OFF across every kext.

Move #2 (`T-M2S-PLANES`) follow-up / A-B comparison helper. `setTransformFormat`
sits in a C++ vtable at slot `+0x140`; it has no direct caller, so the only way
to find who dispatches it is to find every `ldr xN,[xM,#OFF]` in the image that
flows to an indirect branch through `xN` with `xN` never rewritten. This runs
that scan over **every** kext in the fileset, so a caller in another kext (the
remaining hypothesis behind `T-M2S-PLANES`) is not missed.

Uses the §8.3 method (open-ended register tracking), not a fixed window.

Usage:
  m2s_global_slot.py <kernel.decompressed> [--off 0x140] [--json OUT]
"""
import argparse
import bisect
import json
import os
import sys

import capstone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

from arm64_sweep import disasm_all                            # noqa: E402
from dart_kext_analyze import find_fileset_entries            # noqa: E402
from funcstarts import decode as decode_funcstarts            # noqa: E402
from kext_callers import kext_regions                         # noqa: E402
from kext_func_diff import get_section, kext_sections         # noqa: E402

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = True

INDIRECT = {0xD61F0000, 0xD63F0000, 0xD71F0800, 0xD73F0800}
IND_MASK = 0xFFFF_FC00


def indirect(ins):
    b = ins.bytes
    return len(b) == 4 and (int.from_bytes(b, "little") & IND_MASK) in INDIRECT


def scan_kext(data, kext, off):
    try:
        _nm, _base, starts = decode_funcstarts(data, kext)
    except SystemExit:
        return []
    sst = sorted(starts)
    try:
        _k, sections, _r = kext_sections(data, kext)
    except SystemExit:
        return []
    taddr, text = get_section(data, sections, "__TEXT_EXEC", "__text")
    if not text:
        taddr, text = get_section(data, sections, "__TEXT", "__text")
    if not text:
        return []
    insns = list(disasm_all(MD, text, taddr))
    want = f"#0x{off:x}]"
    hits = []
    for i, ins in enumerate(insns):
        if ins.mnemonic not in ("ldr", "ldur") or want not in ins.op_str:
            continue
        _rd, wr = ins.regs_access()
        if not wr:
            continue
        dest = wr[0]
        j = i + 1
        while j < len(insns):
            ins2 = insns[j]
            if indirect(ins2):
                rd2, _w2 = ins2.regs_access()
                if dest in rd2:
                    k = bisect.bisect_right(sst, ins.address) - 1
                    hits.append((ins.address, ins2.mnemonic, ins2.address,
                                 sst[k] if k >= 0 else None))
                break
            _rd2, wr2 = ins2.regs_access()
            if dest in wr2:
                break
            j += 1
    return hits


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("kernel")
    ap.add_argument("--off", default="0x140")
    ap.add_argument("--json", default=None)
    args = ap.parse_args()
    off = int(args.off, 16)
    data = open(args.kernel, "rb").read()
    names = [n for _f, _v, n in find_fileset_entries(data)]
    print(f"kernel {args.kernel}  kexts {len(names)}  offset {off:#x}")
    per = {}
    total = 0
    for nm in names:
        hits = scan_kext(data, nm, off)
        if hits:
            per[nm] = hits
            total += len(hits)
    print(f"\nvptr+{off:#x} dispatch sites (register-tracked): {total}")
    for nm in sorted(per, key=lambda k: -len(per[k])):
        print(f"  {len(per[nm]):3d}  {nm}")
        for load, br, brva, fn in per[nm]:
            print(f"        load {load:#x}  {br} @ {brva:#x}  fn {fn if fn is None else hex(fn)}")
    if args.json:
        with open(args.json, "w") as fh:
            json.dump(per, fh, indent=1)
        print(f"json -> {args.json}")


if __name__ == "__main__":
    main()
