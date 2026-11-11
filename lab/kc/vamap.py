#!/usr/bin/env python3
"""Address helpers + adrp/add xref scan for the 24A446 kernelcache.

The decompressed kernelcache is a plain Mach-O; kext_regions() in
lab/kext_callers.py covers __text/__const of each kext, but NOT the __DATA
segment where OSMetaClass objects (gMetaClass) live.  This module provides a
complete VA<->file-offset map straight from the Mach-O load commands, plus a
scanner for `adrp xN, page` + `add xN, xN, #imm` / `ldr` pairs that reference a
target VA (the idiom used to load gMetaClass / class-name / vtable addresses).
"""
_REPO = __import__("os").path.dirname(__import__("os").path.dirname(__import__("os").path.dirname(__import__("os").path.abspath(__file__))))
__import__('sys').path.append(__import__('os').path.dirname(__import__('os').path.dirname(__import__('os').path.abspath(__file__))))
from arm64_sweep import disasm_all  # noqa: E402
import struct
import sys

import capstone

sys.path.insert(0, _REPO + "/lab")
sys.path.insert(0, _REPO + "/lab/kc")
import isa_mnem  # noqa: E402

KERNEL = _REPO + "/lab/kc/kernel-24A446.decompressed"
BASE = 0xFFFFFFFF_00000000


class Image:
    def __init__(self, path=KERNEL):
        self.data = open(path, "rb").read()
        f = self.data
        ncmds = struct.unpack_from("<I", f, 16)[0]
        off = 32
        self.segs = []   # (name, vmaddr, vmsize, fileoff, filesize)
        self.sects = []  # (seg, sect, addr, size, fileoff)
        for _ in range(ncmds):
            cmd, cmdsize = struct.unpack_from("<II", f, off)
            if cmd == 0x19:  # LC_SEGMENT_64
                segname = f[off + 8:off + 24].split(b"\x00")[0].decode()
                vmaddr, vmsize, fileoff, filesize = struct.unpack_from("<QQQQ", f, off + 24)
                nsects = struct.unpack_from("<I", f, off + 64)[0]
                self.segs.append((segname, vmaddr, vmsize, fileoff, filesize))
                so = off + 72
                for _s in range(nsects):
                    sname = f[so:so + 16].split(b"\x00")[0].decode()
                    saddr, ssize = struct.unpack_from("<QQ", f, so + 32)
                    sfoff = struct.unpack_from("<I", f, so + 48)[0]
                    self.sects.append((segname, sname, saddr, ssize, sfoff))
                    so += 80
            off += cmdsize
        self.segs.sort(key=lambda s: s[1])

    def fo(self, va):
        for name, vmaddr, vmsize, fileoff, filesize in self.segs:
            if vmaddr <= va < vmaddr + vmsize:
                return fileoff + (va - vmaddr)
        return None

    def u32(self, va):
        o = self.fo(va)
        return struct.unpack_from("<I", self.data, o)[0] if o is not None else None

    def raw(self, va, n):
        o = self.fo(va)
        return self.data[o:o + n] if o is not None else None

    def ptr(self, va):
        """Decode a chained-fixup pointer: BASE + (stored & 0xffffffff)."""
        w = struct.unpack_from("<Q", self.data, self.fo(va))[0]
        return BASE + (w & 0xFFFFFFFF)

    def seg_of(self, va):
        for s in self.segs:
            if s[1] <= va < s[1] + s[2]:
                return s
        return None


_REGP = __import__("re").compile(r"^(x\d+|w\d+|sp|xzr|wzr)")


def adrp_add_refs(img, target, text_regions, verbose=False):
    """Return [(insn_va, mnemonic)] for adrp/add/ldr sequences resolving to *target*.

    Tracks a per-register address value across `adrp xD, page` and
    `add xD, xS, #imm` (accumulating), and reports `add`/`ldr`/`str` whose
    computed address equals *target*.  Register state is cleared at branch
    boundaries and when a register is written by an untracked instruction.

    text_regions: iterable of (fileoff, filesize, vmaddr, kext, sect).
    """
    md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
    md.detail = True
    out = []
    for f0, f1, v, kn, sn in text_regions:
        n = (f1 - f0) // 4
        reg = {}
        for i in range(n):
            va = v + i * 4
            ins = next(disasm_all(md, img.data[f0 + i * 4:f0 + i * 4 + 4], va), None)
            if ins is None:
                reg = {}
                continue
            m = ins.mnemonic
            if m in ("b", "bl", "br", "blr", "ret", "retab", "cbz", "cbnz",
                     "tbz", "tbnz", "bti"):
                reg = {}
                continue
            ops = [o.strip() for o in ins.op_str.split(",")] if ins.op_str else []
            if m == "adrp" and ops:
                try:
                    reg[ops[0]] = int(ops[1].split("#")[-1], 0)
                except (ValueError, IndexError):
                    reg.pop(ops[0], None)
                continue
            if m == "add" and len(ops) == 3:
                dst, src = ops[0], ops[1]
                try:
                    imm = int(ops[2].split("#")[-1], 0)
                except ValueError:
                    imm = None
                if imm is not None and src in reg:
                    val = reg[src] + imm
                    reg[dst] = val
                    if val == target:
                        out.append((va, m))
                else:
                    reg.pop(dst, None)
                continue
            if isa_mnem.is_memory_op(m) and "[" in ins.op_str:
                # last operand is the memory operand
                mem = ins.op_str[ins.op_str.index("["):]
                inner = mem.strip("[]")
                parts = inner.split(",")
                base = parts[0].strip()
                if base in reg:
                    off = 0
                    if len(parts) > 1 and "#" in parts[1]:
                        try:
                            off = int(parts[1].split("#")[-1].rstrip("]"), 0)
                        except ValueError:
                            off = 0
                    if reg[base] + off == target:
                        out.append((va, m))
                # writing a register from memory invalidates it (all load forms,
                # so ldur/ldp/ldxr no longer leave a stale page mapping behind)
                if isa_mnem.is_load(m) and ops:
                    reg.pop(ops[0], None)
                    if isa_mnem.is_pair_memory(m) and len(ops) > 1:
                        reg.pop(ops[1], None)
                continue
            # any other instruction: invalidate its destination register if it
            # looks like a plain register write
            if ops and (m.startswith("mov") or m.startswith("orr") or
                        m.startswith("and") or m.startswith("adds") or
                        m.startswith("sub") or m.startswith("mul")):
                reg.pop(ops[0], None)
    return out


def _sx(v, bits):
    m = 1 << (bits - 1)
    return (v ^ m) - m


def fast_refs(img, targets, text_regions):
    """Fast integer-decoded xref scan. Returns {target: [(va, kind), ...]}.

    Tracks adrp/add-imm/ldr-imm/str-imm per register (31 GPRs); state cleared at
    any branch.  *targets* is an iterable of VAs.
    """
    import numpy as np
    tset = set(targets)
    out = {t: [] for t in tset}
    for f0, f1, v, kn, sn in text_regions:
        n = (f1 - f0) // 4
        if n <= 0:
            continue
        w = np.frombuffer(img.data, dtype="<u4", count=n, offset=f0).astype(np.uint64)
        # decode fields vectorised
        is_adrp = (w & 0x9F000000) == 0x90000000
        is_addi = (w & 0x7F000000) == 0x11000000
        is_ldr = ((w & 0xFFC00000) == 0xF9400000)
        is_str = ((w & 0xFFC00000) == 0xF9000000)
        is_ldur = ((w & 0xFFE00C00) == 0xF8400000)
        bmask = np.zeros(n, dtype=bool)
        for enc, msk in ((0x14000000, 0x7C000000), (0x54000000, 0x7E000000),
                         (0xB4000000, 0x7E000000), (0x36000000, 0x7E000000),
                         (0xD61F0000, 0xFFFFFC1F), (0xD63F0000, 0xFFFFFC1F),
                         (0xD65F0000, 0xFFFFFFFF), (0xD65F0BFF, 0xFFFFFFFF),
                         (0xD4000001, 0xFFFFFFFF)):
            bmask |= (w & msk) == enc
        reg = {}
        wl = w.tolist()
        for i in range(n):
            va = v + i * 4
            if bmask[i]:
                reg = {}
                continue
            x = wl[i]
            if is_adrp[i]:
                immlo = (x >> 29) & 3
                immhi = (x >> 5) & 0x7FFFF
                imm = _sx((immhi << 2) | immlo, 21) << 12
                reg[x & 31] = (va & ~0xFFF) + imm
                if reg[x & 31] in tset:
                    out[reg[x & 31]].append((va, "adrp"))
                continue
            if is_addi[i]:
                shift = (x >> 22) & 3
                if shift > 1:
                    reg.pop(x & 31, None)
                    continue
                imm = ((x >> 10) & 0xFFF) << (12 * shift)
                src = (x >> 5) & 31
                dst = x & 31
                if src in reg:
                    val = reg[src] + imm
                    reg[dst] = val
                    if val in tset:
                        out[val].append((va, "add"))
                else:
                    reg.pop(dst, None)
                continue
            if is_ldr[i] or is_str[i] or is_ldur[i]:
                base = (x >> 5) & 31
                if base in reg:
                    if is_ldur[i]:
                        imm = _sx((x >> 12) & 0x1FF, 9)
                    else:
                        imm = ((x >> 10) & 0xFFF) << 3
                    val = reg[base] + imm
                    if val in tset:
                        out[val].append((va, "ldr" if is_ldr[i] else "str"))
                if is_ldr[i] or is_ldur[i]:
                    reg.pop(x & 31, None)
                continue
    return out


if __name__ == "__main__":
    img = Image()
    print("segments:")
    for s in img.segs:
        print("  %-18s %#x size %#x foff %#x" % (s[0], s[1], s[2], s[3]))
    for a in sys.argv[1:]:
        va = int(a, 0)
        fo = img.fo(va)
        print("VA %#x -> fileoff %s  u32=%s" % (
            va, hex(fo) if fo else None,
            hex(img.u32(va)) if fo else None))
