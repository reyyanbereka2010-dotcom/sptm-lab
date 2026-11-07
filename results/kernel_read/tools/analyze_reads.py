#!/usr/bin/env python3
"""Analyze raw decmpfs read-backs across runs: the leak fingerprint test.

Cinder27's methodology: decode the same input repeatedly and compare output
fingerprints. If a region differs run-to-run, the buffer was uninitialised
heap. This script:
  1. pairwise-compares runs of the same config (Cinder27 fingerprint test),
  2. locates kernel-range qwords and reports value/offset stability,
  3. locates all non-zero regions and compares them to the honest zlib
     output and the original content.
"""
import glob
import hashlib
import os
import struct
import zlib

READS = "/tmp/vtladder/reads"
V = "/path/to/sptm-lab/results/decmpfs_vectors"
KR_MIN = 0xFFFF_FFF0_0000_0000
CHUNK = 65536


def classify(v):
    if v == 0:
        return "zero"
    if v < 0x1_0000:
        return "small-int"
    if 0x1_0000_0000 <= v < 0x8_0000_0000:
        return "user-range"
    if v >= KR_MIN:
        return "kernel-range"
    return "other"


def kr_offsets(data):
    out = {}
    for off in range(0, len(data) - 7, 8):
        v = struct.unpack_from("<Q", data, off)[0]
        if v >= 0xFFFF_FFF0_0000_0000:
            out[off] = v
    return out


def nonzero_regions(data, min_run=64):
    """[start, end) byte ranges of runs of non-zero bytes >= min_run."""
    regions, start = [], None
    for i, b in enumerate(data):
        if b != 0 and start is None:
            start = i
        elif b == 0 and start is not None:
            if i - start >= min_run:
                regions.append((start, i))
            start = None
    if start is not None and len(data) - start >= min_run:
        regions.append((start, len(data)))
    return regions


for cfg in ["chunked-produce0-one", "chunked-zlib-corrupt"]:
    files = sorted(glob.glob(f"{READS}/{cfg}_r*.bin"),
                   key=lambda f: int(f.rsplit("_r", 1)[1].split(".")[0]))
    datas = [open(f, "rb").read() for f in files]
    orig = open(f"{V}/{cfg}/original.bin", "rb").read()
    rf = open(f"{V}/{cfg}/rfork.bin", "rb").read()

    print(f"\n===== {cfg} ({len(datas)} runs) =====")

    # 1. fingerprint test: pairwise comparison of runs
    base = datas[0]
    identical = sum(1 for d in datas[1:] if d == base)
    print(f"fingerprint: {identical}/{len(datas)-1} later runs identical to r1"
          f"  -> {'DETERMINISTIC' if identical == len(datas)-1 else 'VARIES PER RUN (uninitialised heap)'}")

    # pairwise diffs r_i vs r_j (first vs each)
    diffs = [sum(a != b for a, b in zip(base, d)) for d in datas[1:]]
    print(f"byte-diffs vs r1: {diffs}")

    # 2. kernel-range stability
    all_kr = [kr_offsets(d) for d in datas]
    offsets = [set(k) for k in all_kr]
    stable = set.intersection(*offsets) if offsets else set()
    union = set.union(*offsets) if offsets else set()
    print(f"kernel-range offsets: stable={sorted(stable)} "
          f"union_size={len(union)} per_run={[len(k) for k in all_kr]}")
    # sample values at stable offsets
    for off in sorted(stable)[:6]:
        vals = {struct.unpack_from("<Q", d, off)[0] for d in datas}
        print(f"  stable off +0x{off:04x}: {len(vals)} distinct value(s)")

    # 3. non-zero regions vs honest/original
    reg = nonzero_regions(datas[0])
    print(f"non-zero regions (run1, >=64B): "
          f"{[(hex(a), hex(b)) for a, b in reg][:12]}")
    # which regions match original[65536:]?  (chunk-1 output placement)
    tail = orig[CHUNK:]
    for a, b in reg[:8]:
        seg = datas[0][a:b]
        eq_orig_seg = (a < len(tail) and
                       seg[:min(len(seg), len(tail) - a)] ==
                       tail[a:min(b, len(tail))])
        # does this region look like zeros of honest?
        print(f"  region {hex(a)}-{hex(b)} len={b-a}: "
              f"eq_original@same_off={eq_orig_seg}")

    # 4. 0x89abcdef stride check (zlib-corrupt marker)
    if cfg == "chunked-zlib-corrupt":
        offs = [off for off in range(0, len(datas[0]) - 3)
                if datas[0][off:off + 4] == b"\xef\xcd\xab\x89"]
        if offs:
            strides = {b - a for a, b in zip(offs, offs[1:])}
            print(f"  89abcdef: {len(offs)} hits, strides={sorted(strides)[:6]}, "
                  f"first={hex(offs[0])} last={hex(offs[-1])}")
