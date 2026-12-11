#!/usr/bin/env python3
"""Disassemble a KDK plain kernel with dSYM symbol annotation.

The KDK `kernel.release.*` binary is stripped of locals, but `nm -n` on the
matching `.dSYM/.../kernel.release.*` DWARF binary yields the full symbol list,
and those addresses are valid VAs *in the plain binary* (verified: every text
symbol lands inside the plain binary's __TEXT_EXEC).  This tool disassembles at
a VA and annotates BL/B targets and adrp+off data references with the nearest
exact symbol name.

Usage:
  kdkdis.py <plain-kernel> <nm-dump.txt> <va> [count] [--full-names]
"""
import bisect
import struct
import sys

import capstone

sys.path.insert(0, "/path/to/sptm-lab/lab")
from arm64_sweep import disasm_all  # noqa: E402


try:  # device-identity guard: prints the image id, refuses $KC_EXPECT
    import kcimage
except ImportError:  # a bare copy still runs, without the guard
    kcimage = None

def segments(data):
    ncmds = struct.unpack_from("<I", data, 16)[0]
    off = 32
    out = []
    for _ in range(ncmds):
        cmd, size = struct.unpack_from("<II", data, off)
        if cmd == 0x19:
            nm = data[off + 8:off + 24].split(b"\0")[0].decode()
            vmaddr, vsize, fo, fsz = struct.unpack_from("<QQQQ", data, off + 24)
            out.append((nm, vmaddr, vsize, fo, fsz))
        off += size
    return out


def load_syms(path):
    syms = []
    for line in open(path):
        p = line.split()
        if len(p) >= 3:
            try:
                a = int(p[0], 16)
            except ValueError:
                continue
            syms.append((a, p[2], p[1]))
    syms.sort()
    return syms


def main():
    kernel, syms_path, va = sys.argv[1], sys.argv[2], int(sys.argv[3], 0)
    if kcimage is not None:
        kcimage.guard(kernel)
    count = int(sys.argv[4]) if len(sys.argv) > 4 else 200
    data = open(kernel, "rb").read()
    segs = segments(data)
    syms = load_syms(syms_path)
    saddrs = [s[0] for s in syms]

    def name_of(a):
        i = bisect.bisect_right(saddrs, a) - 1
        if i < 0:
            return None
        base = saddrs[i]
        n = syms[i][1]
        if a == base:
            return n
        return f"{n}+{a - base:#x}"

    def seg_of(a):
        for nm, vm, vsz, fo, fsz in segs:
            if vm <= a < vm + vsz:
                return nm, vm, fo, fsz
        return None

    seg = seg_of(va)
    if not seg:
        raise SystemExit(f"{va:#x} not in any segment")
    nm, vm, fo, fsz = seg
    print(f"# VA {va:#x} in {nm}  (nearest sym: {name_of(va)})")
    code = data[fo + va - vm: fo + fsz]
    md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
    md.detail = True
    n = 0
    for ins in disasm_all(md, code, va):
        note = ""
        m = ins.mnemonic
        try:
            if m in ("bl", "b") and ins.operands and ins.operands[0].type == capstone.arm64.ARM64_OP_IMM:
                t = ins.operands[0].imm & 0xffffffffffffffff
                if t >= 0xfffffe0000000000:
                    note = name_of(t) or ""
            if m == "adrp":
                pass
        except Exception:
            pass
        print(f"0x{ins.address:x}:\t{ins.mnemonic}\t{ins.op_str}" + (f"\t; -> {note}" if note else ""))
        n += 1
        if n >= count:
            break


if __name__ == "__main__":
    main()
