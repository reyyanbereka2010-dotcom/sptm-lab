#!/usr/bin/env python3
"""Transfer full symbol names from a Kernel Debug Kit kernel onto the OTA
kernelcache of the same build, using the per-function mnemonic-multiset key.

The OTA kernelcache only carries exported symbols, so the changed functions in
the 26.7.1->26.7.2 diff are unnamed.  The matching KDK ships
`kernel.release.t8142.dSYM` whose DWARF binary keeps *local* symbols, i.e. a
name for nearly every function.  The two binaries are different layouts of the
same release kernel, so the same source function compiles to the same mnemonic
multiset on both; matching by that key transfers the KDK name onto the
kernelcache address.

Usage:
  kdk_symbol_keys.py --kdk <KDK kernel.release.*.dSYM/.../kernel.release.*> \
                     --cache <ota kernelcache> [--json OUT]
"""
import argparse
import collections
import hashlib
import json
import os
import struct
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

import capstone  # noqa: E402
import mac_kernel_diff as M  # noqa: E402
from arm64_sweep import disasm_all  # noqa: E402

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = False
U32 = lambda b, o: struct.unpack_from("<I", b, o)[0]
U64 = lambda b, o: struct.unpack_from("<Q", b, o)[0]


def macho_segments(data):
    ncmds = U32(data, 16)
    off = 32
    segs = {}
    for _ in range(ncmds):
        cmd, size = U32(data, off), U32(data, off + 4)
        if cmd == 0x19:
            nm = data[off + 8:off + 24].split(b"\0")[0].decode()
            segs[nm] = (U64(data, off + 24), U64(data, off + 32),
                        U64(data, off + 40), U64(data, off + 48))
        off += size
    return segs


def va_to_off(segs, va):
    for nm, (vm, vs, fo, fs) in segs.items():
        if vm <= va < vm + fs:
            return fo + (va - vm)
    return None


def key_of(code, start):
    h = collections.Counter()
    n = 0
    for ins in disasm_all(MD, code, start):
        h[ins.mnemonic] += 1
        n += 1
    s = ";".join("%s=%d" % (m, c) for m, c in sorted(h.items()))
    return hashlib.blake2b(s.encode(), digest_size=12).hexdigest(), n


def kdk_names(path):
    out = subprocess.run(["nm", "-n", path], capture_output=True, text=True).stdout
    m = {}
    for line in out.splitlines():
        p = line.split()
        if len(p) < 3:
            continue
        try:
            a = int(p[0], 16)
        except ValueError:
            continue
        m.setdefault(a, p[2])
    return m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kdk", required=True, help="KDK kernel.release.* binary (code)")
    ap.add_argument("--kdk-syms", required=True, help="matching dSYM DWARF binary (symbol names)")
    ap.add_argument("--cache", required=True)
    ap.add_argument("--json", default=None)
    ap.add_argument("--min-insns", type=int, default=8)
    ap.add_argument("--rows", default=None, help="only name the a/b addresses in this diff JSON")
    args = ap.parse_args()

    d = open(args.kdk, "rb").read()
    segs = macho_segments(d)
    tx = segs.get("__TEXT_EXEC") or segs["__TEXT"]
    names = kdk_names(args.kdk_syms)
    addrs = sorted(a for a in names if tx[0] <= a < tx[0] + tx[1] + 0x400000)
    print("KDK symbols in text range: %d (of %d)" % (len(addrs), len(names)))
    bykey = collections.defaultdict(set)
    for i, a in enumerate(addrs):
        end = addrs[i + 1] if i + 1 < len(addrs) else tx[0] + tx[1]
        if end - a > 0x8000 or end <= a:
            continue
        o = va_to_off(segs, a)
        if o is None:
            continue
        k, n = key_of(d[o:o + (end - a)], a)
        if n >= args.min_insns:
            bykey[k].add(names[a])
    print("KDK functions keyed: %d (unique keys %d)"
          % (sum(len(v) for v in bykey.values()), len(bykey)))

    funcs, syms = M.build(args.cache)
    print("cache functions: %d" % len(funcs))
    named = {}
    for st, en, k, n, hist in funcs:
        if k in bykey and len(bykey[k]) == 1:
            named[st] = next(iter(bykey[k]))
    print("cache functions named by KDK: %d" % len(named))

    if args.rows:
        rows = json.load(open(args.rows))
        for r in rows:
            na = named.get(r["a"], "?")
            nb = named.get(r["b"], "?") if r["b"] else "-"
            sa = ("%x" % r["a"]) if r["a"] else "-"
            sb = ("%x" % r["b"]) if r["b"] else "-"
            print("%s %-14s %-44s -> %-14s %-44s  %s->%s insns"
                  % (r["kind"], sa, na, sb, nb, r["a_insns"], r["b_insns"]))
    if args.json:
        json.dump({hex(k): v for k, v in named.items()}, open(args.json, "w"), indent=1)
        print("[written %s]" % args.json)


if __name__ == "__main__":
    main()
