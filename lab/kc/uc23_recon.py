#!/usr/bin/env python3
"""Recon helper for the 23E254 app-openable user-client copy audit.

[INPUT]: flat kernelcache.release.iPhone17,5; kext_regions/va_of from
         lab/kext_callers.py.
[OUTPUT]: per requested kext, the section map and every chained-pointer run
          (stride 0x18/0x20/0x28/0x30) whose first word decodes into the kext's
          own __text; also locates class-name strings.
[POS]: host-side static recon; no device interaction.
"""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
LAB = os.path.dirname(HERE)
ROOT = os.path.dirname(LAB)
sys.path.insert(0, LAB)
from kext_callers import kext_regions  # noqa: E402

KB = 0xFFFF_FFF0_0700_4000
KC = os.path.join(ROOT, "lab", "kc", "23E254", "23E254__iPhone17,5",
                  "kernelcache.release.iPhone17,5")
data = open(KC, "rb").read()
regions = kext_regions(data)


def u32(o):
    return struct.unpack_from("<I", data, o)[0]


def u64(o):
    return struct.unpack_from("<Q", data, o)[0]


def dec(o):
    return KB + (u64(o) & 0xFFFFFFFF)


def kext_sections(kn):
    return [(f0, f1, va, sn) for f0, f1, va, k, sn in regions if k == kn]


def text_range(kn):
    lo = hi = None
    for f0, f1, va, sn in kext_sections(kn):
        if sn.endswith("__text") or sn in ("__auth_stubs",):
            lo = f0 if lo is None else min(lo, f0)
            hi = f1 if hi is None else max(hi, f1)
    return lo, hi


def show(kn):
    secs = kext_sections(kn)
    print(f"\n##### {kn} ({len(secs)} sections)")
    for f0, f1, va, sn in sorted(secs):
        print(f"  {sn:<18} fo 0x{f0:08x}..0x{f1:08x}  va 0x{va:016x}  sz 0x{f1-f0:x}")
    tlo, thi = text_range(kn)
    print(f"  text fo 0x{tlo:x}..0x{thi:x}")
    # chained pointer runs
    for stride in (0x18, 0x20, 0x28, 0x30):
        for f0, f1, va, sn in sorted(secs):
            if sn.endswith("__text") or sn.startswith("__auth"):
                continue
            off = f0
            while off + stride * 3 <= f1:
                run = 0
                while off + stride * (run + 1) <= f1:
                    tfo = u64(off + stride * run) & 0xFFFFFFFF
                    if not (tlo <= tfo < thi):
                        break
                    run += 1
                if run >= 3:
                    tva = va + (off - f0)
                    print(f"  TABLE? stride 0x{stride:x} @ va 0x{tva:x} ({sn}) entries={run}")
                    for k in range(run):
                        e = off + stride * k
                        tfo = u64(e) & 0xFFFFFFFF
                        fn = KB + tfo
                        extra = " ".join(f"{u32(e+8+4*j):#x}" for j in range((stride - 8)//4))
                        print(f"      sel {k:3d} fn 0x{fn:x} u32[{extra}]")
                    off += stride * run
                else:
                    off += 8
    # class-name strings
    for f0, f1, va, sn in sorted(secs):
        if not (sn in ("__cstring", "__const") and f1 > f0):
            continue
        blob = data[f0:f1]
        for name in (kn.split(".")[-1],):
            i = 0
            while True:
                j = blob.find(name.encode(), i)
                if j < 0:
                    break
                s = blob[j:blob.find(b"\x00", j)]
                print(f"  str@{va+j:#x} {sn}: {s[:80]!r}")
                i = j + 1
                if i > len(blob):
                    break


if __name__ == "__main__":
    for kn in sys.argv[1:]:
        show(kn)
