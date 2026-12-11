#!/usr/bin/env python3
"""reach_walk.py — BFS upward from a function VA over `bl`/`b` callers, with
chained-fixup data references at every visited node.

[INPUT]: one fileset kernelcache; consumes `kext_regions` and capstone/numpy
         decode only. No device access.
[OUTPUT]: a depth-annotated caller tree to stdout plus, for each node, every
          non-text qword whose chained-fixup low 32 bits encode that function.
[POS]: replaces one-process-per-level `kext_callers.py` runs when climbing a
       chain toward an IOUserClient externalMethod dispatch table. The data-ref
       half is the part that finds the table: `IOExternalMethodDispatch` binds
       its handler by pointer, not by branch.

Why one pass. `kext_callers.py` rescans the whole image per query. Climbing eight
levels that way is eight full decodes; here the branch index and the chained-ref
index are each built once and every level is a dict lookup.

Usage:
    python lab/kc/reach_walk.py <kernelcache> <seed_va> [--depth N] [--max-nodes N]
"""
import argparse
import bisect
import struct
import sys

import numpy as np

sys.path.insert(0, "/path/to/sptm-lab")
sys.path.insert(0, "/path/to/sptm-lab/lab")
sys.path.insert(0, "/path/to/sptm-lab/lab/kc")
from lab.kext_callers import (  # noqa: E402
    B_MASK, B_OPC, BL_OPC, kext_regions, is_executable_section, u32, u64,
)

KB = 0xFFFF_FFF0_0700_4000


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("kernel")
    ap.add_argument("seed", help="seed VA in hex")
    ap.add_argument("--depth", type=int, default=8)
    ap.add_argument("--max-nodes", type=int, default=80)
    ap.add_argument("--base", type=lambda x: int(x, 0), default=KB)
    args = ap.parse_args()

    seed = int(args.seed, 16)
    data = open(args.kernel, "rb").read()
    regions = kext_regions(data)
    print(f"# {args.kernel} ({len(data)} bytes) sections={len(regions)}",
          file=sys.stderr)

    # --- file offset <-> VA, bisect instead of the linear va_of ------------
    regs = sorted(regions)
    starts = [r[0] for r in regs]
    exec_regs = [r for r in regs if is_executable_section(r[4])]

    def va_at(fo):
        i = bisect.bisect_right(starts, fo) - 1
        if i < 0:
            return None, None, None
        f0, f1, va, kn, sn = regs[i]
        if not (f0 <= fo < f1):
            return None, None, None
        return va + (fo - f0), kn, sn

    # --- branch index: target VA -> [(call_site VA, caller file offset)] ---
    words = np.frombuffer(data[: len(data) // 4 * 4], dtype="<u4")
    ops = words & np.uint32(B_MASK)
    idx = np.nonzero((ops == np.uint32(BL_OPC)) | (ops == np.uint32(B_OPC)))[0]
    raw = words[idx].astype(np.uint32)
    o = (raw & np.uint32(0x03FFFFFF)).astype(np.int64)
    o = np.where(o & 0x02000000, o - 0x04000000, o)
    deltas = (o << 2).tolist()
    offs = (idx.astype(np.int64) * 4).tolist()

    branches = {}
    for fo, delta in zip(offs, deltas):
        pc, _kn, _sn = va_at(fo)
        if pc is None:
            continue
        branches.setdefault(pc + delta, []).append((pc, fo))
    print(f"# branch index: {len(branches)} distinct targets", file=sys.stderr)

    # --- function start: nearest ARM64e `bti c` prologue above the site ---
    def func_start(fo, limit=0x8000):
        for f in range(fo & ~3, max(0, fo - limit) - 1, -4):
            if u32(data, f) == 0xD503245F:
                va, _kn, sn = va_at(f)
                if va is not None and sn.endswith("__text"):
                    return va
        return None

    # --- BFS upward --------------------------------------------------------
    seen = {seed: 0}
    order = [seed]
    edges = {}
    frontier = [seed]
    for depth in range(args.depth):
        nxt = []
        for node in frontier:
            for pc, fo in branches.get(node, []):
                caller = func_start(fo)
                if caller is None:
                    continue
                edges.setdefault(caller, []).append((node, pc, depth + 1))
                if caller not in seen:
                    seen[caller] = depth + 1
                    order.append(caller)
                    nxt.append(caller)
                    if len(order) > args.max_nodes:
                        break
            if len(order) > args.max_nodes:
                break
        frontier = nxt
        if not frontier or len(order) > args.max_nodes:
            break

    # --- chained-fixup data refs, one pass, keyed by low 32 ----------------
    want = {}
    for va in order:
        want.setdefault((va - args.base) & 0xFFFFFFFF, []).append(va)
    refs = {va: [] for va in order}
    for f0, f1, rva, kn, sn in regs:
        if is_executable_section(sn):
            continue
        f0 = max(0, f0)
        f1 = min(len(data), f1)
        for fo in range(f0, f1 - 7, 8):
            lo = u64(data, fo) & 0xFFFFFFFF
            if lo in want:
                for va in want[lo]:
                    refs[va].append((rva + (fo - f0), kn, sn))

    # --- report ------------------------------------------------------------
    print(f"\nBFS from 0x{seed:x}: {len(order)} functions within depth "
          f"{args.depth}\n")
    for va in order:
        d = seen[va]
        print(f"{'  ' * d}0x{va:x}   [depth {d}]")
        for child, pc, _cd in edges.get(va, []):
            print(f"{'  ' * d}   <- call site 0x{pc:x} (to 0x{child:x})")
        for rva, kn, sn in refs[va]:
            print(f"{'  ' * d}   <= DATA REF 0x{rva:x}  {kn}  {sn}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
