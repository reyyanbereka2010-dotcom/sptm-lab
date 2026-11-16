#!/usr/bin/env python3
"""Empirically reverse the KC chained-fixup region at LC_DYLD_CHAINED_FIXUPS.

Ground truth: IODARTFamily __mod_init_func (fileoff 0xFEEC80) holds 7 rebase
entries whose targets we know (0x2935d9c, 0x2936670, ...). Entries may be
bit-packed, so scan the whole fixups region for the known target words at
every bit offset.
"""
import os
import struct

KC_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                       "kc", "kernel-24A446.decompressed")
data = open(KC_PATH, "rb").read()
print(f"kc size: {len(data):#x}")

# find LC_DYLD_CHAINED_FIXUPS
def u32(o):
    return struct.unpack_from("<I", data, o)[0]

ncmds = u32(16)
off = 32
d_off = d_sz = None
for _ in range(ncmds):
    cmd, size = u32(off), u32(off + 4)
    if cmd == 0x80000034:
        d_off, d_sz = u32(off + 8), u32(off + 12)
        print(f"LC_DYLD_CHAINED_FIXUPS data_offset={d_off:#x} data_size={d_sz:#x}")
    off += size

region = data[d_off: d_off + max(d_sz, 0x600)]
print(f"region len explored: {len(region):#x}")

# Known targets (rebase, kind=0): from mod_init_func
knowns = [0x2935d9c, 0x2936670, 0x2941388, 0x2942124, 0x2944098, 0x2944e78, 0x2946340]

# Build bit-level scan: find each known 28/30/32-bit pattern at any bit offset
def find_bits(value, width, region):
    hits = []
    for bit in range(0, (len(region) - 5) * 8):
        byte = bit // 8
        shift = bit % 8
        v = (int.from_bytes(region[byte:byte + 5], "little") >> shift) & ((1 << width) - 1)
        if v == value:
            hits.append((bit, shift))
    return hits

for k in knowns[:3]:
    hits = find_bits(k, 30, region)
    print(f"target {k:#x}: bit-offsets {[h[0] for h in hits]}, shifts {[h[1] for h in hits]}")

# Also: dump first 0x100 bytes of region as u32 words for structure analysis
print("\nregion u32 words:")
for i in range(0, 0x100, 4):
    print(f"  +{i:#04x}: {struct.unpack_from('<I', region, i)[0]:#010x}", end="")
    if (i // 4) % 4 == 3:
        print()
