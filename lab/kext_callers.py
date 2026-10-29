#!/usr/bin/env python3
"""Find every caller of a VA in a decompressed kernelcache.

Why this exists. The kexts in this kernelcache are STRIPPED (the IOSurface
fileset entry reports nsyms 0), so there is no symbol path from a patched
function to the user-facing operation that reaches it. The way through is
call-graph reachability: take the VA of the patched function, find every branch
to it, and recurse upward until you land on something that is obviously
app-reachable (an IOUserClient external-method dispatch, a syscall, a property
setter).

Implementation note: `bl` is a fixed 32-bit encoding, so the scan is pure
arithmetic and does not need a disassembler --

    bl <target>  ==>  offset_bytes = sign_extend(instr & 0x03ffffff, 26) << 2
                      target       = pc + offset_bytes

so one pass over the file's 4-byte words finds every `bl` anywhere, and the
target is computed from the word's own address. Function starts are inferred by
scanning backwards for the ARM64e `bti c` prologue (0xd503245f), same rule
kext_func_diff.py uses.

Usage:
  kext_callers.py <kernel.decompressed> <target-va-hex> [--depth N]
                  [--max-per-level N] [--back N]
"""
import argparse
import struct
import sys

BTI_C = 0xD503245F
BL_OPC = 0x94000000      # bl
B_OPC = 0x14000000       # b  (tail / sibling calls — LLVM emits these for
                         #     same-object calls it can prove are tail calls,
                         #     so scanning only `bl` misses callers)
B_MASK = 0xFC000000


def build_scan(data):
    """Return (index, base) where index maps target_va -> [caller_va, ...]."""
    n = len(data) // 4
    words = struct.unpack_from(f"<{n}I", data, 0)
    index = {}
    for i, w in enumerate(words):
        op = w & B_MASK
        if op not in (BL_OPC, B_OPC):
            continue
        off = w & 0x03FFFFFF
        if off & 0x02000000:               # sign-extend 26 bits
            off -= 0x04000000
        pc = i * 4
        index.setdefault(pc + (off << 2), []).append((pc, "bl" if op == BL_OPC else "b"))
    return index



def u32(buf, off):
    return struct.unpack_from("<I", buf, off)[0]


def u64(buf, off):
    return struct.unpack_from("<Q", buf, off)[0]


def kext_regions(data):
    """[(fo_start, fo_end, va_start, kext_name, section_name), ...]

    The file-offset -> VA mapping is per SECTION, not a constant: every fileset
    entry's sections declare their own vmaddr and file offset, so a PC-relative
    target must be computed inside the section holding the instruction.
    """
    from dart_kext_analyze import find_fileset_entries

    regions = []
    for fo, vm, name in find_fileset_entries(data):
        if u32(data, fo) != 0xFEEDFACF:
            continue
        off = fo + 32
        for _ in range(u32(data, fo + 16)):
            cmd, size = u32(data, off), u32(data, off + 4)
            if cmd == 0x19:                      # LC_SEGMENT_64
                nsects = u32(data, off + 64)
                so = off + 72
                for _ in range(nsects):
                    sn = data[so:so + 16].rstrip(b"\x00").decode()
                    addr = u64(data, so + 32)
                    sz = u64(data, so + 40)
                    sfo = u32(data, so + 48)
                    if sz and sfo:
                        regions.append((sfo, sfo + sz, addr, name, sn))
                    so += 80
            off += size
    regions.sort()
    return regions


def va_of(regions, fo):
    for f0, f1, va, kn, sn in regions:
        if f0 <= fo < f1:
            return va + (fo - f0), kn, sn
    return None, None, None


def function_start(data, regions, fo, limit=0x8000):
    """Walk backwards to the nearest ARM64e `bti c` prologue."""
    for f in range(fo & ~3, max(0, fo - limit) - 1, -4):
        if u32(data, f) == BTI_C:
            va, _kn, sn = va_of(regions, f)
            if va is not None and sn.endswith("__text"):
                return va
    return None


def main(argv=None):
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("kernel")
    ap.add_argument("target", help="target VA in hex, e.g. 0xfffffff009c5c1c0")
    ap.add_argument("--max", type=int, default=40, help="max callers to print")
    ap.add_argument("--refs", action="store_true",
                    help="also scan non-text sections for pointer references "
                         "(chained fixups: target = base + (word & 0xFFFFFFFF)). "
                         "This is how dispatch tables and vtables are found, and "
                         "it is the only way up from a thunk that is reached "
                         "from a table rather than by a branch.")
    ap.add_argument("--base", type=lambda x: int(x, 0), default=0xFFFF_FFF0_0700_4000)
    args = ap.parse_args(argv)

    target = int(args.target, 16)
    data = open(args.kernel, "rb").read()
    print(f"kernel : {args.kernel} ({len(data)} bytes)")
    import numpy as np
    words = np.frombuffer(data[: len(data) // 4 * 4], dtype="<u4")
    ops = words & np.uint32(B_MASK)
    is_br = (ops == np.uint32(BL_OPC)) | (ops == np.uint32(B_OPC))
    idx = np.nonzero(is_br)[0]
    print(f"scan   : {idx.size} `b`/`bl` instructions in the image")

    regions = kext_regions(data)
    print(f"regions: {len(regions)} sections across the fileset")

    offs = (idx.astype(np.int64) * 4).tolist()
    raw = words[idx].astype(np.uint32)
    o = (raw & np.uint32(0x03FFFFFF)).astype(np.int64)
    o = np.where(o & 0x02000000, o - 0x04000000, o)
    deltas = (o << 2).tolist()

    hits = []
    for fo, delta in zip(offs, deltas):
        pc, kn, sn = va_of(regions, fo)
        if pc is not None and pc + delta == target:
            hits.append((fo, pc, kn, sn))
    print(f"\ncallers of 0x{target:x}: {len(hits)}")
    seen = set()
    for fo, pc, kn, sn in hits[:args.max]:
        fva = function_start(data, regions, fo)
        fs = f"0x{fva:x}" if fva else "(prologue not found)"
        mark = ""
        if (kn, fva) in seen:
            mark = "   [same function as an earlier caller]"
        seen.add((kn, fva))
        print(f"  {kn}")
        print(f"      call site  {pc:#x}  in {sn}")
        print(f"      function   {fs}{mark}")

    if args.refs:
        import numpy as np
        print(f"\npointer references to 0x{target:x} (chained-fixup decode, "
              f"base {args.base:#x}):")
        want = np.uint64((target - args.base) & 0xFFFFFFFF)
        mask = np.uint64(0xFFFFFFFF)
        hits = []
        for f0, f1, va, kn, sn in regions:
            if sn.endswith("__text") or f1 - f0 < 8:
                continue
            cnt = (f1 - f0) // 8
            w = np.frombuffer(data, dtype="<u8", offset=f0, count=cnt)
            m = np.nonzero((w & mask) == want)[0]
            for i in m.tolist():
                hits.append((f0 + i * 8, va + i * 8, kn, sn, int(w[i]) >> 32))
        print(f"  {len(hits)} reference(s)")
        for fo, rva, kn, sn, hi in hits[:args.max]:
            print(f"  {kn}  {sn}")
            print(f"      ref at {rva:#x}   hi32 {hi:#010x}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
