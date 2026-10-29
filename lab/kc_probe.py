#!/usr/bin/env python3
"""Probe kernelcache layout: top-level segments, kext segments, and test
chained-fixup pointer-decoding hypotheses for __mod_init_func entries."""
import struct

data = open("lab/kc/kernel.decompressed", "rb").read()


def u32(o):
    return struct.unpack_from("<I", data, o)[0]


def u64(o):
    return struct.unpack_from("<Q", data, o)[0]


def load_commands(off, ncmds):
    """Yield (cmd, size) with file-bounds validation at each step."""
    for _ in range(ncmds):
        if off + 8 > len(data):
            raise SystemExit(f"load command at {off:#x} crosses file end")
        cmd, size = struct.unpack_from("<II", data, off)
        if size < 8 or off + size > len(data):
            raise SystemExit(f"bad cmdsize {size} at {off:#x}")
        yield u32(off), off, u32(off + 4)
        off += size


print("=== top-level header ===")
print(f"magic={u32(0):#x} cputype={u32(4):#x} cpusub={u32(8):#x} filetype={u32(12):#x}")
ncmds = u32(16)
print(f"ncmds={ncmds} sizeofcmds={u32(20):#x}")
off = 32
top_segs = []
for cmd, off, size in load_commands(32, ncmds):
    if cmd == 0x19:  # LC_SEGMENT_64
        segname = data[off + 8: off + 24].rstrip(b"\x00").decode()
        vmaddr, vmsize = u64(off + 24), u64(off + 32)
        fileoff, filesize = u64(off + 40), u64(off + 48)
        top_segs.append((segname, vmaddr, vmsize, fileoff, filesize))
        print(f"  seg {segname:<12} vmaddr={vmaddr:#018x} vmsize={vmsize:#x} fileoff={fileoff:#x} filesize={filesize:#x}")
    off += size

print("\n=== IODARTFamily segments ===")
ko = 0x824460
knc = u32(ko + 16)
off = ko + 32
kext_segs = []
for cmd, off, size in load_commands(off, knc):
    if cmd == 0x19:
        segname = data[off + 8: off + 24].rstrip(b"\x00").decode()
        vmaddr, vmsize = u64(off + 24), u64(off + 32)
        fileoff, filesize = u64(off + 40), u64(off + 48)
        kext_segs.append((segname, vmaddr, vmsize, fileoff, filesize))
        print(f"  seg {segname:<12} vmaddr={vmaddr:#018x} vmsize={vmsize:#x} fileoff={fileoff:#x} filesize={filesize:#x}")
    off += size

print("\n=== __mod_init_func raw entries (IODARTFamily @ fileoff 0xfeec80) ===")
mif_off, mif_sz = 0xfeec80, 0x38
for i in range(0, mif_sz, 8):
    v = u64(mif_off + i)
    target = v & ((1 << 43) - 1)
    print(f"  +{i:#04x}: {v:#018x}  target43={target:#x}")

# Hypotheses for entry 0: target=0x2935d9c (fill in real)
# --- Hypothesis testing for entry 0 (EXPLORATORY ONLY) ---
# The VALIDATED decode of these pointers is dyld_chained_ptr_64_kernel_cache_rebase
# (see lab/kc_rebase.py): target = bits 0-29, vmaddr = KC_BASE + target.
# H1/H2 below are earlier hypotheses kept for the record; H2 (OR high bits)
# is what the validated decode generalizes.
v = u64(mif_off)
target = v & ((1 << 43) - 1)
print(f"\nentry0 target = {target:#x}")
for segname, vmaddr, vmsize, fileoff, filesize in kext_segs + top_segs:
    if vmaddr <= target < vmaddr + vmsize:
        print(f"  H1 (raw target): inside kext/top seg {segname} vmaddr={vmaddr:#x}")
t2 = target | 0xFFFFF00000000000
print(f"  H2 (| 0xFFFFF00000000000): {t2:#x}")
for segname, vmaddr, vmsize, fileoff, filesize in kext_segs + top_segs:
    if vmaddr <= t2 < vmaddr + vmsize:
        print(f"    inside seg {segname} (vmaddr={vmaddr:#x})")
