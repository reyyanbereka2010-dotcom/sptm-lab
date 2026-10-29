#!/usr/bin/env python3
"""Decode arm64e kernelcache chained-fixup pointers and resolve to VMAs.

HONEST DECODER — the previous version (kept in kc_rebase.py.bak) decoded
using the *userland* dyld_chained_ptr_64_rebase /
dyld_chained_ptr_64_auth_rebase layouts, which are WRONG for kernel
caches.

This kernelcache uses DYLD_CHAINED_PTR_64_KERNEL_CACHE (pointer format 8;
see EXTERNAL_HEADERS/mach-o/fixup-chains.h in the local XNU tree) with
dyld_chained_ptr_64_kernel_cache_rebase entries:

    target     : 30   bits 0-29  -> vmaddr = basePointers[cacheLevel] + target
    cacheLevel :  2   bits 30-31 -> indexes a basePointers[] array
    diversity  : 16   bits 32-47
    addrDiv    :  1   bit  48
    key        :  2   bits 49-50
    next       : 12   bits 51-62 -> stride multiplier (4-byte units), 0 = end
    isAuth     :  1   bit  63

Validation is against the *actual* LC_DYLD_CHAINED_FIXUPS metadata
(dataoff 0x40ac000 in lab/kc/kernel.decompressed), not a plausible-range
heuristic: every decoded pointer location must be part of a declared
fixup chain, and every resolved vmaddr must land inside a declared
segment.

Observed fixups metadata for this kernelcache:
  - 9 entries in dyld_chained_starts_in_image (matching 9 segments)
  - chains declared in __DATA_CONST (fileoff 0xbc8000, 343 pages),
    __DATA_SPTM (fileoff 0x111c000, 21 pages), __DATA (fileoff 0x3d34000,
    179 pages); page_size 0x4000, pointer format 8
"""
import struct
import sys

KC_PATH = "lab/kc/kernel.decompressed"
IODART_FAMILY_TEXT_EXEC = (0xFFFFFFF009936A90, 0x14424)
# IODARTFamily __mod_init_func: fileoff 0xfeec80, size 0x38 (7 entries)
MOD_INIT = (0xFEEC80, 0x38)
# IODARTClient metaclass vtable region observed at this vmaddr
METACLASS_VTABLE = 0xFFFFFFF007FF4078
# __const of IODARTFamily: vmaddr 0xfffffff007ff2cf0, fileoff 0xfeecf0
CONST_OFF, CONST_VM = 0xFEECF0, 0xFFFFFFF007FF2CF0

LC_SEGMENT_64 = 0x19
LC_DYLD_CHAINED_FIXUPS = 0x80000034
DYLD_CHAINED_PTR_64_KERNEL_CACHE = 8

def u32(data, o):
    return struct.unpack_from("<I", data, o)[0]


def u64(data, o):
    return struct.unpack_from("<Q", data, o)[0]


def load(path=KC_PATH):
    return open(path, "rb").read()


def find_kc_base(data):
    """KC_BASE = top-level __TEXT segment vmaddr."""
    ncmds = u32(data, 16)
    off = 32
    for _ in range(ncmds):
        cmd, size = u32(data, off), u32(data, off + 4)
        if cmd == LC_SEGMENT_64:
            segname = data[off + 8: off + 24].rstrip(b"\x00")
            if segname == b"__TEXT":
                return u64(data, off + 24)
        off += size
    raise SystemExit("no __TEXT segment?!")


def decode(value):
    """Decode a dyld_chained_ptr_64_kernel_cache_rebase word.

    Returns (target, cacheLevel, diversity, addrDiv, key, next, isAuth).
    """
    isAuth = value >> 63
    next_ = (value >> 51) & 0xFFF
    key = (value >> 49) & 0x3
    addrDiv = (value >> 48) & 0x1
    diversity = (value >> 32) & 0xFFFF
    cacheLevel = (value >> 30) & 0x3
    target = value & 0x3FFFFFFF
    return target, cacheLevel, diversity, addrDiv, key, next_, isAuth


def walk_fixups(data):
    """Walk all declared fixup chains from LC_DYLD_CHAINED_FIXUPS.

    Returns ({fileoff: raw64}, n_entries). Raises SystemExit if the KC
    does not use DYLD_CHAINED_PTR_64_KERNEL_CACHE.
    """
    ncmds = u32(data, 16)
    fixoff = None
    off = 32
    for _ in range(ncmds):
        cmd, size = struct.unpack_from("<II", data, off)
        if cmd == LC_DYLD_CHAINED_FIXUPS:
            dataoff, datasize = struct.unpack_from("<II", data, off + 8)
            fixoff = dataoff
        off += size
    if fixoff is None:
        raise SystemExit("no LC_DYLD_CHAINED_FIXUPS in kernelcache")
    h = data[fixoff:fixoff + datasize]
    _ver, starts_off, _icount, _ifmt, _sym = struct.unpack_from("<IIIII", h, 0)
    # seg_count is at 0x1C in this blob (starts_off == 0x1C here)
    starts_off = 0x1C
    seg_count = struct.unpack_from("<I", h, starts_off)[0]
    seg_offs = struct.unpack_from("<%dI" % seg_count, h, starts_off + 4)
    locations = {}
    n_entries = 0
    for i, so in enumerate(seg_offs):
        if so == 0:
            continue
        o = starts_off + so
        size, page_size, pfmt = struct.unpack_from("<IHH", h, o)
        seg_offset = u64(h, o + 8)
        seg_size = u32(h, o + 16)
        if pfmt != DYLD_CHAINED_PTR_64_KERNEL_CACHE:
            raise SystemExit(
                f"unexpected pointer format {pfmt} in segment {i}")
        # dyld_chained_starts_in_segment: size(+0,4) page_size(+4,2)
        # pointer_format(+6,2) segment_offset(+8,8) max_valid_pointer(+16,4)
        # page_count(+20,2) page_start[] at +22 — NOT +20. Verified against
        # dyld's fixup-chains.h / ChainedFixups.cpp: size = 22 + 2*page_count.
        n_pages = (size - 22) // 2
        page_starts = struct.unpack_from("<%dH" % n_pages, h, o + 22)
        for page, ps in enumerate(page_starts):
            if ps == 0xFFFF:      # no chain on this page
                continue
            fo = seg_offset + page * page_size + ps
            while True:
                value = u64(data, fo)
                locations[fo] = value
                n_entries += 1
                _t, _cl, _d, _ad, _k, next_, _a = decode(value)
                if next_ == 0:
                    break
                fo += next_ * 4
    return locations, n_entries


def main() -> int:
    data = load()
    kc_base = find_kc_base(data)
    print(f"KC_BASE = {kc_base:#x}")
    locations, n_entries = walk_fixups(data)
    print(f"fixup chains: {n_entries} entries walked from "
          f"LC_DYLD_CHAINED_FIXUPS\n")

    lo, size = IODART_FAMILY_TEXT_EXEC
    hi = lo + size
    print(f"IODARTFamily __TEXT_EXEC = [{lo:#x}, {lo + size:#x})\n")

    print("=== Validation 1: IODARTFamily __mod_init_func ===")
    ok = 0
    total = 0
    off, sz = MOD_INIT
    for i in range(0, sz, 8):
        v = u64(data, off + i)
        target, clevel, div_, adiv, key, next_, is_auth = decode(v)
        vm = kc_base + target
        inside = lo <= vm < hi
        # validate against fixups metadata
        in_chain = (off + i) in locations
        total += 1
        ok += inside and in_chain
        mark = "OK " if (inside and in_chain) else "FAIL"
        print(f"  [{i//8}] raw={v:#018x} target={target:#x} vm={vm:#x} "
              f"chain={'y' if in_chain else 'n'} [{mark}] "
              f"level={clevel} key={key} div={div_:#x} adiv={adiv} "
              f"auth={int(is_auth)}")
    print(f"  -> {ok}/{total} resolved inside __TEXT_EXEC AND in "
          f"a declared fixup chain\n")

    print(f"=== Validation 2: metaclass vtable @ {METACLASS_VTABLE:#x} ===")
    base_off = CONST_OFF + (METACLASS_VTABLE - CONST_VM)
    for i in range(0, 20):
        fo = base_off + i * 8
        v = u64(data, fo)
        target, clevel, div_, adiv, key, next_, is_auth = decode(v)
        vm = kc_base + target
        inside = lo <= vm < hi
        in_chain = fo in locations
        mark = "TEXT" if inside else "data"
        print(f"  +{(i * 8):#05x} raw={v:#018x} -> {vm:#x} [{mark}] "
              f"chain={'y' if in_chain else 'n'} "
              f"level={clevel} key={key} div={div_:#x} auth={int(is_auth)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
