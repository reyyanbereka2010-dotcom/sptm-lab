#!/usr/bin/env python3
"""Find protosw structs in the kernelcache by locating their pr_protname refs.

Pointers in __DATA_CONST are arm64e chained fixups:
    qword = (metadata << 32) | offset_from_kernel_base
For the com.apple.kernel region: fileoff == VA - 0xfffffff007004000 == the fixup low32.
So a reference to the "tcp" string (fileoff 0x9ff19) appears as a qword whose low32 == 0x9ff19.
"""
import struct, sys

KC = "lab/kc/kernel-24A446.decompressed"
d = open(KC, "rb").read()
MASK32 = (1 << 32) - 1

targets = {
    "tcp": 0x9ff19, "udp": 0x9ff1d, "ip": 0x73519,
    "ip6": 0x820c7, "icmp": 0x7351f, "icmp6": 0x820cf,
}

lo, hi = 0x400000, min(len(d) - 8, 0x4000000)
for k, off in targets.items():
    hits = []
    for i in range(lo, hi, 8):
        q = struct.unpack_from("<Q", d, i)[0]
        if (q % (1 << 32)) == off and (q >> 32) != 0:
            hits.append(i)
    print(f"{k:>6}: {len(hits)} refs  " + " ".join(hex(h) for h in hits[:6]))
