#!/usr/bin/env python3
"""Decompress an LZFSE stream using macOS libcompression via ctypes.

Handles kernelcache payloads with the bvx2 magic (LZFSE streams used by
iOS 18+ / macOS 15+ kernelcaches). Falls back to raw copy if the input is
already uncompressed.

Stdlib only (ctypes). Usage: lzfse_decompress.py <in> <out>
"""
import ctypes
import ctypes.util
import sys

MAGIC_BVX2 = b"bvx2"

# compression_decode_buffer lives in libcompression, not libSystem.
_complib = ctypes.util.find_library("compression")
_lib = ctypes.CDLL(_complib or "/usr/lib/libcompression.dylib")
_lib.compression_decode_buffer.argtypes = [
    ctypes.c_void_p, ctypes.c_size_t,  # dst, dst_size
    ctypes.c_void_p, ctypes.c_size_t,  # src, src_size
    ctypes.c_void_p, ctypes.c_int,     # scratch (unused), algorithm
]
_lib.compression_decode_buffer.restype = ctypes.c_size_t

COMPRESSION_LZFSE = 0x801


def lzfse_decompress(data: bytes) -> bytes:
    src = ctypes.create_string_buffer(data, len(data))
    # compression_decode_buffer() returns 0 BOTH when the stream is invalid
    # and when the destination buffer is too small, so a single guessed
    # capacity cannot tell those apart. Grow and retry before declaring the
    # stream bad; the old fixed 32x guess reported a false failure for any
    # payload that expands further than that.
    for multiplier in (32, 128, 512):
        dst_size = len(data) * multiplier
        dst = ctypes.create_string_buffer(dst_size)
        out = _lib.compression_decode_buffer(
            ctypes.cast(dst, ctypes.c_void_p), dst_size,
            ctypes.cast(src, ctypes.c_void_p), len(data),
            None, COMPRESSION_LZFSE,
        )
        if out:
            return dst.raw[:out]
    raise RuntimeError("lzfse decompression failed (is input really LZFSE, "
                       "or is the destination still too small?)")


def main() -> int:
    src, dst = sys.argv[1], sys.argv[2]
    data = open(src, "rb").read()
    if data[:4] != MAGIC_BVX2:
        # The magic must be at offset 0 for libcompression to accept the
        # stream. A container that carries it further in is an IM4P wrapper
        # (observed: lab/kc/kernel-24A446.bvx2 has `bvx2` at offset 55), so
        # name the missing step instead of failing opaquely.
        where = data.find(MAGIC_BVX2, 0, 64)
        if where > 0:
            raise SystemExit(
                f"{src}: not a raw LZFSE stream — the 'bvx2' magic is at "
                f"offset {where}, which makes this an IM4P container. Run "
                f"lab/im4p_extract.py <in> <out.payload> first, then "
                f"decompress the payload.")
        raise SystemExit(f"{src}: not an LZFSE (bvx2) stream; no action taken")
    try:
        out = lzfse_decompress(data)
    except RuntimeError as exc:
        raise SystemExit(f"{src}: {exc}")
    with open(dst, "wb") as fh:
        fh.write(out)
    print(f"decompressed {len(data)} -> {len(out)} bytes -> {dst}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
