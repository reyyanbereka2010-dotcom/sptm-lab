#!/usr/bin/env python3
"""Reference finder for a kernel VA (24A446 fileset image).

Given a target VA, report every way it is referenced:
  * direct `bl` callers (from the precomputed bl_callers_24A446.json map)
  * data pointer refs decoded through the chained-fixup scheme, annotated with
    the owning vtable class + slot offset (or the section for non-vtable data)
  * tail-branch (`b`) targets that land on the function

Used to trace "is this internal validation fix app-reachable?" for a function
that the BFS in results/kernwrite_rerank_2026-11-05.md could not resolve.

Usage: refs.py <VA> [--image PATH]
"""
import argparse
import bisect
import json
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import wsA_indirect as W  # noqa: E402
import bl_callers  # noqa: E402

IMAGE = os.path.join(HERE, "kernel-24A446.decompressed")


def parse_va(s):
    return int(s, 16) & ((1 << 64) - 1)


def load_bl_callers(path=None):
    """`target_va -> [caller_va]` from the shared BL/b index.

    Historically this read the cached `bl_callers_24A446.json`; that JSON is
    absent from the tree, so the old code silently returned `{}` (0 callers for
    every target).  Delegate to `lab/kc/bl_callers.py` (the same index
    `copyin_dst.py` / `ipc_port_callers.py` / `ipc_port_plus0xc_trace.py` /
    `verify_ghidra_leads.py` use), which recomputes the map from the 4-byte
    `bl`/`b` opcodes.  `path` is accepted and ignored for call-site compatibility.
    """
    return bl_callers.load()


def data_refs(img, target):
    """Every data word whose chained-fixup decode equals `target`."""
    hits = []
    for f0, f1, va, kn, sn in img.regions:
        if sn.endswith("__text"):
            continue
        for o in range(f0, f1 - 8, 8):
            w = int.from_bytes(img.data[o:o + 8], "little")
            if img.fixup(w) == target:
                hits.append((va + (o - f0), kn, sn))
    return hits


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("va")
    ap.add_argument("--image", default=IMAGE)
    args = ap.parse_args(argv)
    target = parse_va(args.va)

    img = W.Image(args.image)
    fn = img.fn_of(target)
    kn = img.kext(target)
    print(f"target {target:#x}  kext={kn}  section={img.section(target)}")
    if fn is not None:
        print(f"  containing function start {fn:#x} (offset +{target - fn:#x})")

    # direct bl callers
    blc = load_bl_callers()
    callers = blc.get(target, [])
    print(f"\n== direct bl callers: {len(callers)} ==")
    for c in sorted(callers):
        print(f"  {c:#x}  ({img.kext(c)})")

    # data refs, with vtable annotation
    hits = data_refs(img, target)
    print(f"\n== data pointer refs (fixup-decoded): {len(hits)} ==")
    seen_vt = {}
    for a, k, sn in hits:
        vt = img.vtable_at(a)
        if vt:
            name, off = vt
            print(f"  slot {a:#x}  vtable '{name}' +{off:#x}   [{k}]")
            seen_vt.setdefault(name, []).append(off)
        else:
            print(f"  slot {a:#x}  sect {sn}   [{k}]")

    # also: any absolute 8-byte word equal to target (non-fixup data / literal)
    lit = []
    for f0, f1, va, k, sn in img.regions:
        if not sn.endswith("__text"):
            continue
        blk = img.data[f0:f1]
        for o in range(0, len(blk) - 8, 4):
            if struct.unpack_from("<Q", blk, o)[0] == target:
                lit.append(va + o)
    if lit:
        print(f"\n== literal-pool words == target: {len(lit)} ==")
        for a in lit[:40]:
            print(f"  {a:#x}  ({img.kext(a)})")

    if seen_vt:
        print("\n== vtable summary ==")
        for name, offs in sorted(seen_vt.items()):
            print(f"  {name}: slots {[hex(o) for o in sorted(set(offs))]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
