#!/usr/bin/env python3
"""decode_kfuzz_journal.py — decode a KFuzz journal (ksysfuzz_journal.bin).

The on-device fuzzer mirrors every call into a mmap'd ring and msync()s a batch
of KFZ_BATCH records before executing them, so after a kernel panic (or an app
crash) the last *valid* committed records name the culprit.  This decodes them.

Record layout (KFuzz.c: kfz_rec, 104 bytes, little endian):
    +0   u64 magic     = KFZ_MAGIC ^ (seq * KFZ_GOLDEN)   (written last)
    +8   u64 seq
    +16  u32 phase
    +20  u32 number
    +24  u32 pattern
    +28  u32 narg
    +32  u64 args[8]
    +96  u32 declared
    +100 u32 wrote_max

A record is valid iff magic matches.  Records are written slots in a ring, so
they are sorted by seq before printing.

Usage:
  decode_kfuzz_journal.py FILE [--last N] [--name-index KFuzzSyscalls.h]
"""
import argparse
import re
import struct
import sys

import os
_HERE = os.path.dirname(os.path.abspath(__file__))
_REPO = os.path.dirname(os.path.dirname(_HERE))
MAGIC = 0x4B465A4A4F55524E   # "KFZJOURN"
GOLDEN = 0x9E3779B97F4A7C15
MASK = 0xFFFFFFFFFFFFFFFF
REC = 104
PHASE = {1: "sweep", 2: "rand", 3: "sysctl", 4: "attr", 5: "proc", 6: "one",
         7: "mach", 8: "ioctl"}
MACH_BASE = 558


def load_names(path):
    try:
        hdr = open(path).read()
    except OSError:
        return {}
    names = {}
    for m in re.finditer(r'\{\s*"([^"]+)",\s*(\d+),\s*\{', hdr):
        names[len(names)] = m.group(1)
    return names


def load_mach_names(path):
    """Mach trap index -> name (numbers are stored as MACH_BASE + trap)."""
    try:
        hdr = open(path).read()
    except OSError:
        return {}
    return {MACH_BASE + i: m.group(1)
            for i, m in enumerate(re.finditer(r'\{\s*"([^"]+)",\s*(\d+),\s*\{', hdr))}


def decode(path):
    data = open(path, "rb").read()
    out = []
    for i in range(len(data) // REC):
        b = data[i * REC:(i + 1) * REC]
        (magic, seq, phase, number, pattern, narg) = struct.unpack_from("<QQIIII", b, 0)
        args = struct.unpack_from("<8Q", b, 32)
        declared, wrote = struct.unpack_from("<II", b, 96)
        if magic != ((MAGIC ^ ((seq * GOLDEN) & MASK)) & MASK):
            continue
        out.append(dict(seq=seq, phase=phase, number=number, pattern=pattern,
                        narg=narg, args=args, declared=declared, wrote=wrote))
    out.sort(key=lambda r: r["seq"])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--last", type=int, default=64)
    ap.add_argument("--name-index",
                    default=os.path.join(_REPO, 'JBApp', 'KFuzzSyscalls.h'))
    ap.add_argument("--mach-index",
                    default=os.path.join(_REPO, 'JBApp', 'KFuzzMachTraps.h'))
    a = ap.parse_args()

    recs = decode(a.file)
    names = load_names(a.name_index)
    names.update(load_mach_names(a.mach_index))
    if not recs:
        print("no valid records in %s" % a.file)
        return
    print("valid=%d  seq %d..%d  (%s)"
          % (len(recs), recs[0]["seq"], recs[-1]["seq"], a.file))
    tail = recs[-a.last:]
    for r in tail:
        n = r["number"]
        nm = names.get(n, "?") if n < MACH_BASE + 128 else "?"
        ph = PHASE.get(r["phase"], str(r["phase"]))
        args = " ".join("%#x" % x for x in r["args"][:min(r["narg"], 8)])
        print("seq=%-6d ph=%-6s n=%-3d %-26s pat=%-3d narg=%d decl=%-6d wrote=%-6d %s"
              % (r["seq"], ph, n, nm, r["pattern"], r["narg"],
                 r["declared"], r["wrote"], args))


if __name__ == "__main__":
    main()
