#!/usr/bin/env python3
"""name_from_kdk.py — name a stripped iOS kernel function from the macOS KDK.

The 27.0.1 KDK (`kernel.release.t8142`, xnu-13432.1.9~1, 47,920 local symbols) is
one minor revision from the device kernel (`xnu-13432.2.10~2`), so the same source
function compiles to nearly the same instruction mix. This tool:

  1. parses `nm -n` of the KDK kernel into (addr, name) text symbols;
  2. discretes each macOS function (bounded by the next symbol) and keys it by its
     mnemonic histogram;
  3. discretes the iOS function at the requested VA (bounded by the next pacibsp);
  4. ranks candidates by histogram cosine, with an instruction-count prefilter;

and prints the top names with their scores. Exact matches are reported separately.

    ~/pwnenv/bin/python lab/kc/name_from_kdk.py 0xfffffff00a214eac 0xfffffff00a20b788
"""
import argparse
import bisect
import collections
import math
import os
import struct
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import capstone  # noqa: E402
import indirect_calls as IC  # noqa: E402

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
KDK_DIR = "/tmp/kdk270full/KDK.pkg/Payload/System/Library/Kernels"


def mac_syms(path):
    """Code symbols of a kernel/dSYM Mach-O.

    Kernel code lives in `__TEXT_EXEC`, so nm types it 's'/'S' ('other section'),
    not 't'/'T'. Keep s/S/t/T and filter by segment below.
    """
    out = subprocess.run(["nm", "-n", path], capture_output=True, text=True, check=False).stdout
    syms = []
    for line in out.splitlines():
        parts = line.split()
        if len(parts) == 3 and parts[1] in ("T", "t", "S", "s"):
            try:
                syms.append((int(parts[0], 16), parts[2]))
            except ValueError:
                pass
    syms.sort()
    return syms


def hist_of(code, addr):
    h = collections.Counter()
    n = 0
    for ins in MD.disasm(code, addr):
        h[ins.mnemonic] += 1
        n += 1
    return h, n


def cosine(a, b):
    if not a or not b:
        return 0.0
    na = math.sqrt(sum(v * v for v in a.values()))
    nb = math.sqrt(sum(v * v for v in b.values()))
    return sum(v * b.get(k, 0) for k, v in a.items()) / (na * nb)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("vas", nargs="+")
    ap.add_argument("--kernel", default=os.path.join(KDK_DIR, "kernel.release.t8142"),
                    help="plain kernel (instructions)")
    ap.add_argument("--dsym", default=os.path.join(
        KDK_DIR, "kernel.release.t8142.dSYM/Contents/Resources/DWARF/kernel.release.t8142"),
        help="dSYM DWARF binary (local symbol names; no code)")
    ap.add_argument("--ios", default="lab/kc/kernel-24A446.decompressed")
    ap.add_argument("--top", type=int, default=5)
    args = ap.parse_args()

    import va_disasm as _V
    # names come from the dSYM (symbol-only Mach-O); instructions from the plain
    # kernel, whose segments carry the bytes.
    code_segs = [(vm, fo, fs, n) for vm, fo, fs, n in _V.segments(args.kernel)
                 if n in ("__TEXT_EXEC", "__TEXT", "__TEXT_BOOT_EXEC") and fs > 0]
    syms = [x for x in mac_syms(args.dsym)
            if any(vm <= x[0] < vm + fs for vm, fo, fs, n in code_segs)]
    print("KDK kernel %s — %d text symbols" % (os.path.basename(args.kernel), len(syms)))
    data = open(args.kernel, "rb").read()
    # macOS kernel is a plain Mach-O: map vmaddr->fileoff via segments
    import va_disasm as V
    msegs = V.segments(args.kernel)

    def mac_read(va, n):
        for vm, fo, fs, _name in msegs:
            if vm <= va < vm + fs:
                return data[fo + (va - vm):fo + (va - vm) + n]
        return b""

    mac_keys = []
    for i, (a, name) in enumerate(syms):
        end = syms[i + 1][0] if i + 1 < len(syms) else a + 0x400
        size = min(end - a, 0x4000)
        if size < 8:
            continue
        code = mac_read(a, size)
        if len(code) < 8:
            continue
        h, n = hist_of(code, a)
        if n:
            mac_keys.append((n, name, h, a))
    print("macOS functions keyed: %d" % len(mac_keys))

    img = IC.Image(path=args.ios)
    for seg, vm, fo, fs, _s in IC.segments(img.data, img.ks):
        if seg != "__TEXT_EXEC":
            continue
        blob = img.data[fo:fo + fs]
        ents = [vm + k * 4 for k, (w,) in enumerate(struct.iter_unpack("<I", blob)) if w == 0xD503237F]
        for vas in args.vas:
            va = int(vas, 0)
            j = bisect.bisect_right(ents, va) - 1
            entry = ents[j] if j >= 0 else va
            end = ents[j + 1] if j + 1 < len(ents) else entry + 0x2000
            code = blob[entry - vm:end - vm]
            h, n = hist_of(code, entry)
            print("\n== iOS 0x%x (entry 0x%x, %d insns)" % (va, entry, n))
            exact = [m for m in mac_keys if m[0] == n and m[2] == h]
            for m in exact[:3]:
                print("   EXACT mnemonic-multiset match: %s (0x%x)" % (m[1], m[3]))
            cand = [m for m in mac_keys if abs(m[0] - n) <= max(6, int(0.15 * n))]
            scored = sorted(((cosine(h, m[2]), m) for m in cand), key=lambda x: -x[0])
            for s, m in scored[:args.top]:
                print("   %.3f  %-56s insns %d" % (s, m[1], m[0]))
        break
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
