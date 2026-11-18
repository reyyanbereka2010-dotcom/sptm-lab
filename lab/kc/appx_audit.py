#!/usr/bin/env python3
"""Minimal Mach-O (arm64e dylib) reader + capstone helpers for the _APPx audit.

Subcommands:
  syms   <macho> [substr ...]     list symbols (name, addr) matching substr
  fn     <macho> <name|0xaddr> <len>   disassemble one function
  store  <macho> <offset>         find stores whose memory operand uses <offset>
  callers <macho> <name|0xaddr>   find direct b/bl callers of the target

Addresses are the dylib's (slide-applied) virtual addresses as produced by
`ipsw dyld extract --slide`.
"""
import os
import sys
import struct
import bisect

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import capstone
from arm64_sweep import disasm_all      # noqa: E402

MH_MAGIC_64 = 0xFEEDFACF
LC_SEGMENT_64 = 0x19
LC_SYMTAB = 0x2
CPU_TYPE_ARM64 = 0x0100000C


class MachO:
    def __init__(self, path):
        self.path = path
        self.data = open(path, "rb").read()
        d = self.data
        magic, cputype, cpusub, ftype, ncmds, sizeofcmds, flags, res = \
            struct.unpack_from("<IiiIIIII", d, 0)
        if magic != MH_MAGIC_64:
            raise SystemExit(f"{path}: not MH_MAGIC_64 (0x{magic:x})")
        self.cputype = cputype
        self.segments = []          # (name, vmaddr, vmsize, fileoff, filesize)
        self.sections = []          # (seg, sect, addr, size, offset)
        self.syms = []              # (addr, name)
        off = 32
        for _ in range(ncmds):
            cmd, cmdsize = struct.unpack_from("<II", d, off)
            if cmd == LC_SEGMENT_64:
                segname = d[off + 8:off + 24].split(b"\0", 1)[0].decode()
                vmaddr, vmsize, fileoff, filesize = struct.unpack_from("<QQQQ", d, off + 24)
                self.segments.append((segname, vmaddr, vmsize, fileoff, filesize))
                nsects = struct.unpack_from("<I", d, off + 64)[0]
                so = off + 72
                for _ in range(nsects):
                    sectname = d[so:so + 16].split(b"\0", 1)[0].decode()
                    segn = d[so + 16:so + 32].split(b"\0", 1)[0].decode()
                    addr, size = struct.unpack_from("<QQ", d, so + 32)
                    foff = struct.unpack_from("<I", d, so + 48)[0]
                    self.sections.append((segn, sectname, addr, size, foff))
                    so += 80
            elif cmd == LC_SYMTAB:
                symoff, nsyms, stroff, strsize = struct.unpack_from("<IIII", d, off + 8)
                for i in range(nsyms):
                    n_strx, n_type, n_sect, n_desc, n_value = \
                        struct.unpack_from("<IBBHQ", d, symoff + i * 16)
                    if n_value == 0:
                        continue
                    end = d.find(b"\0", stroff + n_strx)
                    name = d[stroff + n_strx:end].decode("utf-8", "replace")
                    self.syms.append((n_value, name))
            off += cmdsize
        self.syms.sort()
        self.addrs = [a for a, _ in self.syms]

    def off(self, va):
        for name, vmaddr, vmsize, fileoff, filesize in self.segments:
            if vmaddr <= va < vmaddr + filesize:
                return fileoff + (va - vmaddr)
        raise SystemExit(f"va {va:#x} not in any file-backed segment")

    def text(self):
        for seg, sect, addr, size, foff in self.sections:
            if seg == "__TEXT_EXEC" and sect == "__text":
                return addr, foff, size
        for seg, sect, addr, size, foff in self.sections:
            if sect == "__text":
                return addr, foff, size
        raise SystemExit("no __text")

    def fn_start(self, va):
        i = bisect.bisect_right(self.addrs, va) - 1
        return self.syms[i] if i >= 0 else (0, "?")

    def find(self, name_or_addr):
        if name_or_addr.startswith("0x"):
            return int(name_or_addr, 16)
        hits = [(a, n) for a, n in self.syms
                if name_or_addr in n or name_or_addr in demangle_hint(n)]
        return hits


def demangle_hint(n):
    """Substring helper: turn common manglings into readable hints is overkill;
    just expose the raw name. Kept for call sites that want a hook."""
    return n


def disasm(m, va, length):
    code = m.data[m.off(va):m.off(va) + length]
    md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
    return list(md.disasm(code, va))


def split_ops(ins):
    s = ins.op_str or ""
    out, cur, depth = [], "", 0
    for ch in s:
        if ch == "[":
            depth += 1
        elif ch == "]":
            depth -= 1
        if ch == "," and depth == 0:
            out.append(cur.strip())
            cur = ""
        else:
            cur += ch
    if cur.strip():
        out.append(cur.strip())
    return out


def mem_off(ins):
    """Return (base_reg, displacement) for a single-memory-operand instruction."""
    for p in split_ops(ins):
        if not p.startswith("["):
            continue
        body = p.strip("[]")
        parts = [x.strip() for x in body.split(",")]
        base = parts[0]
        disp = 0
        for q in parts[1:]:
            if q.startswith("#"):
                try:
                    disp = int(q[1:], 0)
                except ValueError:
                    return None
        if len(parts) > 1 and parts[1].startswith("#") and len(parts) > 2:
            return None       # indexed addressing, skip
        return base, disp
    return None


def cmd_syms(m, pats):
    hits = [(a, n) for a, n in m.syms if any(p in n for p in pats)]
    print(f"# {len(hits)} symbols matching {pats}")
    for a, n in hits:
        print(f"{a:#014x}  {n}")


def cmd_fn(m, target, length):
    va = int(target, 16) if target.startswith("0x") else None
    if va is None:
        hits = m.find(target)
        if not hits:
            raise SystemExit("no symbol match")
        for a, n in hits[:10]:
            print(f"# {n} @ {a:#x}")
        va = hits[0][0]
    start, name = m.fn_start(va)
    print(f"=== {name} @ {start:#x} (showing from {va:#x}, {length} bytes) ===")
    for i in disasm(m, va, length):
        print(f"  {i.address:#014x}  {i.mnemonic:8s} {i.op_str}")


def cmd_store(m, offset):
    text_va, text_off, size = m.text()
    md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
    insns = list(disasm_all(md, m.data[text_off:text_off + size], text_va))
    want = int(offset, 0)
    print(f"# __text {text_va:#x}..{text_va+size:#x} ({len(insns)} insns), "
          f"stores at [#{want:#x}]")
    for k, i in enumerate(insns):
        if not i.mnemonic.startswith(("str", "stur", "stp", "stnp", "stlr")):
            continue
        mo = mem_off(i)
        if not mo or mo[1] != want:
            continue
        start, name = m.fn_start(i.address)
        print(f"\n  {i.address:#x}  {i.mnemonic} {i.op_str}   in {name} @ {start:#x}")
        for j in range(max(0, k - 4), min(len(insns), k + 4)):
            mark = ">>" if j == k else "  "
            print(f"   {mark} {insns[j].address:#x}  {insns[j].mnemonic:7s} {insns[j].op_str}")


def cmd_callers(m, target):
    va = int(target, 16) if target.startswith("0x") else m.find(target)[0][0]
    text_va, text_off, size = m.text()
    md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
    n = 0
    for i in disasm_all(md, m.data[text_off:text_off + size], text_va):
        if i.mnemonic not in ("bl", "b") or not i.op_str.startswith("#"):
            continue
        try:
            t = int(i.op_str[1:], 16)
        except ValueError:
            continue
        if t != va:
            continue
        start, name = m.fn_start(i.address)
        print(f"  {i.mnemonic} @ {i.address:#x} in {name} @ {start:#x}")
        n += 1
    print(f"# {n} direct callers of {va:#x}")


def main(argv):
    if len(argv) < 3:
        raise SystemExit(__doc__)
    m = MachO(argv[1])
    cmd = argv[2]
    if cmd == "syms":
        cmd_syms(m, argv[3:] or ["_APPx"])
    elif cmd == "fn":
        cmd_fn(m, argv[3], int(argv[4], 0) if len(argv) > 4 else 0x100)
    elif cmd == "store":
        cmd_store(m, argv[3])
    elif cmd == "callers":
        cmd_callers(m, argv[3])
    elif cmd == "info":
        print(f"{m.path}: {len(m.syms)} syms, {len(m.sections)} sections")
        for s in m.segments:
            print("  seg %-16s %#014x + %#x (file %#x)" % (s[0], s[1], s[2], s[3]))
    else:
        raise SystemExit(f"unknown cmd {cmd}")


if __name__ == "__main__":
    main(sys.argv)
