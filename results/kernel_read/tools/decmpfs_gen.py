#!/usr/bin/env python3
"""decmpfs_gen.py — vector generator + macOS kernel validation for the
CVE-2026-113910 experiment (implements the `gen` and `os-verify` modes
designed in lab/decmpfs_sweep.py, which owns the format spec and hard rules).

Hard rules honoured here (from decmpfs_sweep.py):
  1. `gen` NEVER attaches anything to a readable file. It only writes
     byte-blobs (decmpfs.hex / rfork.bin / original.bin) + manifest.json.
  2. `os-verify` only accepts baseline-valid configs. Hostile vectors
     (zero-produce, etc.) are REFUSED on macOS — the Mac kernel is the
     operator's working machine, not a dev unit budgeted to panic.
  3. No pointer dereference. Only bytes + journal protocol.
  4. All results labeled [O] (measured) / [I] (inference) / [D] (design).

The 8-configuration chunk sweep (per reports/external_poc_crossref_2026-11-01.md):
  1. inline-valid          type 3, valid zlib, matching uncompressed_size  [control]
  2. chunked-valid         type 4, valid chunks summing to uncompressed_size [control]
  3. chunked-produce0-one  type 4, chunk 0 inflates to 0 bytes  [hypothesis]
  4. chunked-produce0-all  type 4, every chunk inflates to 0 bytes
  5. chunked-short         type 4, chunk inflates fewer bytes than the 64 KiB promise
  6. chunked-zlib-error    type 4, chunk stream corrupted mid-deflate
  7. chunked-oversize      uncompressed_size claims more than the chunks sum
  8. inline-truncated      type 3, zlib stream truncated mid-stream
"""
import hashlib
import json
import os
import struct
import sys
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from decmpfs_sweep import parse_xattr, parse_rsrc, CHUNK, build_rfork, zlib_produce0

CMPF_MAGIC = b"cmpf"
TYPE_ZLIB_INLINE = 3
TYPE_ZLIB_CHUNKED = 4
XATTR_NAME = "com.apple.decmpfs"
RF_NAME = "com.apple.ResourceFork"
# MARKER_CONFIGS


def pattern(n: int) -> bytes:
    return bytes((i * 7 + 3) % 251 for i in range(n))


def make_config(name: str):
    """Return (decmpfs_blob, rfork_blob, original_content, note)."""
    if name == "inline-valid":
        original = pattern(4096)
        blob = struct.pack("<4sIQ", CMPF_MAGIC, TYPE_ZLIB_INLINE, len(original)) \
            + zlib.compress(original, 9)
        return blob, b"", original, "control: type 3, valid zlib, sizes match"

    if name == "chunked-valid":
        original = pattern(2 * CHUNK)
        chunks = [original[:CHUNK], original[CHUNK:]]
        blob = struct.pack("<4sIQ", CMPF_MAGIC, TYPE_ZLIB_CHUNKED, len(original))
        return blob, build_rfork(chunks), original, "control: type 4, valid chunks"

    if name == "chunked-produce0-one":
        original = pattern(2 * CHUNK)
        chunks = [zlib_produce0(), zlib.compress(original[CHUNK:], 9)]
        blob = struct.pack("<4sIQ", CMPF_MAGIC, TYPE_ZLIB_CHUNKED, len(original))
        return blob, build_rfork(chunks), original, "chunk 0 produces 0 bytes"

    if name == "chunked-produce0-all":
        original = pattern(2 * CHUNK)
        chunks = [zlib_produce0(), zlib_produce0()]
        blob = struct.pack("<4sIQ", CMPF_MAGIC, TYPE_ZLIB_CHUNKED, len(original))
        return blob, build_rfork(chunks), original, "all chunks produce 0 bytes"

    if name == "chunked-short":
        original = pattern(2 * CHUNK)
        chunks = [zlib.compress(original[:CHUNK], 9), zlib.compress(original[CHUNK:CHUNK + 32768], 9)]
        blob = struct.pack("<4sIQ", CMPF_MAGIC, TYPE_ZLIB_CHUNKED, len(original))
        return blob, build_rfork(chunks), original, "chunk 1 inflates 32 KiB, not 64"

    if name == "chunked-zlib-error":
        original = pattern(2 * CHUNK)
        good = zlib.compress(original[CHUNK:], 9)
        bad = bytearray(zlib.compress(original[:CHUNK], 9))
        bad[len(bad) // 2] ^= 0xFF
        bad[len(bad) // 2 + 1] ^= 0x55
        chunks = [bytes(bad), good]
        blob = struct.pack("<4sIQ", CMPF_MAGIC, TYPE_ZLIB_CHUNKED, len(original))
        return blob, build_rfork(chunks), original, "chunk 0 corrupted mid-deflate"

    if name == "chunked-oversize":
        original = pattern(2 * CHUNK)
        chunks = [zlib.compress(original[:CHUNK], 9), zlib.compress(original[CHUNK:], 9)]
        blob = struct.pack("<4sIQ", CMPF_MAGIC, TYPE_ZLIB_CHUNKED, len(original) + CHUNK)
        return blob, build_rfork(chunks), original, "uncompressed_size claims 3 chunks"

    if name == "inline-truncated":
        original = pattern(4096)
        stream = zlib.compress(original, 9)
        stream = stream[:len(stream) // 2]
        blob = struct.pack("<4sIQ", CMPF_MAGIC, TYPE_ZLIB_INLINE, len(original)) + stream
        return blob, b"", original, "type 3 stream truncated mid-stream"

    raise ValueError(f"unknown config {name}")


CONFIGS = ["inline-valid", "chunked-valid", "chunked-produce0-one",
           "chunked-produce0-all", "chunked-short", "chunked-zlib-error",
           "chunked-oversize", "inline-truncated"]
BASELINE_VALID = {"inline-valid", "chunked-valid"}


def cmd_gen(out_dir: str) -> int:
    """Write per-config byte blobs + manifest. Never attaches to a file."""
    os.makedirs(out_dir, exist_ok=True)
    manifest = []
    for name in CONFIGS:
        blob, rfork, original, note = make_config(name)
        d = os.path.join(out_dir, name)
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "decmpfs.hex"), "w") as f:
            f.write(blob.hex())
        with open(os.path.join(d, "rfork.bin"), "wb") as f:
            f.write(rfork)
        with open(os.path.join(d, "original.bin"), "wb") as f:
            f.write(original)
        with open(os.path.join(d, "original.sha256"), "w") as f:
            f.write(hashlib.sha256(original).hexdigest() + "\n")
        manifest.append({
            "name": name,
            "note": note,
            "baseline_valid": name in BASELINE_VALID,
            "decmpfs_len": len(blob),
            "rfork_len": len(rfork),
            "original_len": len(original),
            "original_sha256": hashlib.sha256(original).hexdigest(),
        })
        print(f"[+] {name}: decmpfs={len(blob)}B rfork={len(rfork)}B original={len(original)}B")
    with open(os.path.join(out_dir, "manifest.json"), "w") as f:
        json.dump({"tool": "decmpfs_gen.py", "parser": "decmpfs_sweep.py",
                   "configs": manifest}, f, indent=2)
    print(f"[+] wrote {os.path.join(out_dir, 'manifest.json')}")
    return 0


def cmd_os_verify() -> int:
    """Attach ONLY baseline-valid configs to a temp file on this Mac, read
    back through the kernel's transparent decompression, verify, clean up."""
    import ctypes
    import ctypes.util
    import tempfile
    libc = ctypes.CDLL(ctypes.util.find_library("c"), use_errno=True)
    XATTR_CREATE = 0x0002
    results = []
    for name in sorted(BASELINE_VALID):
        blob, rfork, original, _ = make_config(name)
        fd, path = tempfile.mkstemp(suffix=".decmpfsv", dir=tempfile.gettempdir())
        os.close(fd)
        try:
            with open(path, "wb") as f:
                f.write(original)
            os.truncate(path, 0)
            if rfork:
                r = libc.setxattr(path.encode(), RF_NAME.encode(), rfork,
                                  len(rfork), 0, XATTR_CREATE)
                if r != 0:
                    en = ctypes.get_errno()
                    results.append((name, f"rfork setxattr errno {en}"))
                    continue
            r = libc.setxattr(path.encode(), XATTR_NAME.encode(), blob,
                              len(blob), 0, XATTR_CREATE)
            if r != 0:
                en = ctypes.get_errno()
                results.append((name, f"decmpfs setxattr errno {en} ({os.strerror(en)})"))
                continue
            with open(path, "rb") as f:
                got = f.read()
            ok = got == original
            results.append((name, "KERNEL DECOMPRESSED OK [O]" if ok
                            else f"MISMATCH got {len(got)}B"))
        finally:
            try:
                os.unlink(path)
            except OSError:
                pass
    for name, res in results:
        print(f"{name}: {res}")
    return 0 if all("OK" in r for _, r in results) else 1


def main() -> int:
    import argparse
    ap = argparse.ArgumentParser(
        description="CVE-2026-113910 decmpfs chunk sweep: gen + os-verify")
    sub = ap.add_subparsers(dest="mode", required=True)
    g = sub.add_parser("gen", help="generate vector blobs + manifest (no files touched)")
    g.add_argument("--out", default="results/decmpfs_vectors")
    sub.add_parser("os-verify", help="validate baseline-valid vectors against this Mac's kernel")
    args = ap.parse_args()
    if args.mode == "gen":
        return cmd_gen(args.out)
    return cmd_os_verify()


if __name__ == "__main__":
    main()
