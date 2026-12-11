#!/usr/bin/env python3
"""Locate `struct domain` via its dom_name string, then follow dom_protosw
to the real protosw array (which holds the pr_ctloutput handlers).

Reminder: for the com.apple.kernel region,
    fileoff == (VA - 0xfffffff007004000) == chained-fixup low32
so a reference to a string at fileoff F appears as a qword whose low32 == F.
"""
import struct

KC = "lab/kc/kernel-24A446.decompressed"
BASE = 0xFFFFFFF007004000
d = open(KC, "rb").read()


def find_str(s):
    i = d.find(b"\x00" + s + b"\x00")
    return i + 1 if i > 0 else None


def refs_to(off, lo=0x400000, hi=None):
    hi = hi or min(len(d) - 8, 0x4000000)
    out = []
    for i in range(lo, hi, 8):
        q = struct.unpack_from("<Q", d, i)[0]
        if (q % (1 << 32)) == off and (q >> 32) != 0:
            out.append((i, q))
    return out


for s in (b"internet", b"inet6", b"local", b"key", b"route"):
    o = find_str(s)
    if not o:
        print(f"{s.decode():>9}: string not found")
        continue
    r = refs_to(o)
    print(f"{s.decode():>9}: string fileoff {o:#x}  refs={len(r)}  " +
          " ".join(hex(j) for j, _ in r[:4]))

# dump around the first `internet` ref, decoding every pointer
o = find_str(b"internet")
if o:
    r = refs_to(o)
    if r:
        j0 = r[0][0]
        print(f"\n=== struct around 'internet' ref at {j0:#x} ===")
        for j in range(j0 - 0x40, j0 + 0x80, 8):
            q = struct.unpack_from("<Q", d, j)[0]
            if not q:
                continue
            low, meta = q % (1 << 32), q >> 32
            t = BASE + low if meta else None
            tag = ""
            if t and 0xFFFFFFF00A000000 <= t < 0xFFFFFFF00B000000:
                tag = "  <-- TEXT"
            elif t and 0xFFFFFFF007000000 <= t < 0xFFFFFFF009000000:
                tag = "  <-- rodata/string"
            print(f"  +{j - j0:#08x}  {q:#018x} -> {hex(t) if t else '-':<20}{tag}")
