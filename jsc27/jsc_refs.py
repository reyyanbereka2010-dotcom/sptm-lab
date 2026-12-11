#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
[INPUT]: depends on stdlib only (argparse, bisect, struct, sys); depends on one or
        two thin arm64e Mach-O images extracted from a dyld shared cache with
        `ipsw dyld extract`.
[OUTPUT]: exports the CLI `jsc_refs.py`:
        `cstrings IMAGE [-o TSV]`   every C string with its virtual address;
        `diff-strings OLD NEW [-o TSV]` the strings only the new build has;
        `refs IMAGE --string TEXT`  the functions whose arm64e code materialises
                                    that string's address (adrp+add pair).
[POS]: the string-to-code locator of jsc27. diff_jsc.py counts changed functions;
       this tool answers the prior question "who emits this message", which is the
       only way to turn a release-assert string into a named patch site. It reads
       bytes and decodes two instruction forms; it does not disassemble, follow
       control flow, or prove reachability.
"""

import argparse
import bisect
import struct
import sys

MH_MAGIC_64 = 0xFEEDFACF
LC_SEGMENT_64 = 0x19
LC_SYMTAB = 0x2
N_STAB = 0xE0
N_TYPE = 0x0E
N_SECT = 0x0E


# =====================================================================================
# Mach-O readers
# =====================================================================================
def u32(buf, off):
    return struct.unpack_from("<I", buf, off)[0]


def u64(buf, off):
    return struct.unpack_from("<Q", buf, off)[0]


def load_commands(buf):
    if u32(buf, 0) != MH_MAGIC_64:
        raise SystemExit("error: not a thin 64-bit little-endian Mach-O")
    p = 32
    for _ in range(u32(buf, 16)):
        cmd, size = u32(buf, p), u32(buf, p + 4)
        yield cmd, p, size
        p += size


def segments(buf):
    """[(name, vmaddr, vmsize, fileoff, filesize, [(sect, addr, size, offset)])]"""
    out = []
    for cmd, p, _size in load_commands(buf):
        if cmd != LC_SEGMENT_64:
            continue
        name = buf[p + 8:p + 24].split(b"\0")[0].decode("ascii", "replace")
        vmaddr, vmsize = u64(buf, p + 24), u64(buf, p + 32)
        fileoff, filesize = u64(buf, p + 40), u64(buf, p + 48)
        nsects = u32(buf, p + 64)
        sects = []
        q = p + 72
        for _ in range(nsects):
            sname = buf[q:q + 16].split(b"\0")[0].decode("ascii", "replace")
            sects.append((sname, u64(buf, q + 32), u64(buf, q + 40), u32(buf, q + 48)))
            q += 80
        out.append((name, vmaddr, vmsize, fileoff, filesize, sects))
    return out


def section(buf, want_seg, want_sect):
    for name, _va, _vs, _fo, _fs, sects in segments(buf):
        if name != want_seg:
            continue
        for sname, addr, size, offset in sects:
            if sname == want_sect:
                return addr, size, offset
    raise SystemExit(f"error: no {want_seg},{want_sect} section")


def vm_to_file(buf, addr):
    for name, vmaddr, vmsize, fileoff, filesize, _s in segments(buf):
        if vmsize and vmaddr <= addr < vmaddr + vmsize:
            delta = addr - vmaddr
            if delta >= filesize:
                return None
            return fileoff + delta
    return None


def functions(buf):
    """sorted [(start, end, name)] for defined N_SECT symbols inside __TEXT,__text."""
    addr, size, _off = section(buf, "__TEXT", "__text")
    symoff = nsyms = stroff = 0
    for cmd, p, _size in load_commands(buf):
        if cmd == LC_SYMTAB:
            symoff, nsyms, stroff = u32(buf, p + 8), u32(buf, p + 12), u32(buf, p + 16)
    starts = []
    name_of = {}
    for i in range(nsyms):
        base = symoff + i * 16
        strx = u32(buf, base)
        ntype = buf[base + 4]
        value = u64(buf, base + 8)
        if ntype & N_STAB or (ntype & N_TYPE) != N_SECT:
            continue
        if not (addr <= value < addr + size):
            continue
        end = buf.find(b"\0", stroff + strx)
        if end < 0:
            continue
        name = buf[stroff + strx:end].decode("ascii", "replace")
        if not name or value in name_of:
            continue
        name_of[value] = name
        starts.append(value)
    starts.sort()
    out = []
    for idx, start in enumerate(starts):
        end = starts[idx + 1] if idx + 1 < len(starts) else addr + size
        out.append((start, end, name_of[start]))
    return out


# =====================================================================================
# arm64e encoder scan: adrp+add address materialisation
# =====================================================================================
def scan_adrp_add(buf, text_addr, text_off, text_size, wanted):
    """[(function_start, target_addr)] for every adrp/add pair whose result is in
    `wanted` (a set of virtual addresses)."""
    funcs = functions(buf)
    fstarts = [f[0] for f in funcs]
    hits = []
    body = buf[text_off:text_off + text_size]
    n = text_size // 4
    # A tiny register model: after `adrp xD, page`, the first following
    # `add xD, xD, #imm` (within four instructions, xD untouched) is the address.
    pending = {}
    for i in range(n):
        pc = text_addr + i * 4
        insn = u32(body, i * 4)
        # adrp
        if (insn & 0x9F000000) == 0x90000000:
            rd = insn & 0x1F
            immhi = (insn >> 5) & 0x7FFFF
            immlo = (insn >> 29) & 0x3
            imm = (immhi << 2) | immlo
            if imm & (1 << 20):
                imm -= 1 << 21
            page = (pc & ~0xFFF) + (imm << 12)
            pending[rd] = (page, i)
            # the add may also be the very next instruction; handled below
            continue
        # add (immediate) 64-bit
        if (insn & 0xFFC00000) == 0x91000000:
            rd = insn & 0x1F
            rn = (insn >> 5) & 0x1F
            if rn in pending and rd == rn:
                page, at = pending.pop(rn)
                if i - at <= 4:
                    imm12 = (insn >> 10) & 0xFFF
                    shift = (insn >> 22) & 0x3
                    if shift == 1:
                        imm12 <<= 12
                    target = page + imm12
                    if target in wanted:
                        idx = bisect.bisect_right(fstarts, pc) - 1
                        fstart = fstarts[idx] if idx >= 0 else 0
                        hits.append((fstart, target))
                continue
        # any other write to that register invalidates the pending page
        if (insn & 0x1F) in pending and (insn & 0x7C000000) != 0:
            pending.pop(insn & 0x1F, None)
    return hits, funcs


# =====================================================================================
# C strings
# =====================================================================================
def cstrings(buf):
    addr, size, offset = section(buf, "__TEXT", "__cstring")
    blob = buf[offset:offset + size]
    out = []
    pos = 0
    while pos < size:
        end = blob.find(b"\0", pos)
        if end < 0:
            break
        if end > pos:
            raw = blob[pos:end]
            if all(32 <= c < 127 or c in (9,) for c in raw):
                out.append((addr + pos, raw.decode("ascii")))
        pos = end + 1
    return out


def find_text(buf, needle):
    """virtual address of the first __cstring entry equal to needle."""
    for va, s in cstrings(buf):
        if s == needle:
            return va
    return None


# =====================================================================================
# Commands
# =====================================================================================
def cmd_cstrings(args):
    with open(args.image, "rb") as f:
        buf = f.read()
    items = cstrings(buf)
    if args.out:
        with open(args.out, "w") as f:
            for va, s in items:
                f.write(f"{va:#x}\t{s}\n")
        print(f"{len(items)} strings -> {args.out}")
    else:
        for va, s in items:
            print(f"{va:#x}\t{s}")
    return 0


def cmd_diff_strings(args):
    with open(args.old, "rb") as f:
        old = {s for _va, s in cstrings(f.read())}
    with open(args.new, "rb") as f:
        new = [(va, s) for va, s in cstrings(f.read())]
    added = [(va, s) for va, s in new if s not in old]
    if args.out:
        with open(args.out, "w") as f:
            for va, s in added:
                f.write(f"{va:#x}\t{s}\n")
        print(f"added {len(added)} strings -> {args.out}")
    else:
        for va, s in added:
            print(f"{va:#x}\t{s}")
    return 0


def cmd_refs(args):
    with open(args.image, "rb") as f:
        buf = f.read()
    targets = []
    if args.addr:
        targets.append(int(args.addr, 0))
    else:
        va = find_text(buf, args.string)
        if va is None:
            print(f"not found in __cstring: {args.string}", file=sys.stderr)
            return 2
        targets.append(va)
    text_addr, text_size, text_off = section(buf, "__TEXT", "__text")
    hits, funcs = scan_adrp_add(buf, text_addr, text_off, text_size, set(targets))
    fmap = {f[0]: f for f in funcs}
    seen = set()
    for fstart, target in hits:
        key = (fstart, target)
        if key in seen:
            continue
        seen.add(key)
        _s, e, name = fmap[fstart]
        print(f"{target:#x}\t{fstart:#x}\t{e - fstart}\t{name}")
    if not seen:
        print("no adrp+add reference found", file=sys.stderr)
        return 1
    return 0


def build_parser():
    p = argparse.ArgumentParser(description="Locate the code that emits a JSC string")
    sub = p.add_subparsers(dest="command", required=True)

    c = sub.add_parser("cstrings", help="dump __cstring with virtual addresses")
    c.add_argument("image")
    c.add_argument("-o", "--out")
    c.set_defaults(func=cmd_cstrings)

    d = sub.add_parser("diff-strings", help="strings present only in the new build")
    d.add_argument("old")
    d.add_argument("new")
    d.add_argument("-o", "--out")
    d.set_defaults(func=cmd_diff_strings)

    r = sub.add_parser("refs", help="functions that materialise a string address")
    r.add_argument("image")
    r.add_argument("--string")
    r.add_argument("--addr", help="virtual address instead of a string")
    r.set_defaults(func=cmd_refs)
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    if args.command == "refs" and not args.string and not args.addr:
        raise SystemExit("error: refs needs --string or --addr")
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
