#!/usr/bin/env python3
"""Dump IODARTFamily + com.apple.kernel symtab structure for debugging kc_sym."""
import os
import struct

KC = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                  "kc", "kernel-24A446.decompressed")
data = open(KC, "rb").read()


def u32(o):
    return struct.unpack_from("<I", data, o)[0]


def u64(o):
    return struct.unpack_from("<Q", data, o)[0]


off = 32
for _ in range(u32(16)):
    cmd, size = u32(off), u32(off + 4)
    if cmd == 0x80000035:
        name = data[off + u64(off + 24): off + size].split(b"\x00")[0].decode()
        if "IODART" in name or "com.apple.kernel" in name:
            print(f"kext: {name} fileoff={u64(off + 16):#x}")
            ko = u64(off + 16)
            o2 = ko + 32
            for _ in range(u32(ko + 16)):
                c, s2 = u32(o2), u32(o2 + 4)
                print(f"  cmd {c:#x} size {s2}")
                if c == 0x2:
                    symoff, nsyms, stroff, strsize = u32(o2 + 8), u32(o2 + 12), u32(o2 + 16), u32(o2 + 20)
                    print(f"    symoff={symoff:#x} nsyms={nsyms} stroff={stroff:#x} strsize={strsize:#x}")
                    for i in range(min(nsyms, 6)):
                        so = symoff + i * 16
                        print(f"    sym[{i}]: strx={u32(so):#x} sect={data[so+4]} value={u64(so+8):#018x}")
                o2 += s2
    off += size
