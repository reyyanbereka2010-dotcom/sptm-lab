#!/usr/bin/env python3
"""Find where parse_devicetree's parse_node fails and dump context."""
import sys
import struct

sys.path.insert(0, "lab")
from parse_devicetree import parse_node  # noqa: E402

buf = open(sys.argv[1], "rb").read()

try:
    root, end = parse_node(buf, 0, "")
    print(f"parsed to {end} / {len(buf)}")
    sys.exit(0)
except struct.error as e:
    print(f"failed: {e}")

# instrument a copy that records the deepest node reached
best = {"off": 0, "path": ""}


def parse_dbg(buf, off, path):
    nprops, nchildren = struct.unpack_from("<II", buf, off)
    off += 8
    if off > best["off"]:
        best["off"], best["path"] = off, path
    props = {}
    for i in range(nprops):
        raw = buf[off:off + 32]
        name = raw.split(b"\x00", 1)[0].decode("ascii", "replace")
        off += 32
        (length,) = struct.unpack_from("<I", buf, off)
        off += 4
        props[name] = buf[off:off + length]
        off += (length + 3) & ~3
    child = str(props.get("name", "?"))
    for _ in range(nchildren):
        parse_dbg(buf, off, f"{path}/{child}")
        if off > len(buf):
            return
        # can't recurse properly; bail at depth for now
        return
    return props


try:
    parse_dbg(buf, 0, "")
except struct.error as e:
    print(f"dbg failed at: {best}")

print(f"deepest offset: {best['off']} path: {best['path']}")
start = max(0, best["off"] - 64)
print(buf[start:best["off"] + 64].hex(" "))
