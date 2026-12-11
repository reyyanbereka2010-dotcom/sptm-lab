#!/usr/bin/env python3
"""Find code references to a string inside a Mach-O DSO (e.g. an extracted
CoreGraphics), and name the function that uses it.

Used to locate the NEW 27.2.1 check:
  "CG-SEC-187882049: invalid function for type 5 shading ..."

Avoids '&' so it can be run from a shell command line that guards on '&'.
"""
import struct
import sys

PATH = sys.argv[1] if len(sys.argv) > 1 else ".analysis/glyph_24B156/out/CoreGraphics"
NEEDLE = sys.argv[2].encode() if len(sys.argv) > 2 else b"CG-SEC-187882049"
M32 = (1 << 32) - 1

d = open(PATH, "rb").read()
i = d.find(NEEDLE)
if i < 0:
    print("string not found"); raise SystemExit(1)
print(f"string fileoff {i:#x}")


def segments(data):
    ncmds = struct.unpack_from("<I", data, 16)[0]
    off = 32
    out = []
    for _ in range(ncmds):
        cmd, size = struct.unpack_from("<II", data, off)
        if cmd == 0x19:
            name = data[off + 8:off + 24].rstrip(b"\x00").decode()
            vmaddr, vmsize, fo, fsize = struct.unpack_from("<QQQQ", data, off + 24)
            out.append((name, vmaddr, vmsize, fo, fsize))
        off += size
    return out


SEGS = segments(d)


def va_of_fileoff(fo):
    for name, vm, vs, segfo, fs in SEGS:
        if segfo <= fo < segfo + fs:
            return vm + (fo - segfo), name
    return None, None


sva, segname = va_of_fileoff(i)
print(f"string VA {sva:#x} in segment {segname}")

# symbol table: map VA -> function name (DSO keeps symbols)
syms = {}
try:
    import subprocess
    out = subprocess.run(["llvm-objdump", "--macho", "--syms", PATH],
                         capture_output=True, text=True).stdout
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 4 and parts[-1].startswith("_"):
            try:
                syms[int(parts[0], 16)] = parts[-1]
            except ValueError:
                pass
except Exception as e:
    print("symtab unavailable:", e)


def enclosing_func(va):
    best = None
    for addr, nm in syms.items():
        if addr <= va and (best is None or addr > best[0]):
            best = (addr, nm)
    return best


refs = []
for off in range(0, len(d) - 8, 4):
    w = struct.unpack_from("<I", d, off)[0]
    # ADRP: bit31=1, bits[30:29]=immlo, bits[28:24]=0b10000.
    # Checking the top byte == 0x90 only accepts immlo=0 -> misses ~75% of all
    # ADRPs. Test the actual field instead.
    if (w >> 31) != 1:
        continue
    if ((w >> 24) % 32) != 0x10:
        continue
    rd = w % 32
    immlo = (w >> 29) % 4
    immhi = (w >> 5) % 524288
    imm = (immhi << 2) | immlo
    if imm >= (1 << 20):
        imm -= (1 << 21)
    va, _seg = va_of_fileoff(off)
    if va is None:
        continue
    page = (va - (va % 4096)) + (imm << 12)
    w2 = struct.unpack_from("<I", d, off + 4)[0]
    if (w2 >> 23) != (0x91000000 >> 23):
        continue
    if (w2 % 32) != rd or ((w2 >> 5) % 32) != rd:
        continue
    addoff = (w2 >> 10) % 4096
    if ((w2 >> 22) % 4) == 1:
        addoff <<= 12
    if page + addoff == sva:
        refs.append(va)

print(f"code references: {len(refs)}")
for va in refs[:10]:
    f = enclosing_func(va)
    print(f"   ref at VA {va:#x}   enclosing symbol: {f[1] if f else '?'} @ {hex(f[0]) if f else '?'}")
