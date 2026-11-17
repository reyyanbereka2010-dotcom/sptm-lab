#!/usr/bin/env python3
"""Parse a decoded Apple DeviceTree blob (payload of DeviceTree.<board>.im4p)
and report the SPTM/DART-relevant knobs per node.

Apple/XNU serialized DT format (pexpert/libsa "DeviceTree"):
    node    := u32 nprops, u32 nchildren, prop{nprops}, node{nchildren}
    prop    := char name[32] (NUL-padded), u32 length, value[length] (4-padded)

Reads bytes only. Standard library only.
Usage: parse_devicetree.py <decoded.dtree>
"""

from __future__ import annotations

import json
import struct
import sys
from pathlib import Path

PROP_NAME_LEN = 32
# High bit(s) of the property length field carry flag bits, not length
# (observed: `regulatory-model-number` with length 0x80000011 on 24B5099f).
PROP_LENGTH_MASK = 0x7FFFFFFF

SPTM_KNOB_SUBSTRINGS = (
    "gmmu", "tlbi", "retype", "pte-remap", "pt-remap", "relaxed",
    "ungang", "gapf", "protection-slice", "dapf", "dart", "iommu",
    "sptm", "txm", "exclaves",
)

WHITELIST_KEYS = ("name", "compatible", "dart-id", "reg",
                  "clock-protection-slice-index")


def decode_value(value: bytes):
    n = len(value)
    if n == 4:
        u = struct.unpack("<I", value)[0]
        return {"u32": u, "hex": f"0x{u:x}"}
    if n == 8:
        u = struct.unpack("<Q", value)[0]
        return {"u64": u, "hex": f"0x{u:x}"}
    if n >= 16 and n % 8 == 0:
        words = struct.unpack(f"<{n // 8}Q", value)
        return [{"hex": f"0x{w:x}"} for w in words]
    if n == 0:
        return ""
    stripped = value.rstrip(b"\x00")
    try:
        text = stripped.decode("ascii")
        if text and all(32 <= ord(c) < 127 for c in text):
            return text
    except UnicodeDecodeError:
        pass
    return {"bytes": n, "hex64": value[:64].hex()}


def parse_node(buf: bytes, off: int, parent_path: str, fallback_name: str = ""):
    """Parse one node and return it with the next offset.

    A node's `__path` is built from its OWN `name` property: the serialized
    DT stores the name as a property of the node it labels, not of the
    parent. Reading the parent's `name` here (the earlier behaviour) shifted
    every label up one level, so all of a node's children reported the same
    path. `fallback_name` is only used when the node carries no `name`.
    """
    nprops, nchildren = struct.unpack_from("<II", buf, off)
    off += 8
    props: dict = {}
    raw_name_bytes = None
    for _ in range(nprops):
        raw_name = buf[off:off + PROP_NAME_LEN]
        name = raw_name.split(b"\x00", 1)[0].decode("ascii", "replace")
        off += PROP_NAME_LEN
        (raw_len,) = struct.unpack_from("<I", buf, off)
        length = raw_len & PROP_LENGTH_MASK
        off += 4
        value = buf[off:off + length]
        props[name] = decode_value(value)
        if name == "name":
            # Keep the raw bytes: decode_value maps exactly-4-byte and
            # exactly-8-byte values to integers, and real DT node names
            # ("i2c0", "uart") are exactly those widths.
            raw_name_bytes = value
        off += (length + 3) & ~3
    if raw_name_bytes:
        leaf = raw_name_bytes.split(b"\x00", 1)[0].decode("ascii", "replace")
    else:
        leaf = fallback_name
    # The root's own `name` ("device-tree") now labels the root, and its
    # children hang below it — previously the root stayed "" and its first
    # level of children was mislabelled with the root's name.
    if leaf:
        path = f"{parent_path}/{leaf}" if parent_path else f"/{leaf}"
    else:
        path = parent_path
    # `__name` keeps the raw node name for filters. `props["name"]` stays in
    # its decoded shape (int/dict for 4/8-byte names like "sgx"), which
    # test_parser_robustness depends on.
    node = {"__path": path, "__name": leaf, "props": props, "children": []}
    for i in range(nchildren):
        child, off = parse_node(buf, off, path, f"child{i}")
        node["children"].append(child)
    return node, off


def walk(node: dict, out: list):
    out.append(node)
    for child in node["children"]:
        walk(child, out)


def is_target(node: dict) -> bool:
    """Match DART/GPU nodes by raw `__name`, not decoded `props['name']`.

    `decode_value` turns 4-byte names like `sgx` into an int/dict, so
    `str(props['name'])` is not the node name and misses the GPU node.
    """
    name = str(node.get("__name", "")).lower()
    if any(t in name for t in ("dart", "sgx", "gpu")):
        return True
    props = node.get("props", {})
    return any(
        any(sub in str(k).lower() for sub in SPTM_KNOB_SUBSTRINGS)
        for k in props
    )


def main() -> int:
    src = Path(sys.argv[1])
    buf = src.read_bytes()
    root, end = parse_node(buf, 0, "")
    if end != len(buf):
        # Both directions matter: a short read leaves DT bytes unexplained,
        # and an overrun means a length field was misread.
        print(f"!! DeviceTree parse mismatch: consumed {end} of "
              f"{len(buf)} bytes", file=sys.stderr)

    nodes: list = []
    walk(root, nodes)
    out_json = src.with_suffix(".dtree.json")
    out_json.write_text(json.dumps(nodes, indent=1, default=str))

    print(f"# DeviceTree knobs — {src.name}")
    print(f"blob {len(buf)} B, parsed {end} B, {len(nodes)} nodes "
          f"-> {out_json}\n")

    hits = [n for n in nodes if is_target(n)]
    for node in hits:
        props = node["props"]
        print(f"## {node.get('__path', node.get('__name', '?'))}")
        for k, v in sorted(props.items()):
            key = str(k).lower()
            if any(sub in key for sub in SPTM_KNOB_SUBSTRINGS) \
                    or k in WHITELIST_KEYS:
                print(f"- {k} = {v}")
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
