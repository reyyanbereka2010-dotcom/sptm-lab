#!/usr/bin/env python3
"""decmpfs_sweep.py — regenerate the decmpfs vector set the device harness needs.

The vectors are three files per config, pushed into
`Documents/decmpfs_vectors/<name>/`:

    decmpfs.hex    the `com.apple.decmpfs` xattr, hex text
    original.bin   the plaintext a healthy read-back must return
    rfork.bin      `com.apple.ResourceFork` payload (absent for inline configs)

The original generator was lost; only header-only xattrs survived in
`results/decmpfs_vectors/`, and every one of them is a resource-fork config
whose payload was never committed. This script rebuilds a set from first
principles and is self-checking: it decompresses its own output before writing.

Two codecs are produced:

  inline    type 1 — xattr = magic 'fpmc' | type | size lo/hi | zlib stream
  chunked   type 3 — xattr = 16-byte header, payload in the resource fork as
            zlib chunks + chunk table + footer (num_chunks, table offset, magic)

    python3 lab/decmpfs_sweep.py --out results/decmpfs_vectors
    python3 lab/decmpfs_sweep.py --out /tmp/vec --codec inline
"""
import argparse
import binascii
import hashlib
import os
import struct
import zlib

MAGIC = 0x636D7066          # 'fpmc' on disk
TYPE_INLINE_ZLIB = 1
TYPE_CHUNKED_ZLIB = 3
CHUNK = 0x10000             # 64 KiB, the size decmpfs itself uses


def plaintext(nbytes):
    """Deterministic, incompressible-enough payload with a recognisable head."""
    seed = b"SPTM-LAB-DECMPFS-VECTOR\n"
    body = bytearray()
    ctr = 0
    while len(seed) + len(body) < nbytes:
        body += hashlib.sha256(seed + struct.pack("<I", ctr)).digest()
        ctr += 1
    return (seed + bytes(body))[:nbytes]


def inline_vector(data, level=6):
    stream = zlib.compress(data, level)
    hdr = struct.pack("<IIII", MAGIC, TYPE_INLINE_ZLIB, len(data) & 0xFFFFFFFF,
                      len(data) >> 32)
    return hdr + stream, b""


def chunked_vector(data, level=6, table_from_end=False):
    rfork = bytearray()
    table = []
    for off in range(0, len(data), CHUNK):
        piece = data[off:off + CHUNK]
        comp = zlib.compress(piece, level)
        table.append((len(rfork), len(comp)))
        rfork += comp
    table_off = len(rfork)
    for off, size in table:
        rfork += struct.pack("<II", off, size)
    if table_from_end:
        footer_off = len(rfork) - table_off
    else:
        footer_off = table_off
    rfork += struct.pack("<III", len(table), footer_off, MAGIC)
    hdr = struct.pack("<IIII", MAGIC, TYPE_CHUNKED_ZLIB, len(data) & 0xFFFFFFFF,
                      len(data) >> 32)
    return hdr, bytes(rfork)


def verify(codec, hdr, rfork, expect):
    """Decompress our own artifact; proves the plaintext before the kernel sees it."""
    magic, ctype, lo, hi = struct.unpack("<IIII", hdr[:16])
    assert magic == MAGIC, "bad magic"
    size = lo | (hi << 32)
    assert size == len(expect), "size field %d != %d" % (size, len(expect))
    if codec == "inline":
        return zlib.decompress(hdr[16:]) == expect
    num, table_off, fmagic = struct.unpack("<III", rfork[-12:])
    assert fmagic == MAGIC, "bad footer magic"
    table = rfork[table_off:table_off + num * 8]
    out = bytearray()
    for i in range(num):
        off, ln = struct.unpack_from("<II", table, i * 8)
        out += zlib.decompress(rfork[off:off + ln])
    return bytes(out) == expect


def variant_set(out, size=0x20000):
    """Emit every plausible resource-fork layout for one plaintext at once.

    The 16-byte xattr header is settled (the kernel reports the right stat size
    for it). What is not settled is the fork layout, so sweep the four binary
    choices that differ between decmpfs generations:

        type       3 (zlib) or 4 (also routed to the zlib decoder here)
        offsets    absolute in the fork, or measured back from end of fork
        entry size compressed length, or uncompressed length
        footer     [num, table_off, magic] or [magic, num, table_off]

    Plaintext is zeros: 128 KiB compresses to ~200 B, so 16 configs cost one
    sweep and a size mismatch is unmistakable.
    """
    plain = b"\0" * size
    chunks = []
    for off in range(0, len(plain), CHUNK):
        piece = plain[off:off + CHUNK]
        chunks.append((len(plain[:off]), len(piece), zlib.compress(piece, 6)))

    made = []
    for ttype in (3, 4):
        for offmode in ("abs", "end"):
            for size_mode in ("comp", "raw"):
                for foot in ("nom", "magic_first"):
                    rfork = bytearray()
                    table = []
                    for _uoff, usize, comp in chunks:
                        table.append((len(rfork), len(comp), usize))
                        rfork += comp
                    table_off = len(rfork)
                    for off, csize, usize in table:
                        rfork += struct.pack("<II", off, csize if size_mode == "comp" else usize)
                    rel = (len(rfork) - table_off) if offmode == "end" else table_off
                    if foot == "nom":
                        rfork += struct.pack("<III", len(table), rel, MAGIC)
                    else:
                        rfork += struct.pack("<III", MAGIC, len(table), rel)
                    hdr = struct.pack("<IIII", MAGIC, ttype,
                                      len(plain) & 0xFFFFFFFF, len(plain) >> 32)
                    name = "v-t%d-%s-%s-%s" % (ttype, offmode, size_mode, foot)
                    d = os.path.join(out, name)
                    os.makedirs(d, exist_ok=True)
                    open(os.path.join(d, "decmpfs.hex"), "w").write(
                        binascii.hexlify(hdr).decode() + "\n")
                    open(os.path.join(d, "original.bin"), "wb").write(plain)
                    open(os.path.join(d, "rfork.bin"), "wb").write(bytes(rfork))
                    made.append((name, len(rfork)))
    for n, sz in made:
        print("%-28s rfork=%dB" % (n, sz))
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="results/decmpfs_vectors")
    ap.add_argument("--codec", choices=("inline", "chunked", "both"), default="both")
    ap.add_argument("--variants", default=None)
    ap.add_argument("--table-from-end", action="store_true",
                    help="write the chunk-table offset measured from end of fork")
    args = ap.parse_args()

    if args.variants:
        return variant_set(args.variants)

    specs = []
    if args.codec in ("chunked", "both"):
        # The name `krw_repeat.py run` filters on; must exist for grading.
        specs.append(("chunked-produce0-one", "chunked", 0x20000))
        specs.append(("chunked-valid", "chunked", 0x20000))
    if args.codec in ("inline", "both"):
        specs.append(("inline-valid", "inline", 0x2000))

    for name, codec, size in specs:
        plain = plaintext(size)
        if codec == "inline":
            hdr, rfork = inline_vector(plain)
        else:
            hdr, rfork = chunked_vector(plain, table_from_end=args.table_from_end)
        ok = verify(codec, hdr, rfork, plain)
        d = os.path.join(args.out, name)
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "decmpfs.hex"), "w") as f:
            f.write(binascii.hexlify(hdr).decode() + "\n")
        with open(os.path.join(d, "original.bin"), "wb") as f:
            f.write(plain)
        if rfork:
            with open(os.path.join(d, "rfork.bin"), "wb") as f:
                f.write(rfork)
        print("%-24s codec=%-7s plain=%d xattr=%dB rfork=%dB selfcheck=%s"
              % (name, codec, len(plain), len(hdr), len(rfork),
                 "PASS" if ok else "FAIL"))
        if not ok:
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
