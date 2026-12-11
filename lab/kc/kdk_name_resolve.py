#!/usr/bin/env python3
"""Resolve specific macOS-KDK symbol names to iOS 24A446 VAs by mnemonic key.

Builds the iOS com.apple.kernel function key map (kernel_func_match.build),
keys each requested KDK symbol's byte range the same way, and prints the iOS
VA(s) whose key matches. Ambiguity is reported, never silently resolved.

Usage:
  kdk_name_resolve.py <kdksyms.txt> <kdk.bin> <ios.decompressed> name [name ...]
"""
import collections
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

import kernel_func_match as KF   # noqa: E402
import kdk_symbol_keys as KK     # noqa: E402


def load_kdk_names(sympath):
    names = {}
    for line in open(sympath):
        p = line.split()
        if len(p) < 3:
            continue
        try:
            a = int(p[0], 16)
        except ValueError:
            continue
        names.setdefault(a, p[2])
    return names


def main():
    sympath, kdkbin, iosbin = sys.argv[1], sys.argv[2], sys.argv[3]
    want = sys.argv[4:]
    d = open(kdkbin, "rb").read()
    segs = KK.macho_segments(d)
    names = load_kdk_names(sympath)
    addrs = sorted(names)

    print("building iOS key map ...", file=sys.stderr)
    ios = KF.build(iosbin)
    bykey = collections.defaultdict(list)
    for st, en, h, n in ios:
        bykey[h].append((st, en, n))
    print("ios funcs %d distinct keys %d" % (len(ios), len(bykey)), file=sys.stderr)

    for w in want:
        hits = [a for a in addrs if names[a] == w]
        if not hits:
            # try suffix match
            hits = [a for a in addrs if w in names[a]]
        if not hits:
            print(f"{w}: NOT FOUND in kdk syms")
            continue
        for a in hits[:1]:
            i = addrs.index(a)
            end = addrs[i + 1] if i + 1 < len(addrs) else a + 0x4000
            o = KK.va_to_off(segs, a)
            if o is None:
                print(f"{w}: kdk VA not in segments")
                continue
            k, n = KK.key_of(d[o:o + (end - a)], a)
            cands = bykey.get(k, [])
            cands = [c for c in cands if c[2] == n]
            print(f"{w}  kdk={a:#x} insns={n}  ios_candidates={len(bykey.get(k, []))}")
            for st, en, nn in cands:
                print(f"    ios {st:#x}-{en:#x} insns {nn}")
            if not cands:
                # fall back: report any key match without n filter
                for st, en, nn in bykey.get(k, [])[:5]:
                    print(f"    ios(no-n-filter) {st:#x}-{en:#x} insns {nn}")


if __name__ == "__main__":
    main()
