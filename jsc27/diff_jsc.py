#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
[INPUT]: depends on stdlib only (argparse, hashlib, os, struct, subprocess, sys);
        depends on two thin arm64e JavaScriptCore Mach-O images extracted from dyld
        shared caches with `ipsw dyld extract`; depends on /usr/bin/xcrun c++filt for
        demangling (optional, skipped when absent).
[OUTPUT]: exports the CLI `diff_jsc.py`:
        `diff OLD NEW -o OUT` writes summary.txt, changed_symbols.tsv and
        changed_demangled.txt; `summary OUT` reprints the stored summary.
[POS]: the fix-diff locator of jsc27. It compares 27.0.1 (24A446) and 27.2.1 (24B156)
       JavaScriptCore by symbol, hashing each function's full extent, so a function
       that moved between builds is still compared by name. It disassembles nothing
       and proves no vulnerability: it narrows the 27.2 patch set to a reviewable name
       list. Reachability and trigger work belong in the lane README.
"""

import argparse
import hashlib
import os
import struct
import subprocess
import sys

MH_MAGIC_64 = 0xFEEDFACF
LC_SEGMENT_64 = 0x19
LC_SYMTAB = 0x2
LC_UUID = 0x1B
N_STAB = 0xE0
N_TYPE = 0x0E
N_SECT = 0x0E

CATEGORIES = (
    "JIT", "DFG", "FTL", "Baseline", "LLInt", "Interpreter", "Wasm", "Yarr",
    "RegExp", "GC", "Heap", "Structure", "JSObject", "Array", "String", "Parser",
    "Lexer", "Bytecode", "CodeBlock", "UnlinkedCodeBlock", "Executable",
    "PropertySlot", "Watchpoint", "Concurrent", "MarkedSpace", "IsoHeap",
    "IsoSubspace", "JSCell", "Butterfly", "Options", "VM", "CallFrame",
)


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


def text_range(buf):
    """(addr, size, fileoff) of the __TEXT,__text section."""
    for cmd, p, _size in load_commands(buf):
        if cmd != LC_SEGMENT_64:
            continue
        nsects = u32(buf, p + 64)
        q = p + 72
        for _ in range(nsects):
            sect = buf[q:q + 16].split(b"\0")[0].decode("ascii", "replace")
            seg = buf[q + 16:q + 32].split(b"\0")[0].decode("ascii", "replace")
            if sect == "__text" and seg == "__TEXT":
                return u64(buf, q + 32), u64(buf, q + 40), u32(buf, q + 48)
            q += 80
    raise SystemExit("error: no __TEXT,__text section")


def uuid(buf):
    for cmd, p, _size in load_commands(buf):
        if cmd == LC_UUID:
            return buf[p + 8:p + 24].hex()
    return None


def symbols(buf):
    """[(value, name)] for defined N_SECT text symbols, plus a duplicate-name count."""
    addr, size, _off = text_range(buf)
    symoff = nsyms = stroff = 0
    for cmd, p, _size in load_commands(buf):
        if cmd == LC_SYMTAB:
            symoff, nsyms, stroff = u32(buf, p + 8), u32(buf, p + 12), u32(buf, p + 16)
    out = []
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
        if name:
            out.append((value, name))
    return out


# =====================================================================================
# Hashing by function extent
# =====================================================================================
def function_hashes(path):
    """name -> (extent, sha256[:16]). Extent is the distance to the next distinct text
    address, capped at 0x40000 so a final unpaired symbol cannot swallow the segment."""
    with open(path, "rb") as f:
        buf = f.read()
    addr, _size, _off = text_range(buf)
    syms = symbols(buf)
    values = sorted({v for v, _n in syms})
    nxt = {v: values[i + 1] for i, v in enumerate(values[:-1])}
    out = {}
    dupes = 0
    for value, name in syms:
        if name in out:
            dupes += 1
            continue
        end = min(nxt.get(value, value + 0x40000), value + 0x40000)
        if end <= value:
            end = value + 4
        digest = hashlib.sha256(buf[value:end]).hexdigest()[:16]
        out[name] = (end - value, digest)
    return out, uuid(buf), addr, len(syms), dupes


def demangle(names):
    try:
        r = subprocess.run(["/usr/bin/xcrun", "c++filt"], input="\n".join(names),
                           capture_output=True, text=True)
        if r.returncode == 0 and r.stdout.count("\n") >= len(names) - 1:
            return r.stdout.splitlines()
    except OSError:
        pass
    return list(names)


# =====================================================================================
# Diff
# =====================================================================================
def cmd_diff(args):
    old_path, new_path, out_dir = args.old, args.new, args.out
    os.makedirs(out_dir, exist_ok=True)

    old, old_uuid, old_base, old_n, old_dupes = function_hashes(old_path)
    new, new_uuid, new_base, new_n, new_dupes = function_hashes(new_path)

    common = sorted(set(old) & set(new))
    changed = [n for n in common if old[n] != new[n]]
    added = sorted(set(new) - set(old))
    removed = sorted(set(old) - set(new))

    with open(os.path.join(out_dir, "changed_symbols.tsv"), "w") as f:
        f.write("name\told_size\tnew_size\told_hash\tnew_hash\n")
        for n in changed:
            f.write(f"{n}\t{old[n][0]}\t{new[n][0]}\t{old[n][1]}\t{new[n][1]}\n")

    dm = demangle(changed)
    with open(os.path.join(out_dir, "changed_demangled.txt"), "w") as f:
        for m, n in zip(dm, changed):
            f.write(f"{m}\t{old[n][0]}\t{new[n][0]}\n")

    cats = {}
    for m in dm:
        for c in CATEGORIES:
            if c in m:
                cats[c] = cats.get(c, 0) + 1

    lines = [
        "JavaScriptCore fix-diff",
        f"old: {os.path.abspath(old_path)}",
        f"     uuid {old_uuid}  text base 0x{old_base:x}  symbols {old_n}  duplicate names {old_dupes}",
        f"new: {os.path.abspath(new_path)}",
        f"     uuid {new_uuid}  text base 0x{new_base:x}  symbols {new_n}  duplicate names {new_dupes}",
        "",
        f"common names : {len(common)}",
        f"changed      : {len(changed)}",
        f"added        : {len(added)}",
        f"removed      : {len(removed)}",
        "",
        "changed by category (demangled name substring, one function counted per category):",
    ]
    for c in sorted(cats, key=lambda k: -cats[k]):
        lines.append(f"  {c:<18} {cats[c]}")
    lines += [
        "",
        "read next: changed_demangled.txt. A changed function is a 27.2 patch site or a",
        "pure refactor; the two are separated by disassembling the old body and reading",
        "what the new body adds. No reachability claim is made by this file.",
    ]

    with open(os.path.join(out_dir, "summary.txt"), "w") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0


def cmd_summary(args):
    with open(os.path.join(args.out, "summary.txt")) as f:
        sys.stdout.write(f.read())
    return 0


def build_parser():
    p = argparse.ArgumentParser(description="Symbol-level fix-diff of two JavaScriptCore builds")
    sub = p.add_subparsers(dest="command", required=True)
    d = sub.add_parser("diff", help="compare two extracted JavaScriptCore images")
    d.add_argument("old", help="baseline JavaScriptCore (24A446)")
    d.add_argument("new", help="fixed JavaScriptCore (24B156)")
    d.add_argument("-o", "--out", required=True, help="output directory")
    d.set_defaults(func=cmd_diff)
    s = sub.add_parser("summary", help="reprint a stored summary")
    s.add_argument("out")
    s.set_defaults(func=cmd_summary)
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
