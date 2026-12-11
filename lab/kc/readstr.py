#!/usr/bin/env python3
"""Read C strings at VAs in the 24A446 kernelcache (VA -> file offset)."""
import struct
import sys

K = "/path/to/sptm-lab/lab/kc/kernel-24A446.decompressed"


def segments(data):
    ncmds = struct.unpack_from("<I", data, 16)[0]
    off = 32
    out = []
    for _ in range(ncmds):
        cmd, size = struct.unpack_from("<II", data, off)
        if cmd == 0x19:  # LC_SEGMENT_64
            name = data[off + 8:off + 24].rstrip(b"\0").decode()
            vmaddr, vmsize, fileoff, filesize = struct.unpack_from("<QQQQ", data, off + 24)
            out.append((name, vmaddr, vmsize, fileoff, filesize))
        off += size
    return out


def va_to_off(segs, va):
    for name, vmaddr, vmsize, fileoff, filesize in segs:
        if vmaddr <= va < vmaddr + max(vmsize, filesize):
            return fileoff + (va - vmaddr)
    return None


def main():
    data = open(K, "rb").read()
    segs = segments(data)
    for a in sys.argv[1:]:
        va = int(a, 0)
        off = va_to_off(segs, va)
        if off is None:
            print(f"{a}: not mapped")
            continue
        s = data[off:off + 200].split(b"\0")[0]
        print(f"{a}: {s.decode('utf-8', 'replace')!r}")


if __name__ == "__main__":
    main()
