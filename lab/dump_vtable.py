#!/usr/bin/env python3
"""Dump + decode a kernelcache vtable (chained-fixup pointers -> VMAs).

Usage: dump_vtable.py <vmaddr> <entry_count> [fileoff_base]
"""
import struct
import sys

KC_PATH = "lab/kc/kernel.decompressed"
KC_BASE = 0xFFFFFFF007004000


def load():
    return open(KC_PATH, "rb").read()


def decode(value):
    is_auth = bool(value >> 63)
    target = value & (0xFFFFFFFF if is_auth else 0xFFFFFFFFF)
    return is_auth, target


def main() -> int:
    vmaddr = int(sys.argv[1], 0)
    count = int(sys.argv[2], 0)
    data = load()
    off = vmaddr - KC_BASE
    print(f"vtable @ {vmaddr:#x} (fileoff {off:#x}), {count} entries:")
    for i in range(count):
        v = struct.unpack_from("<Q", data, off + i * 8)[0]
        is_auth, target = decode(v)
        vm = KC_BASE + target
        print(f"  [{i:3}] +{(i * 8):#06x} raw={v:#018x} -> {vm:#x}"
              f" {'AUTH' if is_auth else 'rel '}{'  <NULL>' if v == 0 else ''}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
