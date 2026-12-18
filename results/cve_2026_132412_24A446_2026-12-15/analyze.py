#!/usr/bin/env python3
"""Host-side analysis of a CVE-2026-132412 read-back.

Verifies the published layout signature:
    [0, 16)          0xAA * 16          (chunk 0 output)
    [16, 65536)      LEAKED             (never written, never zeroed)
    [65536, 65552)   0xBB * 16          (chunk 1 output before did_read)
    [65552, 131072)  0x00 * 65520       (memset starts at did_read = 65552)

Usage: python3 analyze.py <readback.bin> [...]
"""
import re
import sys

CHUNK = 65536
DID_READ = 16 + CHUNK          # 65552


def kernelish(v: int) -> str:
    if v >= 0xFFFFFFF000000000:
        if v < 0xFFFFFFF040000000:
            return "kernel-text"
        if v < 0xFFFFFFF800000000:
            return "kernel-data"
        return "kernel-other"
    if 0x0000000100000000 <= v < 0x0001000000000000:
        return "user-space-ptr"
    return ""


def analyze(path):
    d = open(path, "rb").read()
    print(f"== {path}: {len(d)} bytes")
    if len(d) < 2 * CHUNK:
        print("   short read-back; stopping")
        return
    head = d[:16]
    hole = d[16:CHUNK]
    tail1 = d[CHUNK:CHUNK + 16]
    tail0 = d[CHUNK + 16:2 * CHUNK]

    print(f"   [0,16)        == 0xAA*16 : {head == b'\xAA' * 16}")
    print(f"   [65536,65552) == 0xBB*16 : {tail1 == b'\xBB' * 16}")
    print(f"   [65552,131072)== 0x00*65520: {tail0 == b'\x00' * (len(tail0))}")

    # hole content census
    from collections import Counter
    c = Counter(hole)
    zero = c.get(0, 0)
    fill = c.get(0xAA, 0)
    foreign = len(hole) - zero - fill
    print(f"   hole: {len(hole)} B  zero={zero} 0xAA={fill} FOREIGN={foreign} "
          f"({100.0 * foreign / len(hole):.1f}%) distinct={len(c)}")

    # top byte values in the hole
    top = [(hex(b), n) for b, n in c.most_common(8)]
    print(f"   hole top bytes: {top}")

    # run structure: the longest foreign run
    runs = []
    start = None
    for i, b in enumerate(hole):
        if b != 0xAA and b != 0x00:
            if start is None:
                start = i
        else:
            if start is not None:
                runs.append((start, i))
                start = None
    if start is not None:
        runs.append((start, len(hole)))
    runs.sort(key=lambda r: r[1] - r[0], reverse=True)
    print(f"   foreign runs: {len(runs)}; longest: "
          + ", ".join(f"+0x{a:x}..+0x{b:x} ({b-a} B)" for a, b in runs[:4]))

    # pointer census over 8-byte aligned qwords in the hole
    kinds = Counter()
    samples = []
    for off in range(0, len(hole) - 7, 8):
        v = int.from_bytes(hole[off:off + 8], "little")
        k = kernelish(v)
        if k:
            kinds[k] += 1
            if len(samples) < 8:
                samples.append(f"+0x{off:04x}=0x{v:016x}({k})")
    print(f"   pointer-shaped qwords: {dict(kinds) if kinds else 'none'}")
    for s in samples:
        print(f"     {s}")

    # ASCII strings >= 8 bytes in the hole
    strings = [m.group(0).decode("ascii", "replace")
               for m in re.finditer(rb"[\x20-\x7e]{8,}", hole)]
    if strings:
        print(f"   ASCII strings in hole: {len(strings)}")
        for s in strings[:10]:
            print(f"     {s[:96]}")
    else:
        print("   ASCII strings in hole: none")

    # HTTP / credential shapes (blog's reported classes)
    for pat, label in [(rb"https?://", "URL"), (rb"eyJ[A-Za-z0-9_-]{10,}", "JWT"),
                       (rb"HTTP/1\.[01]", "HTTP"), (rb"Authorization", "AUTH"),
                       (rb"user-agent", "UA")]:
        n = len(re.findall(pat, hole, re.I))
        if n:
            print(f"   {label} hits: {n}")


def compare(a, b):
    da, db = open(a, "rb").read(), open(b, "rb").read()
    n = min(len(da), len(db))
    diff = sum(1 for i in range(n) if da[i] != db[i])
    hole_diff = sum(1 for i in range(16, min(n, CHUNK)) if da[i] != db[i])
    print(f"== {a} vs {b}: {diff} differing bytes ({hole_diff} inside the hole)")
    # longest identical prefix inside the hole
    same = 0
    for i in range(16, min(n, CHUNK)):
        if da[i] == db[i]:
            same += 1
    print(f"   hole bytes identical across runs: {same}/{CHUNK - 16} "
          f"({100.0 * same / (CHUNK - 16):.1f}%)")


if __name__ == "__main__":
    files = sys.argv[1:]
    for f in files:
        analyze(f)
        print()
    if len(files) >= 2:
        compare(files[0], files[1])
