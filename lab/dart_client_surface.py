#!/usr/bin/env python3
"""docs/design/BYPASS_DESIGN.md §10 step 4: the IODARTClient selector surface.

Locates com.apple.driver.IODARTFamily in the decompressed 24A446
kernelcache and enumerates, [O], from its bytes only:

  * every __TEXT/__cstring and __TEXT/__const printable string, and
  * every candidate IOKit user-client selector name (SelectorMap /
    `IOUserClientMethod`-style tables live in __const), plus
  * every com.apple.* entitlement-looking string in the kext image.

Strings are evidence, not proof of reachability: a selector name in
__const shows the code path exists, not that an unprivileged client
may call it. Entitlement strings are tagged where found.

Usage: dart_client_surface.py <kernel.decompressed>
"""
import struct
import sys
import re

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from dart_kext_analyze import find_fileset_entries  # noqa: E402

ENTITLEMENT_RE = re.compile(r"^[a-z0-9]+(\.[a-z0-9-]+){2,}$")


def sections(data, base):
    """(segname, sectname, addr, size, fileoff) for a kext header at base."""
    ncmds = struct.unpack_from("<I", data, base + 16)[0]
    off = base + 32
    out = []
    for _ in range(ncmds):
        cmd, size = struct.unpack_from("<II", data, off)
        if cmd == 0x19:  # LC_SEGMENT_64
            segname = data[off + 8: off + 24].rstrip(b"\0").decode()
            nsects = struct.unpack_from("<I", data, off + 64)[0]
            so = off + 72
            for _ in range(nsects):
                sect = data[so: so + 16].rstrip(b"\0").decode()
                addr, sz = struct.unpack_from("<QQ", data, so + 32)
                fo = struct.unpack_from("<I", data, so + 48)[0]
                out.append((segname, sect, addr, sz, fo))
                so += 80
        off += size
    return out


def strings_in(blob, minlen=6):
    cur, start = [], 0
    for i, b in enumerate(blob + b"\0"):
        if 32 <= b < 127:
            if not cur:
                start = i
            cur.append(b)
        else:
            if len(cur) >= minlen:
                yield start, bytes(cur).decode("ascii", "replace")
            cur = []
    return


def main() -> int:
    path = sys.argv[1] if len(sys.argv) > 1 else "lab/kc/kernel-24A446.decompressed"
    data = open(path, "rb").read()
    entries = find_fileset_entries(data)
    print(f"{path}: {len(entries)} fileset entries")

    darts = [(fo, vm, nm) for fo, vm, nm in entries if "DART" in nm]
    if not darts:
        raise SystemExit("no *DART* fileset entries found")
    for fo, vm, nm in darts:
        print(f"  {nm}: fileoff={fo:#x} vmaddr={vm:#x}")

    for fo, vm, nm in darts:
        print(f"\n=== {nm} ===")
        for seg, sect, addr, sz, so in sections(data, fo):
            if so == 0 or sz == 0:
                print(f"  {seg} {sect}: empty (no fileoff)")
                continue
            blob = data[so: so + sz]
            if sect not in ("__cstring", "__const"):
                continue
            ss = list(strings_in(blob))
            print(f"  {seg} {sect}: {len(ss)} strings")
            for off, s in ss:
                kind = ""
                if re.match(r"^[a-z][a-zA-Z0-9_]{2,40}$", s):
                    kind = "  (selector-like)"
                if ENTITLEMENT_RE.match(s) and "." in s:
                    kind = "  (entitlement-like)"
                print(f"    {off:#08x}  {s!r}{kind}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
