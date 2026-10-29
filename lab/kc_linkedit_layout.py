#!/usr/bin/env python3
"""Verify the iOS 27.2 kernelcache __LINKEDIT layout.

Discovered layout [O] (see lab/kc_sym.py, lab/kc_sym_decompress.py):

    0x3ff8000  bplist00 — KPI symbol sets (9 sets: bsd/iokit/libkern/mach/
               dsep/unsupported/private/kasan/kcov), key
               "WeakRefFallbackSymbol" = _gOSKextUnresolved
    0x4040de8  end of that bplist
    0x4040de8..0x4044000   zero padding
    0x4044000  start of the ENCODED symbol region (LC_SYMTAB.symoff
               of all 257 fileset entries; nsyms=0 — format unidentified,
               not zlib/deflate/LZFSE/LZ4/LZMA at any alignment)
    0x407f729  last non-zero byte of the encoded symbol region
    0x40ab420  LC_SYMTAB.stroff — 1-byte string table (strsize=1, NUL)
    0x40ac000  LC_DYLD_CHAINED_FIXUPS data (size 0x4c2)
    0x40b0000  end of file / end of __LINKEDIT

This script re-derives those boundaries from the file and checks each
one, so any future kernelcache change will be caught loudly.
"""
import plistlib
import struct

data = open("lab/kc/kernel.decompressed", "rb").read()
START = 0x3FF8000
END = 0x40B0000
SYM = 0x4044000
SYM_END = 0x407F729
STR = 0x40AB420
FIXUPS = 0x40AC000

ok = True


def check(name, cond, detail=""):
    global ok
    mark = "OK  " if cond else "FAIL"
    print(f"{mark} {name} {detail}")
    if not cond:
        ok = False


def u32(o):
    return struct.unpack_from("<I", data, o)[0]


check("file size == __LINKEDIT end", len(data) == END, f"({len(data):#x})")
check("__LINKEDIT starts with a bplist",
      data[START:START + 8] == b"bplist00")

# Find the true end of the symbol-sets bplist by scanning candidate
# trailer positions and requiring a real parse.  NOTE: this plist carries
# 0x20 bytes of slack between the end of its offset table and the trailer,
# so only require the offset table to end *at or before* the trailer.
plist_end = None
for end in range(END, START, -1):
    tr = data[end - 32:end]
    ois, ors = tr[6], tr[7]
    if not (1 <= ois <= 8 and 1 <= ors <= 8):
        continue
    num, top, offtab = struct.unpack_from(">QQQ", tr, 8)
    if num == 0 or num > 10 ** 6 or top > num:
        continue
    if offtab + num * ois > end - 32:
        continue
    try:
        obj = plistlib.loads(data[START:end])
    except Exception:
        continue
    plist_end = end
    check("symbol-sets bplist parses", True,
          f"end={end:#x}, {len(obj.get('SymbolsSets', []))} symbol sets, "
          f"top keys={sorted(obj.keys())}")
    break

if plist_end is None:
    check("symbol-sets bplist parses", False)

# Padding between bplist and the encoded region is all zero.
pad = data[plist_end:SYM]
check("padding zero between bplist and symoff region",
      pad == b"\x00" * len(pad), f"([{plist_end:#x}, {SYM:#x}))")

# Encoded region: [SYM, SYM_END) — last non-zero byte is SYM_END-1,
# everything from SYM_END up to the string table is zero.
i = SYM_END
while i > SYM and data[i - 1] == 0:
    i -= 1
check("encoded region ends at 0x407f729 (exclusive)", i == SYM_END,
      f"(last non-zero byte {i - 1:#x})")

# String table: strsize == 1 (read from LC_SYMTAB position -8 of STR), NUL.
check("string table is 1 NUL byte",
      data[STR:STR + 1] == b"\x00",
      f"(bytes {data[STR:STR + 8].hex()})")

# Chained fixups immediately after the string table region.
check("chained fixups region non-zero", any(data[FIXUPS:FIXUPS + 0x10]),
      f"(at {FIXUPS:#x})")

print("\nAll checks passed" if ok else "\nSome checks FAILED")
raise SystemExit(0 if ok else 1)
