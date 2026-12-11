#!/usr/bin/env python3
"""leak_classify.py — classify device-returned buffers for kernel-memory disclosure.

This is the *read-leak oracle* tool named by G14 (`docs/GREY_AREAS.md` §G14): the
dynamic complement to the static uninitialised-stack-`copyout` coverage test. It
generalises `results/kernel_read/tools/analyze_reads.py` (which was decmpfs-only,
with hard-coded paths) so any buffer a device command hands back — a decmpfs
read-back, an `ioscall`/`iospin` output blob, a `selsweep` return — can be scored
the same way.

Two signals, matching the established kread methodology (Cinder27 fingerprint):

  1. kernel-range qwords — a qword in the kernel VA range is, by itself, a
     disclosure: user memory should never contain a raw kernel pointer. Reported
     with offset and value.
  2. run-to-run fingerprint — decode/read the *same* input N times. A byte that
     differs between runs is uninitialised memory (heap or stack). A byte that is
     stable across runs but sits in a never-written region is a *stable*
     disclosure (the stronger primitive: a re-readable kernel value).

A buffer with a *stable* kernel-range qword is a confirmed read primitive. An
unstable kernel-range qword is a heap/stack leak candidate. Neither is a uid-0 or
write primitive on its own.

Usage:
  leak_classify.py RUN1.bin [RUN2.bin ...] [--hexdump] [--json]
  # >1 file  -> also computes the cross-run fingerprint / stability
  # --hexdump -> inputs are text captures, not raw binaries (parse hex byte runs)

Output: a human report, and (with --json) a machine verdict.
"""
import argparse
import json
import struct
import sys

# Kernel VA floor, as used by results/kernel_read/tools/analyze_reads.py. On the
# 24A446 image the kernel is based at 0xfffffff007004000, so kernel text/data
# pointers live at >= 0xfffffff000000000. A qword at or above this is treated as
# a kernel-range value.
KR_MIN = 0xFFFF_FFF0_0000_0000
HEXDIGITS = set("0123456789abcdefABCDEF")


def _is_hexrun(tok):
    """A run of hex digits with even length (>=2) is one or more bytes."""
    return len(tok) >= 2 and len(tok) % 2 == 0 and set(tok) <= HEXDIGITS


def classify(v):
    if v == 0:
        return "zero"
    if v < 0x1_0000:
        return "small-int"
    if 0x1_0000_0000 <= v < 0x8_0000_0000:
        return "user-range"
    if v >= KR_MIN:
        # same finer split the in-app decmpfs leak-summary uses (DecmpfsSweep.classify),
        # so a host report cross-references the device journal bucket-for-bucket.
        # kernelcache text is observed at 0xfffffff007004000 on this image.
        return "kernel-text?" if v < 0xFFFF_FFF0_4000_0000 else "kernel-data?"
    # 2026-11-27: real kheap/physmap pointers observed BELOW the old floor on
    # T8110 iOS 27 (0xfffffffc0150c007, 0xfffffffd640179c0, 0xfffffffe00480000),
    # so the four tag windows under 0xfffffff000000000 are kernel buckets now.
    if 0xFFFF_FFFC_0000_0000 <= v < 0xFFFF_FFFD_0000_0000:
        return "kheap-C?"
    if 0xFFFF_FFFD_0000_0000 <= v < 0xFFFF_FFFE_0000_0000:
        return "kheap-D?"
    if 0xFFFF_FFFE_0000_0000 <= v < 0xFFFF_FFFF_0000_0000:
        return "physmap-E?"
    if 0xFFFF_FFFF_0000_0000 <= v < 0xFFFF_FFFF_FFFF_FFFF:
        return "hi-F-data?"
    return "other"


def kr_offsets(data):
    """offset -> qword for every qword in the kernel VA range."""
    out = {}
    for off in range(0, len(data) - 7, 8):
        v = struct.unpack_from("<Q", data, off)[0]
        if v >= KR_MIN:
            out[off] = v
    return out


def histogram(data):
    h = {}
    for off in range(0, len(data) - 7, 8):
        k = classify(struct.unpack_from("<Q", data, off)[0])
        h[k] = h.get(k, 0) + 1
    return h


def parse_hexdump(text):
    """Extract bytes from a text capture of hexdumps.

    Accepts the common shapes: '0x0010: 00 11 22' / '0010  00 11 22' /
    '0010: 00112233'. Only the hex byte tokens after the offset column are kept,
    concatenated in order. Non-matching lines are ignored (a capture may mix
    prose and hex).
    """
    out = bytearray()
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        # drop a leading offset column: "0x0010:", "0010:", "0010  " (>=4 hex
        # chars, so a lone "00" byte at the start of an offset-less line is kept)
        stripped = line
        if ":" in line:
            stripped = line.split(":", 1)[1]
        else:
            parts = line.split(None, 1)
            if len(parts) == 2 and (parts[0].lower().startswith("0x") or
                                    (len(parts[0]) >= 4 and set(parts[0]) <= HEXDIGITS)):
                stripped = parts[1]
        for tok in stripped.replace(":", " ").split():
            if _is_hexrun(tok):
                for i in range(0, len(tok), 2):
                    out.append(int(tok[i:i + 2], 16))
    return bytes(out)


def load(path, hexdump):
    with open(path, "rb") as fh:
        raw = fh.read()
    if hexdump:
        raw = parse_hexdump(raw.decode("utf-8", "replace"))
    return raw


def main():
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+", help="one per run; >1 enables the fingerprint test")
    ap.add_argument("--hexdump", action="store_true",
                    help="inputs are text captures; parse hex byte runs")
    ap.add_argument("--json", metavar="PATH", default=None,
                    help="also write a machine verdict JSON here")
    a = ap.parse_args()

    runs = [load(p, a.hexdump) for p in a.files]
    sizes = {len(r) for r in runs}
    if len(sizes) != 1:
        print(f"warning: runs differ in length {sorted(sizes)}; fingerprint is "
              f"byte-wise over the common prefix", file=sys.stderr)
    n = min(sizes)

    verdict = {"files": a.files, "n_runs": len(runs), "len": n}

    print(f"runs: {len(runs)}   buffer length: {n} bytes")
    for p, r in zip(a.files, runs):
        h = histogram(r)
        krs = kr_offsets(r[:n])
        print(f"  {p}: {h}   kernel-range qwords={len(krs)}")
        for off, v in sorted(krs.items())[:8]:
            print(f"      +0x{off:04x} = {v:#018x}")
    verdict["per_run"] = [
        {"file": p, "histogram": histogram(r), "kernel_range": len(kr_offsets(r[:n]))}
        for p, r in zip(a.files, runs)
    ]

    # fingerprint across runs
    if len(runs) > 1:
        base = runs[0][:n]
        identical = sum(1 for r in runs[1:] if r[:n] == base)
        diffs = [sum(x != y for x, y in zip(base, r[:n])) for r in runs[1:]]
        deterministic = identical == len(runs) - 1
        print(f"\nfingerprint: {identical}/{len(runs) - 1} later runs identical to r1 "
              f"-> {'DETERMINISTIC' if deterministic else 'VARIES PER RUN (uninitialised memory)'}")
        print(f"byte-diffs vs r1: {diffs}")
        verdict["deterministic"] = deterministic
        verdict["byte_diffs_vs_r1"] = diffs

        offsets = [set(kr_offsets(r[:n])) for r in runs]
        stable = set.intersection(*offsets) if offsets else set()
        union = set.union(*offsets) if offsets else set()
        print(f"kernel-range offsets: stable={sorted(stable)} union_size={len(union)} "
              f"per_run={[len(o) for o in offsets]}")
        for off in sorted(stable)[:8]:
            vals = {struct.unpack_from("<Q", r, off)[0] for r in runs}
            print(f"  stable off +0x{off:04x}: {len(vals)} distinct value(s)")
        verdict["kernel_range_stable_offsets"] = sorted(stable)
        verdict["kernel_range_union_size"] = len(union)

        # named verdict
        if stable:
            level = "STABLE-DISCLOSURE"
            note = ("a kernel-range qword is stable across runs at a fixed offset "
                    "-> re-readable kernel value (read primitive candidate)")
        elif union:
            level = "UNSTABLE-DISCLOSURE"
            note = ("kernel-range qwords appear but move across runs -> "
                    "uninitialised heap/stack leak candidate")
        elif not deterministic:
            level = "UNINITIALISED-NO-POINTER"
            note = ("output varies per run (uninitialised memory) but no "
                    "kernel-range qword -> no pointer disclosure")
        else:
            level = "CLEAN"
            note = "deterministic output, no kernel-range qword"
        print(f"\nVERDICT: {level}\n  {note}")
        verdict["level"] = level
        verdict["note"] = note

    if a.json:
        with open(a.json, "w") as fh:
            json.dump(verdict, fh, indent=1)
        print(f"\nwrote {a.json}")


if __name__ == "__main__":
    main()
