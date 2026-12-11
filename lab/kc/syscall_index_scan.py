#!/usr/bin/env python3
"""syscall_index_scan.py — user-index stores at the syscall/trap entry surface.

The one surface the argument-taint model has never covered: BSD syscall and
mach-trap entry functions. Their registers are user-controlled by definition,
so the ARMPMU-shaped pattern — `add xA, xBase, xIdx, sxtw|lsl` then
`str xV, [xA]`, or `str xV, [xBase, xIdx, ...]` — is a caller-addressed kernel
store if the index survives unchecked.

Method: decode the pointer fields of `bsd_syscall_table` (sysent) and
`mach_trap_table` (mach_trap) in the 24A446 kernelcache (chained-fixup KC
format, low 30 bits = whole-file offset — ground-truthed on the known
`OSDictionary::getObject` vtable slot), take the unique target functions, and
run the argument-seeded store tracker from `double_fetch.py` (the same model
its `--control` validated on the AppleARMPMU function) on each.

    ~/pwnenv/bin/python lab/kc/syscall_index_scan.py [--json OUT] [--top N]
"""
import argparse
import json
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import double_fetch as DF  # noqa: E402
import indirect_calls as IC  # noqa: E402


def va2off(data, fsets, va):
    for _name, h in fsets:
        for _seg, vm, fo, fs, _s in IC.segments(data, h):
            if vm <= va < vm + fs:
                return fo + (va - vm)
    return None


def text_va_of_off(data, h, off):
    """file offset -> (vm, fo, fs) of the kernel __TEXT_EXEC containing it."""
    for _seg, vm, fo, fs, _s in IC.segments(data, h):
        if _seg == "__TEXT_EXEC" and fo <= off < fo + fs:
            return vm + (off - fo)
    return None


def decode_ptrs(data, fsets, kh, va, span=0x8000):
    off = va2off(data, fsets, va)
    if off is None:
        return []
    out = []
    for i in range(span // 8):
        w = struct.unpack("<Q", data[off + i * 8:off + i * 8 + 8])[0]
        t = w & 0x3FFFFFFF
        if 0x4000 < t < 0x4000000 and (w >> 62) == 2:
            v = text_va_of_off(data, kh, t)
            if v is not None:
                out.append((va + i * 8, v, w))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default=None)
    ap.add_argument("--top", type=int, default=24)
    args = ap.parse_args()

    img = IC.Image()
    data, fsets = img.data, img.fs
    nm = json.load(open(os.path.join(HERE, "kernel-24A446.decompressed.symbols.json")))
    tabs = {v: int(k) for k, v in nm.items() if v in ("bsd_syscall_table", "mach_trap_table")}
    if len(tabs) != 2:
        raise SystemExit("tables not both found: %r" % tabs)

    seen, hits = set(), []
    for name, va in tabs.items():
        ptrs = decode_ptrs(data, fsets, img.ks, va)
        uniq = sorted({t for _s, t, _w in ptrs})
        print("%-18s @0x%x  %d pointer fields, %d unique text targets"
              % (name, va, len(ptrs), len(uniq)))
        for t in uniq:
            if t in seen:
                continue
            seen.add(t)
            entry, hh = DF.control_va(img, t)
            for h in hh:
                hits.append({"table": name, "entry": hex(entry), "store": h[0],
                             "ins": "%s %s" % (h[1], h[2]), "validated": h[3]})

    print("\nfunctions scanned: %d   user-index stores: %d" % (len(seen), len(hits)))
    unval = [h for h in hits if not h["validated"]]
    print("UNVALIDATED: %d" % len(unval))
    for h in unval[:args.top]:
        print("   UNVALIDATED %s entry %s store %s  %s" % (h["table"], h["entry"], h["store"], h["ins"]))
    for h in [x for x in hits if x["validated"]][:args.top]:
        print("   validated   %s entry %s store %s  %s" % (h["table"], h["entry"], h["store"], h["ins"]))

    if args.json:
        os.makedirs(os.path.dirname(args.json), exist_ok=True)
        json.dump({"scanned": sorted(hex(t) for t in seen), "hits": hits},
                  open(args.json, "w"), indent=1)
        print("\nwrote %s" % args.json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
