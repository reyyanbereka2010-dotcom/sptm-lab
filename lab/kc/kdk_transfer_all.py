#!/usr/bin/env python3
"""kdk_transfer_all.py — bulk name transfer from the 27.0.1 KDK onto 24A446.

Both sides are keyed by the multiset of instruction mnemonics per function. The
KDK (kernel.release.t8142, xnu-13432.1.9~1) is one minor revision from the device
(xnu-13432.2.10~2), so unchanged source functions collide exactly; changed ones do
not, and are reported as unmatched rather than guessed.

Names come from the dSYM (symbol-only Mach-O); instructions from the plain kernel.

    ~/pwnenv/bin/python lab/kc/kdk_transfer_all.py [--json OUT]
"""
import argparse
import bisect
import collections
import json
import os
import struct
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import capstone  # noqa: E402
import indirect_calls as IC  # noqa: E402
import va_disasm as V  # noqa: E402

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
KDK = "/tmp/kdk270full/KDK.pkg/Payload/System/Library/Kernels"
IOS = "lab/kc/kernel-24A446.decompressed"
PACIBSP = 0xD503237F


def mac_symbols(dsym, plain):
    segs = V.segments(plain)
    code = [(vm, fo, fs, n) for vm, fo, fs, n in segs
            if n in ("__TEXT_EXEC", "__TEXT", "__TEXT_BOOT_EXEC") and fs > 0]
    out = subprocess.run(["nm", "-n", dsym], capture_output=True, text=True, check=False).stdout
    syms = []
    for line in out.splitlines():
        p = line.split()
        if len(p) == 3 and p[1] in "tTsS":
            a = int(p[0], 16)
            if any(vm <= a < vm + fs for vm, fo, fs, n in code):
                syms.append((a, p[2]))
    syms.sort()
    return syms, segs, code


def key_of(code, addr):
    h = collections.Counter()
    n = 0
    for ins in MD.disasm(code, addr):
        h[ins.mnemonic] += 1
        n += 1
    return (n, tuple(sorted(h.items())))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="lab/tmp_work/kdk_names_24A446.json")
    args = ap.parse_args()

    dsym = os.path.join(KDK, "kernel.release.t8142.dSYM/Contents/Resources/DWARF/kernel.release.t8142")
    plain = os.path.join(KDK, "kernel.release.t8142")
    syms, segs, _code = mac_symbols(dsym, plain)
    data = open(plain, "rb").read()

    def rd(va, n):
        for vm, fo, fs, _n in segs:
            if vm <= va < vm + fs:
                return data[fo + (va - vm):fo + (va - vm) + n]
        return b""

    mac = {}
    for i, (a, name) in enumerate(syms):
        end = syms[i + 1][0] if i + 1 < len(syms) else a + 0x400
        size = min(end - a, 0x4000)
        if size < 8:
            continue
        k = key_of(rd(a, size), a)
        if k[0]:
            mac.setdefault(k, []).append(name)
    print("macOS functions keyed: %d (distinct keys %d)" % (sum(len(v) for v in mac.values()), len(mac)))

    img = IC.Image(path=IOS)
    for seg, vm, fo, fs, _s in IC.segments(img.data, img.ks):
        if seg != "__TEXT_EXEC":
            continue
        blob = img.data[fo:fo + fs]
        ents = [vm + k * 4 for k, (w,) in enumerate(struct.iter_unpack("<I", blob)) if w == PACIBSP]
        named, ambiguous, unnamed = {}, 0, 0
        for i, e in enumerate(ents):
            end = ents[i + 1] if i + 1 < len(ents) else e + 0x400
            k = key_of(blob[e - vm:end - vm], e)
            if not k[0]:
                continue
            cand = mac.get(k)
            if not cand:
                unnamed += 1
            elif len(cand) == 1:
                named[hex(e)] = cand[0]
            else:
                ambiguous += 1
        print("iOS functions: %d | named %d | ambiguous %d | unmatched %d"
              % (len(ents), len(named), ambiguous, unnamed))
        os.makedirs(os.path.dirname(args.json), exist_ok=True)
        json.dump(named, open(args.json, "w"), indent=0)
        print("wrote %s" % args.json)
        for tgt in ("0xfffffff00a21d968", "0xfffffff00a214eac", "0xfffffff00a20b788"):
            print("  %s -> %s" % (tgt, named.get(tgt, "(unmatched)")))
        break
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
