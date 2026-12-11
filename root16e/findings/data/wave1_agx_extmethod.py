#!/usr/bin/env python3
"""wave1_agx_extmethod.py — locate the external-method dispatch table(s) of the
app-openable accelerator user client `AGXDeviceUserClient` (com.apple.AGXG17P)
on the 23E254 iPhone17,5 kernelcache.

Method: recover every adrp+add data reference from AGXG17P __text, then test the
target as a legacy `IOExternalMethod` table (stride 0x30: object@0, func@8,
flags@0x18, count0@0x20, count1@0x28) or an `IOExternalMethodDispatch2022` table
(stride 0x28: func@0, scalarIn@8, structIn@0xc, scalarOut@0x10, structOut@0x14,
async@0x18). chained-fixup decode: decoded_va = KC_BASE + u32(word).

[INPUT]: kernelcache.release.iPhone17,5 (23E254); kext_callers.kext_regions.
[OUTPUT]: candidate table VAs + decoded entries; the externalMethod reader VA.
[POS]: host-only recon for root16e lead 2 (AGX index guard) whole-table audit.
"""
import os
import struct
import sys
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN
from capstone.arm64 import ARM64_OP_IMM, ARM64_OP_REG, ARM64_OP_MEM

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "lab"))
from kext_callers import kext_regions  # noqa: E402

KC = os.path.join(REPO, "lab", "kc", "23E254", "23E254__iPhone17,5",
                  "kernelcache.release.iPhone17,5")
BASE = 0xFFFFFFF007004000
KEXT = "com.apple.AGXG17P"
data = open(KC, "rb").read()
regs = kext_regions(data)


def reg_of(va):
    for f0, f1, v, kn, sn in regs:
        if v <= va < v + (f1 - f0):
            return f0 + (va - v), kn, sn
    return None, None, None


def u32(va):
    o, _, _ = reg_of(va)
    if o is None:
        return None
    return struct.unpack_from("<I", data, o)[0]


def u64(va):
    o, _, _ = reg_of(va)
    if o is None:
        return None
    return struct.unpack_from("<Q", data, o)[0]


def dec(va):
    w = u32(va)
    return None if w is None else BASE + (w & 0xFFFFFFFF)


def is_text(va):
    if va is None:
        return False
    _, kn, sn = reg_of(va)
    return sn is not None and sn.endswith("__text")


def nm(va):
    o, kn, sn = reg_of(va)
    if o is None:
        return "?"
    return f"{kn.split('.')[-1]}/{sn}+0x{va - (va - (o - (o - (va - (va)))))}"


def name(va):
    for f0, f1, v, kn, sn in regs:
        if v <= va < v + (f1 - f0):
            return f"{kn.split('.')[-1]}/{sn}+0x{va - v:x}"
    return "?not-in-image"


def sx(v, bits):
    m = 1 << (bits - 1)
    return (v ^ m) - m


def adrp_refs():
    """every adrp+add pair in AGXG17P __text -> (target_va, insn_pc)."""
    text = [(f0, f1, v) for f0, f1, v, kn, sn in regs
            if kn == KEXT and sn == "__text"]
    out = {}
    for f0, f1, v in text:
        blob = data[f0:f1]
        i = 0
        while i + 4 <= len(blob):
            pc = v + i
            w = struct.unpack_from("<I", blob, i)[0]
            if (w & 0x9F000000) == 0x90000000:  # adrp
                rd = w & 0x1F
                imm = (((w >> 5) & 0x7FFFF) << 2) | ((w >> 29) & 3)
                if imm & (1 << 20):
                    imm -= 1 << 21
                page = (pc & ~0xFFF) + (imm << 12)
                for j in range(i + 4, min(i + 28, len(blob) - 3), 4):
                    w2 = struct.unpack_from("<I", blob, j)[0]
                    if (w2 & 0x9F000000) == 0x90000000:
                        break
                    if (w2 & 0xFC000000) in (0x94000000, 0x14000000):
                        break
                    if (w2 & 0xFF800000) == 0x91000000 and (w2 & 0x1F) == rd:
                        i12 = (w2 >> 10) & 0xFFF
                        if (w2 >> 22) & 1:
                            i12 <<= 12
                        tgt = page + i12
                        for df0, df1, dv, kn, sn in regs:
                            if kn == KEXT and sn in ("__const", "__data") and \
                                    dv <= tgt < dv + (df1 - df0):
                                out.setdefault(tgt, []).append(pc)
                        break
            i += 4
    return out


def test_legacy(tgt, maxn=64):
    # A legacy table may contain null (unimplemented) holes: the dispatcher
    # range-checks the selector and returns kIOReturnUnsupported when func==0.
    # Allow up to two consecutive null entries as holes; stop after three.
    rows = []
    holes = 0
    for k in range(maxn):
        base = tgt + k * 0x30
        f = dec(base + 8)
        obj = dec(base)
        fl = u32(base + 0x18)
        c0 = u32(base + 0x20)
        c1 = u32(base + 0x28)
        if fl is None:
            break
        valid = (is_text(f) and not is_text(obj) and fl < 0x100 and
                 ((c0 is not None and (c0 < 0x80000 or c0 == 0xffffffff)) and
                  (c1 is not None and (c1 < 0x80000 or c1 == 0xffffffff))))
        if valid:
            holes = 0
            rows.append((k, f, obj, fl, c0, c1))
        else:
            null = (f == BASE and fl == 0 and c0 == 0 and c1 == 0)
            if null and holes < 2 and rows:
                holes += 1
                rows.append((k, 0, obj, fl, c0, c1))
                continue
            break
    return rows


def test_2022(tgt, maxn=64):
    rows = []
    for k in range(maxn):
        base = tgt + k * 0x28
        f = dec(base)
        si = u32(base + 8)
        sin = u32(base + 0xc)
        so = u32(base + 0x10)
        sout = u32(base + 0x14)
        asyn = u32(base + 0x18)
        if f is None or si is None or sout is None:
            break
        if not (is_text(f) and max(si, sin, so, sout) < 0x80000 and asyn < 0x100):
            break
        rows.append((k, f, si, sin, so, sout, asyn))
    return rows


if __name__ == "__main__":
    refs = adrp_refs()
    print(f"AGXG17P adrp+add data refs: {len(refs)}")
    for tgt in sorted(refs):
        leg = test_legacy(tgt)
        t22 = test_2022(tgt)
        if len(leg) >= 3 or len(t22) >= 3:
            print(f"\n== candidate 0x{tgt:x} ({name(tgt)}) refs={len(refs[tgt])} "
                  f"legacy30={len(leg)} t2022={len(t22)}")
            for (k, f, obj, fl, c0, c1) in leg:
                print(f"   sel {k:2d} func 0x{f:x} obj 0x{obj:x} flags=0x{fl:x} "
                      f"c0=0x{0xffffffff if c0==0xffffffff else c0:x} "
                      f"c1=0x{0xffffffff if c1==0xffffffff else c1:x}")
            for (k, f, si, sin, so, sout, asyn) in t22:
                print(f"   2022 sel {k:2d} fn 0x{f:x} sIn={si} stIn=0x{sin:x} "
                      f"sOut={so} stOut=0x{sout:x} async={asyn}")
