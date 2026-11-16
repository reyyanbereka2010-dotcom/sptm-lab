#!/usr/bin/env python3
"""astc_corpus_gen.py — build the ASTC/DDS/KTX texture-container corpus that
the on-device `astcfuzz` probe consumes (ImageIO in-process decode class,
ABrake27 / 27.x-hardening family).

The probe (`JBApp/AstcProbe.swift`) lists every non-hidden file FLAT under
`Documents/astc_vectors/` and feeds each to CGImageSourceCreateWithURL ->
GetCount -> GetStatusAtIndex(0) -> CreateImageAtIndex(0). Its status histogram
is the readout; a crash is the hit. The repo's `lab/astc_vectors/` holds only
empty placeholder dirs and the on-device hint's generator path is stale — this
tool is the working replacement.

Layout (--out DIR):
  DIR/manifest.json          HOST-SIDE ONLY — never push it into
                             Documents/astc_vectors (the probe parses every
                             non-hidden file it finds, manifest included)
  DIR/ktx/*.ktx  DIR/astc/*.astc  DIR/dds/*.dds

Each mutant corrupts exactly one structural field and is named for it. A PNG
1x1 control anchors the status histogram (ImageIO decodes it for certain).
IAKC is NOT generated: it is the daemon-side (mediaanalysisd) zero-click class
(results/exploitables_instead_of_devmode_2026-11-04.md) with no container
spec available here.

Modes:
  astc_corpus_gen.py gen [--out DIR]
  astc_corpus_gen.py list
"""

import argparse
import binascii
import json
import os
import struct
import sys
import zlib

# ------------------------------------------------------------------ helpers

U32 = struct.Struct("<I")
U24 = lambda v: U32.pack(v)[:3]                       # noqa: E731


def png_1x1(gray=0x80):
    """Minimal valid 1x1 8-bit grayscale PNG (stdlib-computed, test-checked)."""
    def chunk(tag, data):
        c = tag + data
        return (struct.pack(">I", len(data)) + c
                + struct.pack(">I", binascii.crc32(c) & 0xFFFFFFFF))
    ihdr = struct.pack(">IIBBBBB", 1, 1, 8, 0, 0, 0, 0)   # 1x1, 8-bit grey
    idat = zlib.compress(b"\x00" + bytes([gray]))          # filter 0 + pixel
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", idat) + chunk(b"IEND", b""))


ASTC_BLOCK = bytes(16)                                # placeholder block data

KTX_MAGIC = b"\xAB\x4B\x54\x58\x20\x31\x31\xBB\x0D\x0A\x1A\x0A"
KTX_ASTC_4x4 = 0x93B0                                 # COMPRESSED_RGBA_ASTC_4x4_KHR
KTX_RGBA = 0x1908


def ktx(internal=KTX_ASTC_4x4, base=KTX_RGBA, w=4, h=4, depth=0, arrays=0,
        faces=1, levels=1, kv=b"", level_sizes=None, data=ASTC_BLOCK,
        magic=KTX_MAGIC, endian=0x04030201):
    hdr = (magic + U32.pack(endian) + U32.pack(0) + U32.pack(1)   # glType/Size
           + U32.pack(0) + U32.pack(internal) + U32.pack(base)   # glFormat...
           + U32.pack(w) + U32.pack(h) + U32.pack(depth)
           + U32.pack(arrays) + U32.pack(faces) + U32.pack(levels)
           + U32.pack(len(kv)))
    out = bytearray(hdr + kv)
    if levels:
        sizes = level_sizes or [len(data)] * levels
        for i, s in enumerate(sizes):
            out += U32.pack(s)
            out += data if i == 0 else b"\x00" * s
    return bytes(out)


def astc(bx=4, by=4, bz=1, w=4, h=4, d=1, blocks=1, magic=b"\x5C\xA1\xAB\x13"):
    """Raw .astc container: 16-byte header then 16-byte blocks (LDR 2D)."""
    hdr = magic + bytes([bx, by, bz]) + U24(w) + U24(h) + U24(d)
    return hdr + ASTC_BLOCK * blocks


DDS_MAGIC = b"DDS "


def dds(w=4, h=4, flags=0x0000100F, pitch=None, mips=1,
        pf_flags=0x40, fourcc=0, rgbbits=24, rmask=0xFF0000, gmask=0xFF00,
        bmask=0xFF, amask=0, caps=0x1000, pixdata=48, size=124, pfsize=32,
        magic=DDS_MAGIC):
    pitch = pitch if pitch is not None else w * (rgbbits // 8)
    hdr = (magic + U32.pack(size) + U32.pack(flags) + U32.pack(h)
           + U32.pack(w) + U32.pack(pitch) + U32.pack(0)        # depth
           + U32.pack(mips) + b"\x00" * 44                      # 11 reserved
           + U32.pack(pfsize) + U32.pack(pf_flags) + U32.pack(fourcc)
           + U32.pack(rgbbits) + U32.pack(rmask) + U32.pack(gmask)
           + U32.pack(bmask) + U32.pack(amask)
           + U32.pack(caps) + b"\x00" * 16                      # caps2..reserved2
           )
    return hdr + bytes(pixdata)


# ------------------------------------------------------------- corpus spec

# (name, class, note, builder, baseline_valid)
SPEC = [
    ("control-png-1x1.png", "control", "ImageIO-decodable anchor for the histogram",
     lambda: png_1x1(), True),
    ("control-ktx-astc-4x4.ktx", "control",
     "structurally valid KTX v1, ASTC 4x4 internal format (decode completeness read on device)",
     lambda: ktx(), True),
    ("control-dds-rgb8-4x4.dds", "control",
     "structurally valid uncompressed RGB8 DDS",
     lambda: dds(), True),

    ("ktx-magic-flip.ktx", "ktx", "byte 4 of the magic corrupted",
     lambda: ktx(magic=KTX_MAGIC[:4] + b"\x00" + KTX_MAGIC[5:]), False),
    ("ktx-dim-overflow.ktx", "ktx", "pixelWidth = 0xFFFFFFFF",
     lambda: ktx(w=0xFFFFFFFF), False),
    ("ktx-dim-zero.ktx", "ktx", "pixelWidth = 0",
     lambda: ktx(w=0), False),
    ("ktx-kvdata-lie.ktx", "ktx", "bytesOfKeyValueData larger than the file",
     lambda: _ktx_kv_lie(), False),
    ("ktx-imagesize-lie.ktx", "ktx", "level imageSize larger than remaining bytes",
     lambda: ktx(level_sizes=[0xFFFFFF]), False),
    ("ktx-internal-unknown.ktx", "ktx", "glInternalFormat = 0xDEAD0000",
     lambda: ktx(internal=0xDEAD0000), False),
    ("ktx-levelcount-64.ktx", "ktx", "numberOfMipmapLevels = 64 with one level stored",
     lambda: ktx(levels=64, level_sizes=[len(ASTC_BLOCK)]), False),
    ("ktx-trunc-half.ktx", "ktx", "file cut in half",
     lambda: ktx()[:len(ktx()) // 2], False),

    ("astc-magic-flip.astc", "astc", "first magic byte corrupted",
     lambda: astc(magic=b"\x5C\xA1\xAB\x14"), False),
    ("astc-blockx-zero.astc", "astc", "block_x = 0 (illegal)",
     lambda: astc(bx=0), False),
    ("astc-blockx-nonstd.astc", "astc", "block_x = 5 (not in the legal block-size set)",
     lambda: astc(bx=5), False),
    ("astc-dim-overflow.astc", "astc", "dim_x = 0xFFFFFF",
     lambda: astc(w=0xFFFFFF), False),
    ("astc-dim-zero.astc", "astc", "dim_x = 0",
     lambda: astc(w=0), False),
    ("astc-zblocks.astc", "astc", "header with zero block bytes",
     lambda: astc(blocks=0), False),
    ("astc-trunc-half.astc", "astc", "file cut in half",
     lambda: astc()[:len(astc()) // 2], False),

    ("dds-magic-flip.dds", "dds", "first magic byte corrupted",
     lambda: dds(magic=b"XDS "), False),
    ("dds-dim-overflow.dds", "dds", "width = 0x7FFFFFFF",
     lambda: dds(w=0x7FFFFFFF, pitch=12), False),
    ("dds-mipcount-64.dds", "dds", "mipMapCount = 64 with no mip data",
     lambda: dds(flags=0x00042009, mips=64), False),
    ("dds-pitch-lie.dds", "dds", "pitchOrLinearSize far beyond the file",
     lambda: dds(pitch=0xFFFFFF), False),
    ("dds-pfsize-zero.dds", "dds", "pixel format size field = 0",
     lambda: dds(pfsize=0), False),
    ("dds-trunc-half.dds", "dds", "file cut in half",
     lambda: dds()[:len(dds()) // 2], False),
]


def _ktx_kv_lie():
    """KTX whose bytesOfKeyValueData field lies beyond the file end.

    Header layout after the 12-byte magic: 13 u32 LE fields — endianness,
    glType, glTypeSize, glFormat, glInternalFormat, glBaseInternalFormat,
    pixelWidth, pixelHeight, pixelDepth, numberOfArrayElements, numberOfFaces,
    numberOfMipmapLevels, bytesOfKeyValueData. So bytesOfKeyValueData sits at
    12 + 12*4 = 60 (not 56, which is numberOfMipmapLevels).
    """
    out = bytearray(ktx(kv=b"\x00" * 8))
    out[60:64] = U32.pack(0xFFFFFF)
    return bytes(out)


def build_files():
    return [(name, cls, note, fn(), valid) for name, cls, note, fn, valid in SPEC]


def main():
    ap = argparse.ArgumentParser(
        description="ASTC/DDS/KTX corpus generator for the on-device `astcfuzz` probe")
    sub = ap.add_subparsers(dest="mode", required=True)
    g = sub.add_parser("gen", help="write the corpus tree + manifest")
    g.add_argument("--out", default="results/astc_corpus")
    sub.add_parser("list", help="print the manifest")
    a = ap.parse_args()

    files = build_files()
    if a.mode == "list":
        for name, cls, note, data, valid in files:
            print(f"  {name:28s} {cls:8s} {len(data):6d}B baseline_valid={valid}  # {note}")
        return 0

    root = os.path.abspath(a.out)
    for cls in ("ktx", "astc", "dds"):
        os.makedirs(os.path.join(root, cls), exist_ok=True)
    manifest = []
    for name, cls, note, data, valid in files:
        sub = {"control": "", "ktx": "ktx", "astc": "astc", "dds": "dds"}[cls]
        dest = os.path.join(root, sub, name) if sub else os.path.join(root, name)
        with open(dest, "wb") as f:
            f.write(data)
        manifest.append({"name": name, "class": cls, "note": note,
                         "bytes": len(data), "baseline_valid": valid})
    with open(os.path.join(root, "manifest.json"), "w") as f:
        json.dump({"tool": "astc_corpus_gen.py",
                   "consumer": "AstcProbe.run (JBApp/AstcProbe.swift)",
                   "push": "flatten ktx/astc/dds files into Documents/astc_vectors "
                           "(manifest stays host-side)",
                   "files": manifest}, f, indent=1)
    n = len(files)
    print(f"[+] {root}: {n} files "
          f"(1 ImageIO-decodable PNG control, 2 structural controls, {n - 3} mutants)")
    print(f"    push (flat, manifest stays host-side):")
    print(f"      for f in {root}/ktx/* {root}/astc/* {root}/dds/* {root}/control*; do")
    print(f"        python3 lab/spby_remote.py push \"$f\" astc_vectors/$(basename \"$f\")")
    print(f"      done")
    return 0


if __name__ == "__main__":
    sys.exit(main())
