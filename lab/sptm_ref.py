#!/usr/bin/env python3
"""Find SPTM __TEXT_EXEC code that references a given __cstring symbol.

SPTM is a stripped arm64e Mach-O. Strings live in __TEXT/__cstring and are
materialised with adrp+add or adrp+ldr(literal). This maps symbol text -> VA
(via section table) then scans __TEXT_EXEC for adrp/ldr/add references and
disassembles a window around each hit, for both the vulnerable (27.0.1) and
fixed (24B119) images.

Usage: sptm_ref.py OLD.bin NEW.bin SYMBOL [window]
"""
import struct
import sys

import os

import capstone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from arm64_sweep import disasm_all  # noqa: E402

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
MD.detail = True
MD.skipdata = True
MASK64 = (1 << 64) - 1


def parse(path):
    buf = open(path, "rb").read()
    if buf[:4] != b"\xcf\xfa\xed\xfe":
        raise SystemExit(f"{path}: not Mach-O LE64")
    ncmds = struct.unpack_from("<I", buf, 16)[0]
    off = 32
    segs, sects = [], []
    for _ in range(ncmds):
        cmd, cmdsize = struct.unpack_from("<II", buf, off)
        if cmd == 0x19:
            seg = buf[off + 8:off + 24].rstrip(b"\x00").decode()
            vmaddr, vmsize, fo, fsz = struct.unpack_from("<QQQQ", buf, off + 24)
            segs.append((seg, vmaddr, vmsize, fo, fsz))
            nsects = struct.unpack_from("<I", buf, off + 64)[0]
            so = off + 72
            for i in range(nsects):
                s = so + i * 80
                sn = buf[s:s + 16].rstrip(b"\x00").decode()
                addr, size = struct.unpack_from("<QQ", buf, s + 32)
                sf = struct.unpack_from("<I", buf, s + 48)[0]
                sects.append((seg, sn, addr, size, sf))
        off += cmdsize
    return buf, segs, sects


def va_to_off(sects, va):
    for _seg, _sn, addr, size, fo in sects:
        if addr <= va < addr + size:
            return fo + (va - addr)
    return None


def find_str_va(buf, sects, needle):
    out = []
    for _seg, sn, addr, size, fo in sects:
        blob = buf[fo:fo + size]
        st = 0
        while True:
            i = blob.find(needle, st)
            if i < 0:
                break
            out.append(addr + i)
            st = i + 1
    return out


def scan_refs(buf, sects, target_vas):
    """Return list of (insn_va, kind, target_va, mnemonic_regs)."""
    seg = next(s for s in sects if s[0] == "__TEXT_EXEC" and s[1] == "__text")
    _seg, _sn, taddr, tsize, tfo = seg
    code = buf[tfo:tfo + tsize]
    # build adrp target map
    targets = set(target_vas)
    hits = []
    adrp_vals = {}
    for ins in disasm_all(MD, code, taddr):
        if ins.mnemonic == "adr":
            try:
                tgt = ins.operands[1].imm & MASK64
            except Exception:
                continue
            if tgt in targets:
                hits.append((ins.address, "adr", tgt))
            continue
        if ins.mnemonic == "adrp":
            try:
                imm = ins.operands[1].imm & MASK64
            except Exception:
                continue
            adrp_vals[ins.address] = (ins.operands[0].reg, imm)
            continue
        prev = adrp_vals.get(ins.address - 4)
        if prev and ins.mnemonic in ("add", "ldr") and len(ins.operands) >= 3:
            base_reg, page = prev
            rn = ins.operands[1]
            imm = ins.operands[2]
            if (rn.type == capstone.arm64.ARM64_OP_REG and rn.reg == base_reg
                    and imm.type == capstone.arm64.ARM64_OP_IMM):
                tgt = (page + imm.imm) & MASK64
                if tgt in targets:
                    hits.append((ins.address - 4, ins.mnemonic, tgt))
    return hits


def disasm_window(buf, sects, va, win=0x80):
    off = va_to_off(sects, va)
    code = buf[off:off + win]
    for ins in disasm_all(MD, code, va):
        print(f"    {ins.address:#012x}: {ins.mnemonic:<8}{ins.op_str}")


def main():
    old, new, symbol = sys.argv[1], sys.argv[2], sys.argv[3]
    win = int(sys.argv[4], 0) if len(sys.argv) > 4 else 0x80
    needle = symbol.encode()
    for label, path in (("OLD 27.0.1", old), ("NEW 24B119", new)):
        buf, segs, sects = parse(path)
        vas = find_str_va(buf, sects, needle)
        print(f"\n===== {label} ({path}) =====")
        if not vas:
            print(f"  '{symbol}' NOT PRESENT")
            continue
        print(f"  string VA(s): {[hex(v) for v in vas]}")
        hits = scan_refs(buf, sects, vas)
        if not hits:
            print("  no __TEXT_EXEC adrp refs")
            continue
        for iva, kind, tgt in hits:
            print(f"  ref @ {iva:#x} ({kind} -> {tgt:#x})")
            disasm_window(buf, sects, iva - 0x20, win)
    return 0


if __name__ == "__main__":
    sys.exit(main())
