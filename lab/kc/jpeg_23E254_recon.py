#!/usr/bin/env python3
"""Recon for AppleJPEGDriver on the 23E254 (iPhone17,5) stripped kernelcache.

[INPUT]: reads the flat kernelcache.release.iPhone17,5 and decodes chained
         fixup pointers; imports kext_regions/va_of from lab/kext_callers.py.
[OUTPUT]: prints every AppleJPEGDriver section region and candidate
          IOExternalMethodDispatch2022 tables (10 x 0x28-byte entries).
[POS]: host-side static reconnaissance only; no device interaction.
"""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
LAB = os.path.dirname(HERE)
ROOT = os.path.dirname(LAB)
sys.path.insert(0, LAB)

from kext_callers import kext_regions, va_of  # noqa: E402

KB = 0xFFFF_FFF0_0700_4000
KC = os.path.join(ROOT, "lab", "kc", "23E254", "23E254__iPhone17,5",
                  "kernelcache.release.iPhone17,5")


def main():
    data = open(KC, "rb").read()
    print(f"image  : {KC} ({len(data)} bytes)")
    regions = kext_regions(data)
    print(f"regions: {len(regions)} sections")

    jpeg = [r for r in regions if "JPEG" in r[3]]
    print(f"\n== AppleJPEG regions ({len(jpeg)}) ==")
    for fo0, fo1, va, kn, sn in jpeg:
        print(f"  {kn:<40} {sn:<20} va 0x{va:x} fo 0x{fo0:x}..0x{fo1:x} "
              f"sz 0x{fo1-fo0:x}")

    # Sanity: does VA == fileoff + KB hold for every JPEG section?
    print("\n== flat check (va == fileoff + KB) ==")
    ok = True
    for fo0, fo1, va, kn, sn in jpeg:
        if va != fo0 + KB:
            ok = False
            print(f"  MISMATCH {kn} {sn}: va 0x{va:x} vs 0x{fo0+KB:x}")
    print(f"  all JPEG sections flat: {ok}")

    # find candidate 2022 dispatch tables inside JPEG data sections
    print("\n== candidate IOExternalMethodDispatch2022 tables ==")
    for fo0, fo1, va, kn, sn in jpeg:
        if not any(s in sn for s in ("__DATA_CONST", "__const", "__data",
                                     "__DATA", "__TEXT", "__PRELINK")):
            continue
        for e in range(fo0, fo1 - 0x28 * 10, 8):
            if scan_table(data, e, regions):
                tva = va_of(regions, e)[0]
                sels = scan_table(data, e, regions)
                print(f"  TABLE va=0x{tva:x} fo=0x{e:x} in {kn}/{sn}")
                print(f"    shapes in/out = {sels}")


def fixup(word, base=KB):
    """43-bit chained-fixup offset decode -> target VA."""
    return base + (word & ((1 << 43) - 1))


def scan_table(data, fo, regions, want=10):
    """Return list of (scalIn,structIn,scalOut,structOut,async) if *fo* looks
    like a 10-entry 2022 dispatch table, else None."""
    shapes = []
    for i in range(want):
        e = fo + i * 0x28
        fn = struct.unpack_from("<Q", data, e)[0]
        scal_in = struct.unpack_from("<I", data, e + 8)[0]
        st_in = struct.unpack_from("<I", data, e + 0xC)[0]
        scal_out = struct.unpack_from("<I", data, e + 0x10)[0]
        st_out = struct.unpack_from("<I", data, e + 0x14)[0]
        asyn = data[e + 0x18]
        if fn == 0:
            return None
        tgt_fo = fixup(fn) - KB
        if not (0 <= tgt_fo < len(data) - 4):
            return None
        # handler word must be a text instruction (bti c) or a valid stub
        if scal_in > 8 or scal_out > 8:
            return None
        if st_in not in (0, 4, 40, 88, 3488, 4096, 0x1000, 0x184, 0xd78):
            return None
        if st_out not in (0, 4, 88, 3488, 4096, 0x1000):
            return None
        if asyn not in (0, 1):
            return None
        shapes.append((scal_in, st_in, scal_out, st_out, asyn,
                       fixup(fn)))
    return shapes


if __name__ == "__main__":
    main()
