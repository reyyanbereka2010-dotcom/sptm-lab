#!/usr/bin/env python3
"""List/extract kexts from an iOS 18-style kernelcache (split kext fileset).

The decompressed kernelcache is one big arm64e Mach-O; each kext is a
separate Mach-O referenced by an LC_FILESET_ENTRY load command pointing
at an offset within the file.

Stdlib only. Usage: kext_extract.py <kernelcache> [name-filter ...]
  - without a filter: list all fileset entries
  - with a filter: extract matching kexts to lab/kc/<name>.kext
"""
import struct
import sys
import re

LC_FILESET_ENTRY = 0x35 | 0x80000000  # 0x34 is LC_DYLD_CHAINED_FIXUPS


def entries(data: bytes):
    (magic,) = struct.unpack_from("<I", data, 0)
    if magic == 0xfeedfacf:
        ncmd_off = 16
        cmd_off = 32
        base = 0
    elif magic == 0xcffaedfe:
        (magic2, cputype) = struct.unpack_from("<II", data, 0)
        ncmd_off = 16
        cmd_off = 32
        base = 0
    else:
        raise SystemExit(f"unsupported magic {magic:#x}")
    (ncmds, _) = struct.unpack_from("<II", data, ncmd_off)
    out = []
    off = cmd_off
    for _ in range(ncmds):
        cmd, size = struct.unpack_from("<II", data, off)
        if cmd == LC_FILESET_ENTRY:
            vmaddr, fileoff, entry_id = struct.unpack_from("<QQQ", data, off + 8)
            raw = data[off + entry_id: off + size]
            name = raw.split(b"\x00")[0].decode("utf-8", "replace")
            out.append((fileoff, name))
        off += size
    return out


def main() -> int:
    path = sys.argv[1]
    filters = sys.argv[2:]
    data = open(path, "rb").read()
    all_entries = entries(data)
    for idx, (entry_off, name) in enumerate(all_entries):
        keep = not filters or any(f.lower() in name.lower() for f in filters)
        if not keep:
            continue
        size = all_entries[idx + 1][0] - entry_off if idx + 1 < len(all_entries) else 0
        print(f"{entry_off:#010x}  {name}")
        if filters:
            out_path = f"lab/kc/{name}.kext"
            with open(out_path, "wb") as fh:
                fh.write(data[entry_off: entry_off + size or None])
            print(f"  -> wrote {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
