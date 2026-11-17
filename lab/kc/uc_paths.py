#!/usr/bin/env python3
"""Non-externalMethod user-client surface: locate the IOUserClient vtable slots
for clientMemoryForType / setProperties and flag which graphics clients override them.

Method (structural, not string-based):
  1. Take a kext whose __cstring carries the IOUserClient trace string
     "+ UserClient::clientMemoryForType(type: %d)"; xref it by adrp+add to find
     that kext's own clientMemoryForType implementation VA.
  2. Search every "vtable for X" symbol for a slot holding that VA. The slot
     index is then the clientMemoryForType slot (constants are ABI-stable).
  3. Dump that slot (and neighbours) across IOGPU / AGX / IMF / IODP vtables and
     diff against the IOUserClient base vtable to flag real overrides.

Usage:
  uc_paths.py <kernel.decompressed> --string "..."        # step 1+2
  uc_paths.py <kernel.decompressed> --slot 0x..            # step 3
  uc_paths.py <kernel.decompressed> --dump-sym "vtable for X"
"""
__import__('sys').path.append(__import__('os').path.dirname(__import__('os').path.dirname(__import__('os').path.abspath(__file__))))
from arm64_sweep import disasm_all  # noqa: E402

import argparse
import bisect
import json
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kext_callers import kext_regions, va_of            # noqa: E402

BASE = 0xFFFF_FFF0_0700_4000


def u64(buf, off):
    return struct.unpack_from("<Q", buf, off)[0]


class Image:
    def __init__(self, path):
        self.path = path
        self.data = open(path, "rb").read()
        self.regions = kext_regions(self.data)
        for sympath in (path + ".symbols.json",
                        path.replace(".decompressed", "") + ".symbols.json"):
            if os.path.exists(sympath):
                break
        else:
            raise SystemExit(f"no symbols json next to {path}")
        self.syms = sorted((int(a), n) for a, n in json.load(open(sympath)).items())
        self.addrs = [a for a, _ in self.syms]

    def find(self, name):
        for a, n in self.syms:
            if n == name:
                return a
        return None

    def sym_at(self, va, span=0x4000):
        i = bisect.bisect_right(self.addrs, va) - 1
        if i < 0:
            return ""
        d = va - self.syms[i][0]
        return f"{self.syms[i][1]}+{d:#x}" if d <= span else ""

    def vtables(self):
        return [(a, n) for a, n in self.syms if n.startswith("vtable for ")]

    def slots(self, va, n=200):
        fo, kn, sn = va_of(self.regions, None) if False else (None, None, None)
        f = self.fo_of_va(va)
        if f is None:
            return []
        out = []
        for i in range(n):
            tgt = BASE + (u64(self.data, f + i * 8) & 0xFFFFFFFF)
            out.append(tgt)
        return out

    def fo_of_va(self, va):
        for f0, f1, v, kn, sn in self.regions:
            if v <= va < v + (f1 - f0):
                return f0 + (va - v)
        return None

    def region_of_va(self, va):
        for f0, f1, v, kn, sn in self.regions:
            if v <= va < v + (f1 - f0):
                return kn, sn
        return None, None

    def strings_in(self, kext_filter):
        """[(va, text)] of printable strings in matching kexts' __cstring."""
        out = []
        for f0, f1, v, kn, sn in self.regions:
            if sn != "__cstring":
                continue
            if kext_filter and kext_filter.lower() not in kn.lower():
                continue
            blob = self.data[f0:f1]
            p = 0
            for s in blob.split(b"\x00"):
                if len(s) > 6 and all(32 <= c < 127 or c in (9, 10, 13) for c in s):
                    out.append((v + p, s.decode()))
                p += len(s) + 1
        return out

    def xref_adrp_add_fast(self, target, kext_filter=None, back=10):
        """adrp+add/ldr references to a VA, found by arithmetic prefilter.

        A same-page reference is `adrp xD, page(target)` + `add/ldr ...imm=target-page`.
        The `add` immediate is 12 bits, so the encoding is fully determined:
        we prefilter on (opcode, imm12) and only then disassemble the few hits.
        """
        import capstone
        md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
        md.detail = True
        page = target & ~0xFFF
        imm = target - page
        if not (0 <= imm < 0x1000):
            return []
        for base_op, ok in ((0x91000000, True),):   # ADD (immediate) 64-bit
            pass
        hits = []
        for f0, f1, v, kn, sn in self.regions:
            if not sn.endswith("__text"):
                continue
            if kext_filter and kext_filter.lower() not in kn.lower():
                continue
            n = (f1 - f0) // 4
            blob = self.data
            import numpy as np
            w = np.frombuffer(blob, dtype="<u4", offset=f0, count=n)
            cand = np.nonzero(((w & 0xFF800000) == 0x91000000) &
                              (((w >> 10) & 0xFFF) == imm))[0]
            for i in cand.tolist():
                va = v + i * 4
                s = max(f0, f0 + i * 4 - back * 4)
                insns = list(disasm_all(md, blob[s:f0 + i * 4 + 4], v + (s - f0) // 4 * 4))
                for k, ins in enumerate(insns):
                    if ins.address != va or ins.mnemonic != "add" or len(ins.operands) != 3:
                        continue
                    reg = ins.reg_name(ins.operands[1].reg)
                    for bk in range(k - 1, max(-1, k - back), -1):
                        b = insns[bk]
                        if b.mnemonic == "adrp" and b.reg_name(b.operands[0].reg) == reg \
                                and (b.operands[1].imm & 0xFFFFFFFFFFFFFFFF) == page:
                            hits.append((va, kn, sn))
                            break
                    break
        return hits

    def xref_adrp_add(self, target, kext_filter=None, lookahead=6):
        """Find adrp+add references to `target` in __text of matching kexts."""
        import capstone
        md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
        md.detail = True
        hits = []
        for f0, f1, v, kn, sn in self.regions:
            if not sn.endswith("__text"):
                continue
            if kext_filter and kext_filter.lower() not in kn.lower():
                continue
            text = self.data[f0:f1]
            insns = list(disasm_all(md, text, v))
            for i, ins in enumerate(insns):
                if ins.mnemonic != "adrp":
                    continue
                dst = ins.reg_name(ins.operands[0].reg)
                page = ins.operands[1].imm & 0xFFFFFFFFFFFFFFFF
                for j in range(i + 1, min(i + 1 + lookahead, len(insns))):
                    nxt = insns[j]
                    if nxt.mnemonic in ("adrp", "b", "bl", "ret", "br", "blr", "cbz", "cbnz"):
                        break
                    if nxt.mnemonic != "add" or len(nxt.operands) != 3:
                        continue
                    if nxt.reg_name(nxt.operands[1].reg) != dst:
                        continue
                    if (page + nxt.operands[2].imm) & 0xFFFFFFFFFFFFFFFF == target:
                        hits.append((nxt.address, kn, sn))
                    break
        return hits


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("kernel")
    ap.add_argument("--string", help="substring to find in __cstring")
    ap.add_argument("--kext", help="restrict string/xref search to this kext")
    ap.add_argument("--dump-sym", help="dump this vtable symbol's slots")
    ap.add_argument("--slots", default="0:200")
    ap.add_argument("--slot", type=lambda x: int(x, 0), help="dump this byte offset across graphics vtables")
    ap.add_argument("--width", type=int, default=1, help="slots to show around --slot")
    args = ap.parse_args()

    img = Image(args.kernel)
    print(f"kernel {args.kernel}  regions={len(img.regions)}  syms={len(img.syms)}")

    if args.string:
        cands = [(va, s) for va, s in img.strings_in(args.kext) if args.string in s]
        print(f"\n=== strings matching {args.string!r} in {args.kext or 'any kext'}: {len(cands)}")
        for va, s in cands[:10]:
            kn, sn = img.region_of_va(va)
            print(f"  {va:#x}  {kn} {sn}\n      {s[:110]}")
        seen_fn = set()
        for va, s in cands:
            hits = img.xref_adrp_add(va, None)
            for where, kn, sn in hits:
                if where in seen_fn:
                    continue
                seen_fn.add(where)
                print(f"\n  xref to {va:#x} at {where:#x}  ({kn} {sn})")
        return 0

    if args.dump_sym:
        va = img.find(args.dump_sym)
        if va is None:
            print("symbol not found"); return 1
        lo, hi = (int(x, 0) for x in args.slots.split(":"))
        sl = img.slots(va, hi)
        print(f"\n=== {args.dump_sym} @ {va:#x} ({img.region_of_va(va)})")
        for i in range(lo, hi):
            print(f"  slot {i:4d} (+{i*8:#06x})  {sl[i]:#x}  {img.sym_at(sl[i])}")
        return 0

    if args.slot is not None:
        # find graphics user-client vtables
        want = [n for a, n in img.vtables()
                if any(k in n for k in ("IOGPU", "AGX", "IOMobileFramebuffer", "IODisplayPort",
                                        "IOAccelerator", "RTBuddy"))
                and "MetaClass" not in n]
        base_va = img.find("vtable for IOUserClient")
        base = img.slots(base_va, args.slot // 8 + 1)
        offs = list(range(args.slot - args.width * 8, args.slot + args.width * 8 + 1, 8))
        print(f"\n=== slot bytes {[hex(o) for o in offs]} vs vtable for IOUserClient @ {base_va:#x}")
        for n in sorted(want):
            a = img.find(n)
            sl = img.slots(a, args.slot // 8 + args.width + 2)
            parts = []
            for o in offs:
                t = sl[o // 8]
                b = base[o // 8]
                mark = "DIFF" if t != b else "same"
                parts.append(f"+{o:#x}={t:#x}[{mark}] {img.sym_at(t)}")
            print(f"  {n:<52} " + "  ".join(parts))
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
