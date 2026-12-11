#!/usr/bin/env python3
"""va_disasm.py — disassemble the decompressed kernelcache by virtual address.

[INPUT]: the top-level LC_SEGMENT_64 table of one kernelcache fileset, plus
         kcimage for device identity and per-kext VA attribution.
[OUTPUT]: per-instruction `addr mnemonic operands` on stdout; image identity,
          the containing kext, and any device mismatch on stderr.
[POS]: the VA->instruction entry point of lab/kc. `segments`, `read_va` and
       `disasm` are imported by branch_refs, free_site_census, pb_uaf_sweep,
       name_from_kdk and kdk_transfer_all, so their signatures are frozen. Its
       VA mapping is container-wide and correct ONLY for the image the address
       was measured on, so `segments` now prints the identity once and refuses
       a mismatched `$KC_EXPECT` (via kcimage.guard_once), and `main` refuses a
       mismatched `--expect` and prints the kext the VA lands in. Any module
       that reaches the image through here therefore gets the guard for free.

The kernelcache is a single Mach-O whose segments are laid out with large gaps
between vmaddr and fileoff, so `llvm-objdump --start-address` (which expects a
file offset for some Mach-O inputs) silently prints nothing. This tool parses
the segment table itself and decodes with capstone.

Run with the capstone-enabled interpreter:
  ~/pwnenv/bin/python lab/kc/va_disasm.py <mach-o> <va> [count] [--expect DEV]

Example:
  ~/pwnenv/bin/python lab/kc/va_disasm.py \
      lab/kc/27.0.1/24A446__iPhone17,5/kernelcache.release.iPhone17,5 \
      0xfffffff008c26a0c 16 --expect t8140
"""
import struct
import sys

from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

try:
    import kcimage
except ImportError:  # a bare copy of this file still works, without guards
    kcimage = None


def segments(path):
    """Return [(vmaddr, fileoff, filesize, segname)] for a 64-bit Mach-O."""
    if kcimage is not None:
        kcimage.guard_once(path)   # print identity once; refuse on $KC_EXPECT
    with open(path, "rb") as f:
        data = f.read(32)
        magic = struct.unpack("<I", data[:4])[0]
        if magic != 0xFEEDFACF:
            raise SystemExit(f"{path}: not a little-endian 64-bit Mach-O "
                             f"(magic 0x{magic:08x})")
        ncmds = struct.unpack("<I", data[16:20])[0]
        f.seek(32)
        out = []
        for _ in range(ncmds):
            hdr = f.read(8)
            cmd, size = struct.unpack("<II", hdr)
            body = f.read(size - 8)
            if cmd == 0x19:  # LC_SEGMENT_64
                segname = body[:16].rstrip(b"\0").decode()
                # cmd,cmdsize are outside `body`; layout after segname:
                # vmaddr, vmsize, fileoff, filesize (8 bytes each)
                vmaddr, vmsize, fileoff, filesize = struct.unpack("<QQQQ", body[16:48])
                out.append((vmaddr, fileoff, filesize, segname))
        return out


def read_va(path, va, n, segs=None):
    segs = segs or segments(path)
    for vmaddr, fileoff, filesize, _name in segs:
        if vmaddr <= va < vmaddr + filesize:
            with open(path, "rb") as f:
                f.seek(fileoff + (va - vmaddr))
                return f.read(n)
    raise SystemExit(f"va 0x{va:x} is not inside any file-backed segment")


def disasm(path, va, count=32, segs=None):
    segs = segs or segments(path)
    code = read_va(path, va, count * 4, segs)
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    return [(i.address, i.mnemonic, i.op_str) for i in md.disasm(code, va)]


def _parse_args(argv):
    """Split flags from positionals; keep argv order for <path> <va> [count]."""
    expect = None
    show_id = True
    attribute = True
    pos = []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--expect":
            i += 1
            expect = argv[i] if i < len(argv) else None
        elif a.startswith("--expect="):
            expect = a.split("=", 1)[1]
        elif a == "--no-id":
            show_id = False
        elif a == "--no-kext":
            attribute = False
        else:
            pos.append(a)
        i += 1
    return expect, show_id, attribute, pos


def main():
    expect, show_id, attribute, pos = _parse_args(sys.argv[1:])
    if len(pos) < 2:
        print(__doc__.strip())
        return 2
    path = pos[0]
    try:
        va = int(pos[1], 0)
    except ValueError:
        print(f"not a virtual address: {pos[1]!r}")
        return 2
    count = int(pos[2]) if len(pos) > 2 else 32

    # Refuse a device mismatch before reading a byte: this is the guard that
    # stops a T8140 address from being decoded against the T8110 image. The
    # identity line prints unless --no-id; $KC_EXPECT is honoured as well.
    if kcimage is not None:
        try:
            kcimage.guard(path, expect, quiet=not show_id)
        except SystemExit:
            raise
        except Exception as exc:  # attribution must never block the read
            print(f"# kcimage: identity unavailable ({exc})", file=sys.stderr)
    if attribute and kcimage is not None:
        try:
            nm = kcimage.containing_kext(path, va)
            if nm is None:
                print(f"# WARN: VA 0x{va:x} is inside no kext of this image "
                      f"(wrong device/build?); decoding anyway", file=sys.stderr)
            else:
                print(f"# kext: {nm}", file=sys.stderr)
        except Exception:
            pass

    for addr, mn, ops in disasm(path, va, count):
        print(f"0x{addr:016x}  {mn:8} {ops}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
