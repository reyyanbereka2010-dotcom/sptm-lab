#!/usr/bin/env python3
"""A/B compare the `setTransformFormat` dispatch surface across kernelcache builds.

Move #2 (`T-M2S-PLANES`) follow-up: the 27.3 root image added a loop-trip-count
clamp inside `AppleM2ScalerCSCHalMSR::setTransformFormat`. This tool answers
the question the clamp raised: did the surrounding *call relationships* change
too? It runs the same scans over both images and prints them side by side.

  1. chained-fixup rebases to the target  -> the vtables that carry the slot
     (raw qword scan over non-text sections; the kernelcache uses the classic
     rebase encoding `target = image_base + (word & 0xFFFFFFFF)`).
  2. direct `bl`/`b` to the target        -> static callers, with owning
     function from LC_FUNCTION_STARTS (exact, not the `bti c` heuristic).
  3. `ldr xN,[xM,#OFF]` + indirect branch -> virtual dispatch through vptr+OFF
     inside the owning kext's `__TEXT_EXEC/__text` (fixed window).
  4. same, register-tracked               -> the §8.3 method (no window bound).

Usage:
  m2s_ab_compare.py [--a-va 0x...] [--b-va 0x...] [--off 0x140]
                    [--kext com.apple.driver.AppleM2ScalerCSCDriver]
                    [--a-kc ...] [--b-kc ...] [--json OUT]
"""
import argparse
import bisect
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

import capstone                                            # noqa: E402
from arm64_sweep import disasm_all                          # noqa: E402
from funcstarts import decode as decode_funcstarts          # noqa: E402
from kext_callers import kext_regions, va_of, B_MASK, BL_OPC, B_OPC  # noqa: E402
from kext_func_diff import kext_sections, get_section       # noqa: E402

A_KC = os.path.join(HERE, "kernel-24A446.decompressed")
B_KC = "/path/to/sptm-resources/lab/kc/kernel-24C5037i.decompressed"
KEXT = "com.apple.driver.AppleM2ScalerCSCDriver"
BASE = 0xFFFF_FFF0_0700_4000

INDIRECT = {0xD61F0000, 0xD63F0000, 0xD71F0800, 0xD73F0800}
IND_MASK = 0xFFFF_FC00   # clear Rn (bits 9:5) and Rm (bits 4:0) of the A-forms

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = True


try:  # device-identity guard: prints the image id, refuses $KC_EXPECT
    import kcimage
except ImportError:  # a bare copy still runs, without the guard
    kcimage = None

def fixup_refs(data, target):
    """Chained-fixup qword rebases to `target` in every non-text section."""
    mask = np.uint64(0xFFFFFFFF)
    want = np.uint64((target - BASE) & 0xFFFFFFFF)
    hits = []
    for f0, f1, va, kn, sn in kext_regions(data):
        if sn.endswith("__text") or f1 - f0 < 8:
            continue
        cnt = (f1 - f0) // 8
        w = np.frombuffer(data, dtype="<u8", offset=f0, count=cnt)
        for i in np.nonzero((w & mask) == want)[0].tolist():
            hits.append((va + i * 8, kn, sn))
    return hits


def direct_branches(data, target):
    """Every `bl`/`b` whose computed target is `target`."""
    n = len(data) // 4
    words = np.frombuffer(data[:n * 4], dtype="<u4")
    ops = words & np.uint32(B_MASK)
    is_br = (ops == np.uint32(BL_OPC)) | (ops == np.uint32(B_OPC))
    idx = np.nonzero(is_br)[0]
    o = (words[idx] & np.uint32(0x03FFFFFF)).astype(np.int64)
    o = np.where(o & 0x02000000, o - 0x04000000, o)
    regions = kext_regions(data)
    hits = []
    for i, d in zip(idx.tolist(), (o << 2).tolist()):
        fo = i * 4
        pc, kn, sn = va_of(regions, fo)
        if pc is not None and pc + d == target:
            hits.append((pc, "bl" if (words[i] & np.uint32(B_MASK)) == np.uint32(BL_OPC) else "b", kn, sn))
    return hits


def vptr_slot_sites(data, kext, off, window=8):
    """`ldr xN,[xM,#off]` followed within `window` by an indirect branch."""
    try:
        _nm, _base, starts = decode_funcstarts(data, kext)
    except SystemExit:
        return []
    sst = sorted(starts)
    _kname, sections, _rng = kext_sections(data, kext)
    taddr, text = get_section(data, sections, "__TEXT_EXEC", "__text")
    if not text:
        return []
    insns = list(disasm_all(MD, text, taddr))
    want = f"#0x{off:x}]"
    hits = []
    for i, ins in enumerate(insns):
        if ins.mnemonic != "ldr" or want not in ins.op_str:
            continue
        j = i + 1
        while j < min(i + 1 + window, len(insns)):
            b = insns[j].bytes
            if len(b) == 4 and (int.from_bytes(b, "little") & IND_MASK) in INDIRECT:
                k = bisect.bisect_right(sst, ins.address) - 1
                hits.append((ins.address, insns[j].mnemonic, insns[j].address,
                             sst[k] if k >= 0 else None))
                break
            j += 1
    return hits


def _indirect_word(ins):
    b = ins.bytes
    return len(b) == 4 and (int.from_bytes(b, "little") & IND_MASK) in INDIRECT


def slot_regtrack(data, kext, off):
    """Register-tracking scan: `ldr xN,[xM,#off]` traced forward to the next
    indirect branch, where `xN` is used by that branch and never rewritten in
    between. This is the §8.3 method (window-bounded scans miss the far ones)."""
    try:
        _nm, _base, starts = decode_funcstarts(data, kext)
    except SystemExit:
        return []
    sst = sorted(starts)
    _kname, sections, _rng = kext_sections(data, kext)
    taddr, text = get_section(data, sections, "__TEXT_EXEC", "__text")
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
            if _indirect_word(ins2):
                rd2, _wr2 = ins2.regs_access()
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


def scan(tag, path, target, off, kext):
    data = open(path, "rb").read()
    print(f"\n===== {tag}: {path} =====")
    print(f"target {target:#x}")
    print("--- 1. chained-fixup rebases ---")
    refs = fixup_refs(data, target)
    print(f"count = {len(refs)}")
    for va, kn, sn in refs:
        print(f"  {va:#x}  {kn}  {sn}")
    if len(refs) >= 2:
        addrs = sorted(v for v, _, _ in refs)
        deltas = [addrs[i + 1] - addrs[i] for i in range(len(addrs) - 1)]
        print("  consecutive deltas: " + " ".join(hex(d) for d in deltas))
    print("--- 2. direct bl/b ---")
    brs = direct_branches(data, target)
    print(f"count = {len(brs)}")
    # owning functions
    try:
        _nm, _b, starts = decode_funcstarts(data, kext)
        sst = sorted(starts)
    except SystemExit:
        sst = []
    for pc, kind, kn, sn in brs:
        k = bisect.bisect_right(sst, pc) - 1
        print(f"  {kind} @ {pc:#x}  {kn}  {sn}  in fn {sst[k] if k >= 0 else '?'}")
    print(f"--- 3. vptr+{off:#x} indirect sites in {kext} ---")
    sites = vptr_slot_sites(data, kext, off)
    print(f"count = {len(sites)}")
    for load, branch, brva, fn in sites:
        print(f"  load {load:#x}  {branch} @ {brva:#x}  in fn {fn if fn is None else hex(fn)}")
    print(f"--- 4. vptr+{off:#x} register-tracked sites (window-free) ---")
    rt = slot_regtrack(data, kext, off)
    print(f"count = {len(rt)}")
    for load, branch, brva, fn in rt:
        print(f"  load {load:#x}  {branch} @ {brva:#x}  in fn {fn if fn is None else hex(fn)}")
    return {
        "path": path, "target": target,
        "fixup_refs": [(v, kn, sn) for v, kn, sn in refs],
        "direct_branches": [(pc, kind, kn, sn) for pc, kind, kn, sn in brs],
        "slot_sites": [(l, b, r, f) for l, b, r, f in sites],
        "slot_regtrack": [(l, b, r, f) for l, b, r, f in rt],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--a-va", default=f"0xfffffff008d5bc2c")
    ap.add_argument("--b-va", default=f"0xfffffff008e55b38")
    ap.add_argument("--off", default="0x140")
    ap.add_argument("--kext", default=KEXT)
    ap.add_argument("--a-kc", default=A_KC)
    ap.add_argument("--b-kc", default=B_KC)
    ap.add_argument("--json", default=None)
    args = ap.parse_args()
    if kcimage is not None:
        kcimage.guard_pair(args.a_kc, args.b_kc)

    a = scan("A 24A446", args.a_kc, int(args.a_va, 16), int(args.off, 16), args.kext)
    b = scan("B 27.3", args.b_kc, int(args.b_va, 16), int(args.off, 16), args.kext)

    print("\n===== comparison summary =====")
    print(f"fixup ref count     : A={len(a['fixup_refs'])}  B={len(b['fixup_refs'])}")
    print(f"direct bl/b count   : A={len(a['direct_branches'])}  B={len(b['direct_branches'])}")
    print(f"vptr+{args.off} sites  : A={len(a['slot_sites'])}  B={len(b['slot_sites'])}")
    print(f"regtrack sites      : A={len(a['slot_regtrack'])}  B={len(b['slot_regtrack'])}")
    if args.json:
        with open(args.json, "w") as fh:
            json.dump({"a": a, "b": b}, fh, indent=1)
        print(f"json -> {args.json}")


if __name__ == "__main__":
    main()
