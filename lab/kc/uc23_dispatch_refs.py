#!/usr/bin/env python3
"""Find every IOExternalMethodDispatch2022 table on 23E254 by locating the
`externalMethod` overrides that tail-call the shared 2022 dispatcher.

[INPUT]: flat kernelcache.release.iPhone17,5; kext_regions/va_of.
[OUTPUT]: for each caller of the 2022 dispatcher VA, the `adrp/add` table
          pointer, the `mov w4,#N` entry count, and the owning kext.
[POS]: host-side static recon; no device interaction.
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
data = open(KC, "rb").read()
regions = kext_regions(data)

# 2022 dispatcher (from the JPEG audit)
DISPATCHER = 0xFFFF_FFF0_0AE2_E2C0


def u32(o):
    return struct.unpack_from("<I", data, o)[0]


def br_targets(target):
    hits = []
    for f0, f1, va, kn, sn in regions:
        if not (sn.endswith("__text") or sn in ("__auth_stubs",)):
            continue
        for o in range(f0, f1 - 3, 4):
            w = u32(o)
            op = w & 0xFC000000
            if op not in (0x94000000, 0x14000000):
                continue
            off = w & 0x03FFFFFF
            if off & 0x02000000:
                off -= 0x04000000
            pc = va + (o - f0)
            if pc + (off << 2) == target:
                hits.append((o, pc, kn, sn, "bl" if op == 0x94000000 else "b"))
    return hits


def adrp_add(fo, va, back=0x60):
    """Recover adrp+add base into a data pointer near instruction fo."""
    out = []
    for o in range(fo - back, fo + 8, 4):
        if o < 0:
            continue
        w = u32(o)
        # adrp
        if (w & 0x9F000000) == 0x90000000:
            rd = w & 0x1F
            immlo = (w >> 29) & 3
            immhi = (w >> 5) & 0x7FFFF
            imm = (immhi << 2) | immlo
            if imm & (1 << 20):
                imm -= 1 << 21
            pva = va + (o - 0)  # placeholder
            page = ((pva) & ~0xFFF) + (imm << 12)
            # what follows?
            for o2 in range(o + 4, o + 24, 4):
                w2 = u32(o2)
                if (w2 & 0xFF800000) == 0x91000000 and (w2 & 0x1F) == rd:
                    i12 = (w2 >> 10) & 0xFFF
                    sh = (w2 >> 22) & 1
                    if sh:
                        i12 <<= 12
                    out.append(page + i12)
    return out


if __name__ == "__main__":
    hits = br_targets(DISPATCHER)
    print(f"callers/branches to 2022 dispatcher 0x{DISPATCHER:x}: {len(hits)}")
    # need pc-relative adrp: recompute using actual pc
    for fo, pc, kn, sn, kind in hits:
        w = u32(fo)
        # recover table by re-doing adrp with correct pc
        found = []
        for o in range(fo - 0x40, fo, 4):
            ww = u32(o)
            if (ww & 0x9F000000) != 0x90000000:
                continue
            rd = ww & 0x1F
            immlo = (ww >> 29) & 3
            immhi = (ww >> 5) & 0x7FFFF
            imm = (immhi << 2) | immlo
            if imm & (1 << 20):
                imm -= 1 << 21
            pc2 = pc + (o - fo)
            page = (pc2 & ~0xFFF) + (imm << 12)
            for o2 in range(o + 4, fo + 8, 4):
                w2 = u32(o2)
                if (w2 & 0xFF800000) == 0x91000000 and (w2 & 0x1F) == rd:
                    i12 = (w2 >> 10) & 0xFFF
                    found.append(page + i12)
                    break
        print(f"  {kind} @ va 0x{pc:x} {kn} {sn}  tablecand={[hex(x) for x in found]}")
