#!/usr/bin/env python3
"""Find every code reference to a target VA in a 16e prelinked kernelcache.

[INPUT]: depends on va_disasm.segments for the top-level segment map and on
         fixup_walk._entries (dart_kext_analyze.find_fileset_entries) for the
         300 kext header VAs, so per-kext data pointers can be resolved against
         both the image base and the kext header base.
[OUTPUT]: decode_pointers(path) -> [(loc_va, target_va, kind)] for every
          pointer-shaped slot that resolves into __TEXT_EXEC;
          code_reference_locations(path, target_va) -> [(loc_va, kind)] for
          every reference of any kind to one target VA.
[POS]: the correct reachability primitive for this image family. It replaces
       lab/kc/fixup_walk.py for iOS kernelcaches, which is a silent no-op here:
       iOS 27 kernelcaches are classic prelinked Mach-O filesets that carry NO
       LC_DYLD_CHAINED_FIXUPS and NO LC_DYLD_EXPORTS_TRIE (fixup_walk's constant
       0x80000035 is not even the real value, 0x80000034), and their data
       pointers are PAC-signed with the target stored as an offset from a base,
       not as a raw u64. Any "0 refs" answer from raw-8-byte, adrp+add or
       fixup_walk scans alone is therefore unsound until this module agrees.
"""
import struct
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import va_disasm as V
import fixup_walk as FW

# On arm64e the PAC occupies the top 16 bits of a signed data pointer; the
# target survives in the low 48 bits as an offset from the signing base.
MASK48 = (1 << 48) - 1
EXEC_SEGS = ("__TEXT_EXEC", "__PRELINK_TEXT", "__TEXT_BOOT_EXEC", "__TEXT")


def _sext(v, bits):
    m = 1 << (bits - 1)
    return (v ^ m) - m


def bases(path):
    """Every base a data pointer in this image could be relative to.

    [INPUT]: the kernelcache path.
    [OUTPUT]: a set of VAs: the image base (top-level __TEXT), each top-level
              segment VM base, and each of the 300 kext mach-header VAs.
    [POS]: feeds code_reference_locations; a pointer stored as `target - base`
          for any of these bases is the encoding Apple uses on this image.
    """
    data = open(path, "rb").read()
    out = set()
    for vm, _fo, _fs, _s in V.segments(path):
        out.add(vm)
    for _mh, mh_va, _name in FW._entries(data):
        out.add(mh_va)
    return out


def exec_ranges(path):
    """[(lo, hi)] spanning every executable top-level segment."""
    out = []
    for vm, _fo, fs, s in V.segments(path):
        if s in EXEC_SEGS:
            out.append((vm, vm + fs))
    return out


def _in_exec(va, ranges):
    return any(lo <= va < hi for lo, hi in ranges)


def decode_pointers(path, verbose=False):
    """Every data slot whose decoded value lands in __TEXT_EXEC.

    Two encodings are accepted, both observed on 24A446/24B156:
      * "imgrel"  -- PAC-signed, low 48 bits = target - image_base
      * "abs64"   -- a plain absolute u64 (rare: section `addr` load-command
                     fields only; kept so the census is honest)
    [INPUT]: kernelcache path.
    [OUTPUT]: [(loc_va, target_va, kind)].
    [POS]: enumerates the static function-pointer tables (vtables, dispatch
           arrays, ops structs) so a target's table membership can be tested.
    """
    data = open(path, "rb").read()
    ranges = exec_ranges(path)
    img_base = min(vm for vm, _fo, _fs, _s in V.segments(path))
    out = []
    for vm, fo, fs, s in V.segments(path):
        if s == "__LINKEDIT":
            continue
        blob = data[fo:fo + fs]
        for i in range(0, len(blob) - 7, 8):
            w = struct.unpack_from("<Q", blob, i)[0]
            for tgt, kind in ((img_base + (w & MASK48), "imgrel"),
                              (w, "abs64")):
                if _in_exec(tgt, ranges):
                    out.append((vm + i, tgt, kind))
                    break
    if verbose:
        print(f"[ptrref] decoded {len(out)} code pointers", file=sys.stderr)
    return out


def code_reference_locations(path, target_va):
    """Every reference to target_va, across every encoding this image uses.

    Encodings checked: direct branches (B/BL/B.cond/CBZ/TBZ, word-level so a
    capstone desync cannot hide a caller), raw absolute u64, low-48-bit
    absolute, and `target - base` for every base in `bases()` (the PAC-signed
    table encoding). adrp+add is checked by the caller when needed.

    [INPUT]: kernelcache path, a __TEXT_EXEC target VA.
    [OUTPUT]: [(loc_va, kind)], de-duplicated by (loc, kind).
    [POS]: the single call that answers "who points at / calls this function"
           for this image family; the basis of every reachability claim.
    """
    data = open(path, "rb").read()
    want = {target_va - b for b in bases(path)}
    hits = []

    # 1. data slots: raw / imgrel / any-base-relative
    for vm, fo, fs, s in V.segments(path):
        if s == "__LINKEDIT":
            continue
        blob = data[fo:fo + fs]
        for i in range(0, len(blob) - 7, 8):
            w = struct.unpack_from("<Q", blob, i)[0]
            if w == target_va:
                hits.append((vm + i, "abs64"))
            elif (w & MASK48) in want:
                hits.append((vm + i, "base-rel"))

    # 2. direct branches, decoded from raw words
    for vm, fo, fs, s in V.segments(path):
        if s not in EXEC_SEGS:
            continue
        blob = data[fo:fo + fs]
        for off in range(0, len(blob) - 3, 4):
            w = struct.unpack_from("<I", blob, off)[0]
            pc = vm + off
            op = w >> 26
            if op in (0x05, 0x25):                     # B / BL
                tgt = pc + _sext(w & 0x3ffffff, 26) * 4
                if tgt == target_va:
                    hits.append((pc, "B" if op == 0x05 else "BL"))
            elif (w >> 24) == 0x54:                    # B.cond
                tgt = pc + _sext((w >> 5) & 0x7ffff, 19) * 4
                if tgt == target_va:
                    hits.append((pc, "B.cond"))
            elif (w >> 25) == 0x1a:                    # CBZ / CBNZ
                tgt = pc + _sext((w >> 5) & 0x7ffff, 19) * 4
                if tgt == target_va:
                    hits.append((pc, "CBZ"))
            elif (w >> 25) == 0x1b:                    # TBZ / TBNZ
                tgt = pc + _sext((w >> 5) & 0x3fff, 14) * 4
                if tgt == target_va:
                    hits.append((pc, "TBZ"))
    return sorted(set(hits))


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("usage: ptrref.py <kernelcache> <target_va_hex>")
        raise SystemExit(2)
    path = sys.argv[1]
    tgt = int(sys.argv[2], 16)
    refs = code_reference_locations(path, tgt)
    print(f"# {len(refs)} reference(s) to 0x{tgt:x}")
    for loc, kind in refs:
        print(f"  0x{loc:012x}  {kind}")
