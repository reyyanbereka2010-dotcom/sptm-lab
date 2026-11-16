#!/usr/bin/env python3
"""Unit test for lab/astc_corpus_gen.py — the ASTC/DDS/KTX corpus generator
for the on-device `astcfuzz` probe (flat files under Documents/astc_vectors).

  python3 lab/test_astc_corpus_gen.py
"""
import binascii
import os
import struct
import sys
import tempfile
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import astc_corpus_gen as A                              # noqa: E402

FILES = {f[0]: f for f in A.build_files()}               # name -> tuple


def test_png_control_is_a_valid_png():
    data = FILES["control-png-1x1.png"][3]
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    off = 8
    chunks = []
    while off < len(data):
        ln = struct.unpack(">I", data[off:off + 4])[0]
        tag = data[off + 4:off + 8]
        body = data[off + 8:off + 8 + ln]
        crc = struct.unpack(">I", data[off + 8 + ln:off + 12 + ln])[0]
        assert crc == binascii.crc32(tag + body) & 0xFFFFFFFF, f"CRC {tag}"
        chunks.append((tag, body))
        off += 12 + ln
    assert off == len(data) and [t for t, _ in chunks] == [b"IHDR", b"IDAT", b"IEND"]
    ihdr = chunks[0][1]
    assert struct.unpack(">IIBBBBB", ihdr) == (1, 1, 8, 0, 0, 0, 0)
    # IDAT: filter byte 0 + one 0x80 pixel
    assert zlib.decompress(chunks[1][1]) == b"\x00\x80"


def test_ktx_header_fields_roundtrip():
    data = FILES["control-ktx-astc-4x4.ktx"][3]
    assert data[:12] == A.KTX_MAGIC
    (endian, gltype, gltypesize, glformat, internal, base, w, h, d, arr,
     faces, levels, kv) = struct.unpack("<13I", data[12:12 + 52])
    assert endian == 0x04030201
    assert (gltype, gltypesize, glformat) == (0, 1, 0)
    assert internal == A.KTX_ASTC_4x4 and base == A.KTX_RGBA
    assert (w, h, d, arr, faces, levels, kv) == (4, 4, 0, 0, 1, 1, 0)
    isize = struct.unpack("<I", data[64:68])[0]
    assert isize == 16 and len(data) == 68 + 16


def test_astc_header_fields_roundtrip():
    data = FILES["control-ktx-astc-4x4.ktx"][3]
    assert len(data) > 68
    raw = FILES["astc-magic-flip.astc"][3]
    assert raw[0:3] == b"\x5C\xA1\xAB"          # same magic family, byte 3 flipped
    assert raw[3] == 0x14
    ctrl = A.astc()                              # builder directly
    bx, by, bz = ctrl[4], ctrl[5], ctrl[6]
    dx = struct.unpack("<I", ctrl[7:10] + b"\x00")[0]
    assert (bx, by, bz, dx) == (4, 4, 1, 4)
    assert len(ctrl) == 16 + 16 * 1


def test_dds_header_fields_roundtrip():
    data = FILES["control-dds-rgb8-4x4.dds"][3]
    assert data[:4] == b"DDS "
    size, flags, h, w, pitch = struct.unpack("<5I", data[4:24])
    assert size == 124 and h == 4 and w == 4
    assert flags & 0x1007                        # CAPS|HEIGHT|WIDTH|PIXELFORMAT
    pf_size, pf_flags, fourcc, rgbbits = struct.unpack("<4I", data[76:92])
    assert pf_size == 32 and pf_flags == 0x40    # DDPF_RGB, no fourcc
    assert rgbbits == 24
    # 4-byte magic + 124-byte header (the size field counts itself) + 48 px
    assert len(data) == 128 + 48


def test_named_mutations_actually_landed():
    def fields_ktx(name):
        d = FILES[name][3]
        return struct.unpack("<13I", d[12:64])
    assert fields_ktx("ktx-dim-overflow.ktx")[6] == 0xFFFFFFFF
    assert fields_ktx("ktx-dim-zero.ktx")[6] == 0
    assert fields_ktx("ktx-internal-unknown.ktx")[4] == 0xDEAD0000
    assert fields_ktx("ktx-levelcount-64.ktx")[11] == 64
    # kvdata lie: field > file size
    assert fields_ktx("ktx-kvdata-lie.ktx")[12] == 0xFFFFFF
    assert len(FILES["ktx-kvdata-lie.ktx"][3]) < 0xFFFFFF

    assert FILES["astc-blockx-zero.astc"][3][4] == 0
    assert FILES["astc-blockx-nonstd.astc"][3][4] == 5
    dx = struct.unpack("<I", FILES["astc-dim-overflow.astc"][3][7:10] + b"\x00")[0]
    assert dx == 0xFFFFFF

    def fields_dds(name):
        d = FILES[name][3]
        return struct.unpack("<4I", d[8:24])
    assert fields_dds("dds-dim-overflow.dds")[2] == 0x7FFFFFFF    # w field pos
    assert FILES["dds-magic-flip.dds"][3][:4] == b"XDS "


def test_truncations_are_real():
    for name, ctrl in (("ktx-trunc-half.ktx", "control-ktx-astc-4x4.ktx"),
                       ("astc-trunc-half.astc", None),
                       ("dds-trunc-half.dds", "control-dds-rgb8-4x4.dds")):
        d = FILES[name][3]
        assert len(d) < len(FILES[ctrl][3]) if ctrl else len(d) <= 16


def test_every_file_is_small_and_named():
    for name, _cls, _note, data, _v in A.build_files():
        assert len(data) < 4096, f"{name} too large for a flat push: {len(data)} B"
        assert name and not name.startswith(".")


def test_gen_writes_tree_and_manifest():
    orig = sys.argv
    try:
        with tempfile.TemporaryDirectory() as td:
            out = os.path.join(td, "corpus")
            sys.argv = ["astc_corpus_gen.py", "gen", "--out", out]
            rc = A.main()
            assert rc == 0
            import json
            man = json.load(open(os.path.join(out, "manifest.json")))
            assert len(man["files"]) == len(A.SPEC)
            for name, _cls, _note, data, _v in A.build_files():
                sub = {"control": "", "ktx": "ktx", "astc": "astc",
                       "dds": "dds"}[_cls]
                p = os.path.join(out, sub, name) if sub else os.path.join(out, name)
                assert os.path.exists(p), p
                assert open(p, "rb").read() == data
            # manifest.json must NOT live inside a pushed subdir class
            assert not os.path.exists(os.path.join(out, "ktx", "manifest.json"))
    finally:
        sys.argv = orig


if __name__ == "__main__":
    fails = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print(f"PASS {name}")
            except Exception as e:                              # noqa: BLE001
                fails += 1
                print(f"FAIL {name}: {e!r}")
    print(f"\n{'all tests passed' if not fails else f'{fails} FAILED'}")
    sys.exit(1 if fails else 0)
