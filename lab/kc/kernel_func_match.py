#!/usr/bin/env python3
"""Reliable changed-function matching for the stripped com.apple.kernel.

Why. `/tmp/sk_kernel.txt` (kskeldiff) aligns functions with a mnemonic-only
skeleton and a global SequenceMatcher; with many duplicate skeletons it
mis-aligns, so relocated-but-identical functions (e.g. `in_multi_detach`, A446
`0xa5c5da8` == B119 `0xa6083f4`) show up as `insert`+`delete` and are mistaken
for changes. A first fix here normalised PC-relative immediates away, but that
key is still far too sensitive: `com.apple.kernel` is rebuilt with shifting
struct layouts and constant pools, and *any* changed immediate word makes the
whole function hash differently, so it reported 12,797 "changed" B functions --
nonsense for a point release.

Method. Split each build with the exact LC_FUNCTION_STARTS boundaries, then key
each function by the **multiset of its instruction mnemonics**. Register names
and immediates are dropped, so relocation, struct-layout drift and constant
churn cannot masquerade as change; a real logic change (a new compare/branch, a
new call, a new load, a new panic) changes the mnemonic multiset. This is the
same invariant the kext differ (`semdiff.py`) uses, applied per function rather
than by global alignment. A function is a *change* only when its key's multiset
count exceeds the other build's count for that key.

Residual blind spot: an edit that swaps one immediate for another without
touching any mnemonic (e.g. `cmp w8,#0x10` -> `cmp w8,#0x20`) is invisible here.
Pair this with `delta_string_fingerprint.py` to catch the added panic/assert
literals such edits usually bring.

Usage: kernel_func_match.py [--json OUT] [--strings]
"""
import argparse
import bisect
import collections
import hashlib
import json
import os
import struct
import sys

import capstone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import funcstarts  # noqa: E402
from arm64_sweep import disasm_all  # noqa: E402

U32 = lambda b, o: struct.unpack_from("<I", b, o)[0]
U64 = lambda b, o: struct.unpack_from("<Q", b, o)[0]
MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = False


try:  # device-identity guard: prints the image id, refuses $KC_EXPECT
    import kcimage
except ImportError:  # a bare copy still runs, without the guard
    kcimage = None

def fileset_entry(data, name):
    off = 32
    for _ in range(U32(data, 16)):
        cmd, size = U32(data, off), U32(data, off + 4)
        if cmd == 0x80000035:
            nm = data[off + 32:off + 96].split(b"\0")[0].decode()
            if nm == name:
                return U64(data, off + 16)
        off += size


def segments(data, koff):
    o = koff + 32
    out = []
    for _ in range(U32(data, koff + 16)):
        cmd, size = U32(data, o), U32(data, o + 4)
        if cmd == 0x19:
            nm = data[o + 8:o + 24].split(b"\0")[0].decode()
            out.append((nm, U64(data, o + 24), U64(data, o + 32),
                        U64(data, o + 40), U64(data, o + 48)))
        o += size
    return out


def mnem_key(code, start):
    """(hash, n_insns) of the multiset of instruction mnemonics."""
    hist = collections.Counter()
    n = 0
    for ins in disasm_all(MD, code, start):
        hist[ins.mnemonic] += 1
        n += 1
    blob = ";".join("%s=%d" % (m, c) for m, c in sorted(hist.items()))
    return hashlib.blake2b(blob.encode(), digest_size=12).hexdigest(), n


def build(path):
    data = open(path, "rb").read()
    _, _, starts = funcstarts.decode(data, "com.apple.kernel")
    starts = sorted(starts)
    koff = fileset_entry(data, "com.apple.kernel")
    segs = segments(data, koff)
    vm, vsz, fo, fsz = next(s[1:] for s in segs if s[0] == "__TEXT_EXEC")
    text = data[fo:fo + fsz]
    funcs = []
    for i, st in enumerate(starts):
        end = starts[i + 1] if i + 1 < len(starts) else st + 0x400
        h, n = mnem_key(text[st - vm: end - vm], st)
        funcs.append((st, end, h, n))
    return funcs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--a", default=os.path.join(HERE, "kernel-24A446.decompressed"))
    ap.add_argument("--b", default=os.path.join(HERE, "kernel-24B119.decompressed"))
    ap.add_argument("--json", default=None)
    ap.add_argument("--strings", action="store_true",
                    help="also print each B-only function's referenced literals")
    args = ap.parse_args()
    if kcimage is not None:
        kcimage.guard_pair(args.a, args.b)

    A = build(args.a)
    B = build(args.b)
    ca = collections.Counter(h for _, _, h, _ in A)
    cb = collections.Counter(h for _, _, h, _ in B)
    # A change is a key whose multiplicity grew on one side.
    only_a = [f for f in A if cb.get(f[2], 0) < ca[f[2]]]
    only_b = [f for f in B if ca.get(f[2], 0) < cb[f[2]]]
    shared = sum(1 for h in ca if h in cb)
    print("A funcs %d   B funcs %d" % (len(A), len(B)))
    print("mnemonic-key unique to A: %d   to B: %d" % (len(only_a), len(only_b)))
    print("mnemonic keys shared A/B: %d" % shared)
    rows = [{"addr": st, "size": end - st, "insns": n} for st, end, h, n in only_b]

    if args.strings:
        from delta_string_fingerprint import KernelStrings
        ks = KernelStrings(args.b)
        for r in rows:
            r["strings"] = ks.fingerprint(r["addr"])
        named = sum(1 for r in rows if r["strings"])
        print("\nB-only functions with >=1 literal: %d / %d" % (named, len(rows)))
        for r in rows:
            if not r["strings"]:
                continue
            print("\n0x%x  (%d insns)" % (r["addr"], r["insns"]))
            for s in r["strings"]:
                print("   | %s" % s)
    else:
        print("\nB-only addrs:")
        for r in rows:
            print("  0x%x  (%d insns)" % (r["addr"], r["insns"]))

    if args.json:
        json.dump({"only_a": [f[0] for f in only_a], "only_b": rows},
                  open(args.json, "w"), indent=1)
        print("\n[written %s]" % args.json)


if __name__ == "__main__":
    main()
