#!/usr/bin/env python3
"""Walk LC_DYLD_CHAINED_FIXUPS in a prelinked kernelcache and resolve every
rebase pointer to its target VA.

[INPUT]: depends on dart_kext_analyze.find_fileset_entries for per-kext
         mach_header file offsets, and on the standard dyld chained-fixup
         wire format (dyld_chained_fixups_header / starts_in_image /
         starts_in_segment).
[OUTPUT]: iter_fixups(data) -> (loc_va, target_low, fmt, is_bind) per pointer;
          refs_to(data, target_va) -> [(loc_va, kext)] matching that target.
[POS]: the missing primitive behind lab/kc/*: kext data pointers in this
       kernelcache are chained-fixup encoded, so raw 8-byte and adrp+add scans
       both return zero. This module is the only reliable way to answer "who
       points at function X / which vtable holds slot Y".
       WARNING (2026-12-13): over iOS 27 kernelcaches this module is a silent
       no-op. Those filesets carry no LC_DYLD_CHAINED_FIXUPS at all, and the
       constant below (0x80000035) is not even the real value (0x80000034). Use
       lab/kc/ptrref.py instead; it decodes the actual PAC-signed base-relative
       encoding these images use.
"""
import struct
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

LC_DYLD_CHAINED_FIXUPS = 0x80000035
MASK36 = (1 << 36) - 1
MASK32 = (1 << 32) - 1


def u32(b, o):
    return struct.unpack_from("<I", b, o)[0]


def u64(b, o):
    return struct.unpack_from("<Q", b, o)[0]


def _entries(data):
    from dart_kext_analyze import find_fileset_entries
    return find_fileset_entries(data)


def _kext_segments(data, mh):
    """[(file_off, file_end, va, sectname)] for one embedded mach-O."""
    out = []
    off = mh + 32
    for _ in range(u32(data, mh + 16)):
        cmd, size = u32(data, off), u32(data, off + 4)
        if cmd == 0x19:
            for s in range(u32(data, off + 64)):
                so = off + 72 + s * 80
                sn = data[so:so + 16].rstrip(b"\x00").decode("latin-1")
                va = u64(data, so + 32)
                sz = u64(data, so + 40)
                fo = u32(data, so + 48)
                if sz and fo:
                    out.append((fo, fo + sz, va, sn))
        off += size
    return out


def _fixup_cmd(data, mh):
    off = mh + 32
    for _ in range(u32(data, mh + 16)):
        cmd, size = u32(data, off), u32(data, off + 4)
        if cmd == LC_DYLD_CHAINED_FIXUPS:
            return u32(data, off + 8), u32(data, off + 12)   # dataoff, datasize
        off += size
    return None, None


def iter_fixups(data, verbose=False):
    """Yield (loc_va, target_low36, pointer_format, is_bind, kext_name)."""
    for mh, mh_va, name in _entries(data):
        if u32(data, mh) != 0xFEEDFACF:
            continue
        dataoff, datasize = _fixup_cmd(data, mh)
        if dataoff is None:
            continue
        # dataoff may be image-absolute or kext-relative; pick the one that
        # lands on a plausible chained_fixups_header.
        base = None
        for cand in (dataoff, mh + dataoff):
            if 0 < cand < len(data) - 28 and u32(data, cand) == 0:
                base = cand
                break
        if base is None:
            if verbose:
                print(f"  [skip] {name}: fixups dataoff {dataoff:#x} unresolvable")
            continue
        starts = base + u32(data, base + 4)
        seg_count = u32(data, starts)
        segs = _kext_segments(data, mh)
        for si in range(seg_count):
            so = u32(data, starts + 4 + si * 4)
            if so == 0:
                continue
            sp = starts + so
            page_size = struct.unpack_from("<H", data, sp + 4)[0]
            pfmt = struct.unpack_from("<H", data, sp + 6)[0]
            seg_off = u64(data, sp + 8)
            page_count = struct.unpack_from("<H", data, sp + 20)[0]
            for p in range(page_count):
                ps = struct.unpack_from("<H", data, sp + 22 + p * 2)[0]
                if ps == 0xFFFF:
                    continue
                loc = seg_off + p * page_size + ps
                for _guard in range(page_size * 512):
                    if loc + 8 > len(data):
                        break
                    raw = u64(data, loc)
                    if pfmt in (1, 7):        # ARM64E / ARM64E_OFFSET
                        nxt = (raw >> 51) & 0x7FF
                        bind = (raw >> 62) & 1
                        auth = (raw >> 63) & 1
                        tgt = raw & (MASK32 if auth else MASK36)
                    elif pfmt in (2, 6):      # PTR_64 / PTR_64_OFFSET
                        nxt = (raw >> 51) & 0xFFF
                        bind = (raw >> 63) & 1
                        auth = 0
                        tgt = raw & MASK36
                    else:
                        break
                    loc_va = None
                    for f0, f1, va, sn in segs:
                        if f0 <= loc < f1:
                            loc_va = va + (loc - f0)
                            break
                    if loc_va is not None:
                        yield loc_va, tgt, pfmt, bind, name
                    if nxt == 0:
                        break
                    loc += nxt * 4 if pfmt in (2, 6) else nxt * 8
                    if pfmt in (1, 7):
                        loc += 0
                    # ARM64E next is in 8-byte units, PTR_64 next in 4-byte units


def refs_to(data, target_va, verbose=False):
    t_low = target_va & MASK36
    t_low32 = target_va & MASK32
    out = []
    for loc_va, tgt, pfmt, bind, name in iter_fixups(data, verbose=verbose):
        if bind:
            continue
        if tgt == t_low or tgt == t_low32:
            out.append((loc_va, name, pfmt))
    return out


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("usage: fixup_walk.py <kernelcache> <target-va-hex>")
        raise SystemExit(2)
    blob = open(sys.argv[1], "rb").read()
    target = int(sys.argv[2], 0)
    hits = refs_to(blob, target, verbose=True)
    print(f"fixup refs to {target:#x}: {len(hits)}")
    for loc, name, fmt in hits:
        print(f"   {loc:#x}  fmt={fmt}  in {name}")
