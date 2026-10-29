#!/usr/bin/env python3
"""Extract the payload blob from an IM4P container (e.g. DeviceTree.<board>.im4p).

Container is an ASN.1 DER SEQUENCE of elements, typically:
    SEQUENCE
      IA5String "IM4P"            (image type)
      IA5String "<tag>"           (e.g. "dtre" for DeviceTree)
      IA5String "<description>"   (e.g. "EmbeddedDeviceTree...")
      OCTET STRING <payload>      (the blob we want)
      OCTET STRING <preward>      (optionally, PA-style footer)
      ...

Stdlib only, reads bytes only.
Usage: im4p_extract.py <in.im4p> <out.blob>
"""
import sys


def read_tlv(buf, off):
    if off + 2 > len(buf):
        raise ValueError(f"truncated TLV header at offset {off}")
    tag = buf[off]
    off += 1
    length = buf[off]
    off += 1
    if length & 0x80:
        n = length & 0x7f
        if off + n > len(buf):
            raise ValueError(f"truncated TLV length at offset {off}")
        length = int.from_bytes(buf[off:off + n], "big")
        off += n
    if off + length > len(buf):
        raise ValueError(f"TLV value overruns buffer at offset {off}")
    return tag, buf[off:off + length], off + length


def main() -> int:
    src, dst = sys.argv[1], sys.argv[2]
    buf = open(src, "rb").read()

    off = 0
    if not buf:
        raise SystemExit("empty input")
    if len(buf) < 2:
        raise SystemExit("truncated input")
    if buf[off] == 0x30:  # SEQUENCE
        length = buf[off + 1]
        off += 2
        if length & 0x80:
            n = length & 0x7f
            if off + n > len(buf):
                raise SystemExit("truncated SEQUENCE length")
            off += n
    image_type = b""
    tag = b""
    payload = None
    try:
        while off < len(buf):
            elem_tag, value, off = read_tlv(buf, off)
            if elem_tag == 0x16:  # IA5String
                if not image_type:
                    image_type = value
                elif not tag:
                    tag = value
                print(f"IA5String: {value!r}")
            elif elem_tag == 0x04:  # OCTET STRING
                if payload is None and tag:
                    payload = value
                    print(f"OCTET STRING: {len(value)} bytes")
            else:
                print(f"tag {elem_tag:#x}: {len(value)} bytes (skipped)")
    except ValueError as exc:
        raise SystemExit(f"{src}: malformed IM4P container: {exc}")
    if payload is None:
        raise SystemExit("no payload found")
    open(dst, "wb").write(payload)
    print(f"-> wrote {len(payload)} bytes to {dst}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
