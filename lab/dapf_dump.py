#!/usr/bin/env python3
"""§10.8: extract the full per-DART `dapf-instance-*` blobs from the raw
DeviceTree and decode them into the per-DART slice JSON consumed by
`sptm_core.DapfFilter`.

The live `diagnostics` IORegistry path returns a tree skeleton only (no
entry properties — verified 2026-10-26 against all 311 entries), so the
on-device DAPF read comes from the DeviceTree blobs instead. The DT
blobs were present in the recon captures all along; the JSON dumps
truncate blobs to their first 64 bytes (`parse_devicetree.decode_value`),
which is why the slices seemed to need a live read.

Blob format (observed on 24A446/24B5099f, dart-* nodes) — array of
    52-byte entries, one per protection slice:

    slice := { u64 start, u64 end, u32 flags(=1), u8 reserved[28], u32 perms(=0x10300) }

    `start` and `end` are both inclusive in the raw blob (end values are
    unaligned, e.g. 0x211eedf07, 0xfffffffff); the emitted JSON converts
    `end` to exclusive to match `sptm_core.DapfSlice`.

    The layout was reverse-engineered from the dart-pmp blob and pinned
    against the operator-observed (§3.2/[O]) values 0x20001c000,
    0x2002c4000 and 0x211eedf07, which appear verbatim as slice
    start/end.

    Usage: dapf_dump.py <dtree> [<dtree> ...] [--json OUT] [--per-dart DIR]
"""
import argparse
import json
import struct
import sys
from pathlib import Path

PROP_NAME_LEN = 32
PROP_LENGTH_MASK = 0x7FFFFFFF

SLICE_SIZE = 52
SLICE = struct.Struct("<QQI28sI")  # start, end, flags, reserved[28], perms


def parse_node_raw(buf: bytes, off: int) -> tuple[dict, int]:
    nprops, nchildren = struct.unpack_from("<II", buf, off)
    off += 8
    props: dict = {}
    for _ in range(nprops):
        raw_name = buf[off:off + PROP_NAME_LEN]
        name = raw_name.split(b"\x00", 1)[0].decode()
        off += PROP_NAME_LEN
        (raw_len,) = struct.unpack_from("<I", buf, off)
        length = raw_len & PROP_LENGTH_MASK
        off += 4
        props[name] = buf[off:off + length]
        off += (length + 3) & ~3
    children = []
    for _ in range(nchildren):
        child, off = parse_node_raw(buf, off)
        children.append(child)
    return {"props": props, "children": children}, off


def walk(node: dict, out: list) -> None:
    out.append(node)
    for child in node["children"]:
        walk(child, out)


def decode_blob(blob: bytes) -> dict:
    """Decode a `dapf-instance-*` blob: array of 52-byte entries
    { u64 start, u64 end, u32 flags, u8 reserved[28], u32 perms }
    (8 + 8 + 4 + 28 + 4 = 52 bytes; see SLICE above).

    Layout pinned against the operator-observed dart-pmp values
    (§3.2/[O]): slice 0 start == 0x20001c000, slice 8 start == 0x2002c4000,
    slice 14 end == 0x211eedf07, and every observed blob length is an
    exact multiple of 52.
    """
    if len(blob) % SLICE_SIZE != 0:
        raise ValueError(f"blob len {len(blob)} not a multiple of {SLICE_SIZE}")
    slices = []
    flags_seen = set()
    perms_seen = set()
    reserved_ok = True
    for off in range(0, len(blob), SLICE_SIZE):
        start, end, flags, reserved, perms = SLICE.unpack_from(blob, off)
        slices.append((start, end))
        flags_seen.add(flags)
        perms_seen.add(perms)
        if reserved != b"\x00" * 28:
            reserved_ok = False
    return {
        "slices": slices,
        "n_slices": len(slices),
        # ok iff the 28 reserved bytes are zero (uniform flags/perms values
        # are expected and reported, not required)
        "ok": reserved_ok,
        "flags": sorted(flags_seen),
        "perms": sorted(perms_seen),
        "blob_len": len(blob),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("dtree", nargs="+", type=Path)
    ap.add_argument("--json", type=Path, help="write aggregate per-DART slice JSON")
    ap.add_argument("--per-dart", type=Path, dest="per_dart", metavar="DIR",
                    help="write one DapfFilter.from_json file per DART into DIR")
    args = ap.parse_args()

    per_dart: dict[str, dict] = {}
    for src in args.dtree:
        buf = src.read_bytes()
        root, end = parse_node_raw(buf, 0)
        if end != len(buf):
            print(f"!! {src}: parse overran blob ({end} > {len(buf)})", file=sys.stderr)
        nodes: list = []
        walk(root, nodes)
        print(f"=== {src.name}: {len(nodes)} nodes, parsed {end}/{len(buf)} bytes")
        for node in nodes:
            props = node["props"]
            name = str(props.get("name", b""), errors="replace").rstrip("\x00")
            for key, blob in props.items():
                if b"dapf" not in key.lower().encode():
                    continue
                decoded = decode_blob(blob)
                status = "OK " if decoded["ok"] else "?? "
                print(f"  [{status}] {name}.{key} flags={decoded['flags']} "
                      f"perms={decoded['perms']} slices={decoded['n_slices']} "
                      f"({decoded['blob_len']} bytes)")
                if not decoded["ok"]:
                    print(f"     raw first 32 bytes: {blob[:32].hex()}")
                per_dart.setdefault(name, {}) [key] = {
                    "source": str(src),
                    "prop": key,
                    "flags": decoded["flags"],
                    "perms": decoded["perms"],
                    "slices": [
                        # blob end is inclusive; DapfFilter expects exclusive
                        {"start": hex(s), "end": hex(e + 1)} for s, e in decoded["slices"]
                    ],
                }

    if args.json:
        args.json.write_text(json.dumps(per_dart, indent=1))
        print(f"\n-> {args.json}: {len(per_dart)} dart nodes")
    if args.per_dart:
        args.per_dart.mkdir(parents=True, exist_ok=True)
        for dart, instances in sorted(per_dart.items()):
            for key, info in sorted(instances.items()):
                out = {
                    "dart": dart,
                    "slices": info["slices"],
                    "source": info["source"],
                    "prop": info["prop"],
                    "flags": info["flags"],
                    "perms": info["perms"],
                }
                path = args.per_dart / f"{dart}.{key}.json"
                path.write_text(json.dumps(out, indent=1))
                print(f"-> {path}: {len(out['slices'])} slices")
    return 0


if __name__ == "__main__":
    sys.exit(main())
