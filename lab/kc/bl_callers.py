#!/usr/bin/env python3
"""bl_callers — direct-branch caller index over the 24A446 kernelcache.

Historically this module read a cached JSON (`bl_callers_24A446.json`).  That
JSON is **absent from the tree** (only a stale `.pyc` remained), which broke
every importer.  A `bl` (`0x94000000 | imm26`) and an unconditional `b`
(`0x14000000 | imm26`) are fixed 4-byte opcodes, so the map

    target_va -> [caller_va, ...]

is a pure arithmetic scan over every `__text` region of the image — no
disassembly, no cached resource, no file dependency beyond the kernel itself.

Conditional branches (`b.cond` / `cbz` / `tbz`) are not calls and are excluded.

API:
    index(data, regions) -> dict[int, list[int]]   # image already loaded
    load(path=KERNEL)    -> dict[int, list[int]]   # loads + caches the image index

The 24A446 image is the flat kernelcache: `fileoff = VA - 0xfffffff007004000`.
"""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))   # lab/       (arm64_sweep, kext_callers)
sys.path.insert(0, HERE)                     # lab/kc/

KERNEL = os.path.join(HERE, "kernel-24A446.decompressed")
_TEXT_OPCODES = (0x94000000, 0x14000000)    # bl, b
_OP_MASK = 0xFC000000
_IMM_MASK = 0x03FFFFFF
_SIGN_BIT = 0x02000000
_VA_MASK = (1 << 64) - 1


def index(data, regions):
    """Build `target_va -> [caller_va]` for every `bl`/`b` in every __text region.

    `regions` is the `kext_callers.kext_regions(data)` list of
    `(file_off_start, file_off_end, va, kext_name, section_name)`.
    """
    idx = {}
    for f0, f1, va, _kn, sn in regions:
        if not (sn or "").endswith("__text"):
            continue
        for o in range(f0, f1 - 3, 4):
            w = struct.unpack_from("<I", data, o)[0]
            if (w & _OP_MASK) not in _TEXT_OPCODES:
                continue
            imm = w & _IMM_MASK
            if imm & _SIGN_BIT:             # sign-extend the 26-bit field
                imm -= (_SIGN_BIT << 1)
            caller = va + (o - f0)
            idx.setdefault((caller + (imm << 2)) & _VA_MASK, []).append(caller)
    return idx


_CACHE = None


def load(path=KERNEL):
    """Load the image once and return its cached `bl`/`b` caller index."""
    global _CACHE
    if _CACHE is None:
        from kext_callers import kext_regions  # noqa: E402  (lab/kc)
        with open(path, "rb") as fh:
            data = fh.read()
        _CACHE = index(data, kext_regions(data))
    return _CACHE


if __name__ == "__main__":
    # sanity: report caller counts for the two IPC Site-2 VAs when asked to trace.
    idx = load()
    for va in (0xFFFF_FFF0_0A21_5050,):
        print(f"{va:#x}: {len(idx.get(va, []))} callers")
