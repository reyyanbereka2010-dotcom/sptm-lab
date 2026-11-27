#!/usr/bin/env python3
"""Show one kext function as it exists in both kernelcaches, side by side.

Companion to `kext_guard_sweep.py`: the sweep says *where* a guard appeared,
this shows *what the pre-fix code actually did* so the bug class can be named.

Usage:
  kext_fn_diff.py <kext> <a_offset_hex> [--raw]
  kext_fn_diff.py com.apple.iokit.IOHIDFamily 0x9a43fe8

  (expects ./kernel-24A446.decompressed and ./kernel-24B119.decompressed)

`--raw` prints real addresses and bytes instead of canonical text, which is
what you want when a specific load offset matters.
"""
import argparse
import difflib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

import kext_bounds_diff as KD                                      # noqa: E402
import kext_func_diff as K                                         # noqa: E402


def functions(data, name):
    _n, sections, _r = K.kext_sections(data, name)
    va, blob = K.get_section(data, sections, "__TEXT_EXEC", "__text")
    if not blob:
        va, blob = K.get_section(data, sections, "__TEXT", "__text")
    return va, blob


def find(blob, va, off):
    """The function containing `off` (largest start <= off)."""
    best = None
    for o, body in K.split_functions(blob):
        if o <= off and (best is None or o > best[0]):
            best = (o, body)
    if best is None:
        raise SystemExit(f"no function covers +{off:#x}")
    return best


def pair(insA, blobB, vaB):
    best = None
    for off, body in K.split_functions(blobB):
        ins = tuple(KD._canon(i) for i in KD.disasm_all(KD._MD, body, vaB + off))
        # A fix can add many instructions (validation prologues); a fixed
        # +-12 window silently skipped those and paired with the wrong twin.
        if abs(len(ins) - len(insA)) > max(24, len(insA) // 8):
            continue
        r = difflib.SequenceMatcher(a=list(insA), b=list(ins), autojunk=False).ratio()
        if best is None or r > best[0]:
            best = (r, off, ins, body)
    return best


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("kext")
    ap.add_argument("offset", type=lambda s: int(s, 0))
    ap.add_argument("--raw", action="store_true")
    args = ap.parse_args(argv)

    dA = KD.load(KD.A_PATH)
    dB = KD.load(KD.B_PATH)

    vaA, blobA = functions(dA, args.kext)
    vaB, blobB = functions(dB, args.kext)

    # Accept either a __text-relative offset or an absolute VA.
    off = args.offset - vaA if args.offset >= vaA else args.offset
    startA, bodyA = find(blobA, vaA, off)
    insA = [KD._canon(i) for i in KD.disasm_all(KD._MD, bodyA, vaA + startA)]
    best = pair(insA, blobB, vaB)
    if best is None:
        raise SystemExit("no plausible B-side twin")
    r, offB, insB, bodyB = best

    print(f"{args.kext}")
    print(f"A +{startA:#x} (VA {vaA + startA:#x})  {len(insA)} insns")
    print(f"B +{offB:#x} (VA {vaB + offB:#x})  {len(insB)} insns  ratio={r:.3f}")
    print(f"guards added on B side: {KD.guard_count(KD.added_insns(insA, list(insB)))}")

    if args.raw:
        print("\n-- A --")
        for i in KD.disasm_all(KD._MD, bodyA, vaA + startA):
            print(f"  {i.address:#012x}  {i.bytes.hex():<8}  {i.mnemonic} {i.op_str}")
        print("\n-- B --")
        for i in KD.disasm_all(KD._MD, bodyB, vaB + offB):
            print(f"  {i.address:#012x}  {i.bytes.hex():<8}  {i.mnemonic} {i.op_str}")
        return 0

    print("\n-- unified (A -> B) --")
    for line in difflib.unified_diff(insA, list(insB), "A", "B", lineterm="", n=6):
        print(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
