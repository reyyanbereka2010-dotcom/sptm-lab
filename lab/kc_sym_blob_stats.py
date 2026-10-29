#!/usr/bin/env python3
"""Statistical analysis of the KC symtab-region blob at 0x4044000.

Usage:
    python3 lab/kc_sym_blob_stats.py [kc_path [start] [end]]
    python3 lab/kc_sym_blob_stats.py --help

Defaults: kc_path=lab/kc/kernel.decompressed, start=0x4044000,
end=0x407F729 (inclusive).
"""
import argparse
from collections import Counter
import itertools


def main() -> int:
    ap = argparse.ArgumentParser(
        description="byte statistics for the kernelcache symtab region "
                    "(start/end are file offsets; end is inclusive)")
    ap.add_argument("kc", nargs="?", default="lab/kc/kernel.decompressed",
                    help="path to the decrypted kernelcache")
    ap.add_argument("start", nargs="?", default="0x4044000",
                    help="blob start file offset (hex, e.g. 0x4044000)")
    ap.add_argument("end", nargs="?", default="0x407F729",
                    help="blob end file offset, inclusive (e.g. 0x407F729)")
    args = ap.parse_args()

    SYM = int(args.start, 0)
    END = int(args.end, 0)
    data = open(args.kc, "rb").read()
    if END < SYM or END >= len(data):
        raise SystemExit(
            f"blob [{SYM:#x}, {END:#x}] invalid for {args.kc} "
            f"({len(data):#x} bytes)")
    blob = data[SYM:END + 1]
    print(f"blob size: {len(blob):#x} ({len(blob)})")

    c = Counter(blob)
    print(f"distinct byte values: {len(c)}")
    print("top 20 most common:", c.most_common(20))

    # distribution of high bits
    hi = Counter(b >> 6 for b in blob)
    print("top-2-bits histogram:", dict(sorted(hi.items())))

    # is bit 0 ever set? (even/odd)
    print("even bytes:", sum(1 for b in blob if b % 2 == 0),
          "odd bytes:", sum(1 for b in blob if b % 2 == 1))

    # how many distinct values below 0x40 vs above
    low = [b for b in blob if b < 0x40]
    high = [b for b in blob if b >= 0x40]
    print(f"below 0x40: {len(low)} ({100 * len(low) / len(blob):.1f}%), "
          f">= 0x40: {len(high)} ({100 * len(high) / len(blob):.1f}%)")

    # check: maybe it's a stream of (7-bit?) values with MSB as continuation,
    # count bit patterns
    # count runs of 0xFF / zero bytes
    import itertools
    ff_runs = Counter()
    for value, it in itertools.groupby(blob):
        n = len(list(it))
        if value == 0x00:
            ff_runs[f"0x00 x{n}"] = ff_runs.get(f"0x00 x{n}", 0) + 1
    print("zero runs:", {k: v for k, v in ff_runs.items() if v > 2})



if __name__ == "__main__":
    raise SystemExit(main())
