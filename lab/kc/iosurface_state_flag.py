#!/usr/bin/env python3
"""Symbolicate the IOSurface 27.0.1 -> 27.2 state-flag patch sites.

Background. `lab/kext_func_diff.py` compares a kext between two decompressed
kernelcaches instruction-by-instruction. For com.apple.iokit.IOSurface the
24A446 (27.0.1) vs 24B5099f (27.2 beta) delta is +6 instructions, and of 2218
diff hunks exactly **3 are pure inserts and 1 is a 2-instruction delete** --
every other hunk is a stub/branch relocation (noise). The real change:

  insert @31811   ldrb w8, [x21, #0xf1]
                  tbz  w8, #0, <ok>
                  add  w20, w20, #0x1b
                  b    <bail>
      ... where w20 had been loaded as 0xe00002bd, so the new return value is
      0xe00002d8 = kIOReturnNotReady. A NEW refusal, gated on a byte flag at
      object+0xf1.

  insert @31965   mov  w8, #1
                  strb w8, [x20, #0xf1]
      ... SETS that same flag byte.

  delete @36873   sturb wzr, [x21, #-8]      ; [old+0xf0] = 0
                  ldur  x0,  [x21, #-0x10]   ; load [old+0xe8]
      ... removed a clear-and-read pair touching the neighbouring flag byte
      0xf0 and a pointer at 0xe8.

So 27.2 adds a readiness flag to an IOSurface-ish object and refuses an
operation while it is set. Naming which functions these are is the first step
to naming the bug.

This tool maps the diff's instruction indices back to VAs, symbolicates them
with the 24A446 symbol table (the vulnerable build is the one that matters)
and prints the enclosing function with branch/call targets resolved.

Usage:
  iosurface_state_flag.py <kernel.decompressed> [options]

  --symbols PATH   symbol table JSON (addr -> name). Default: next to the
                   kernel, with the .decompressed suffix stripped.
  --kext NAME      fileset entry to disassemble (default com.apple.iokit.IOSurface)
  --at N           instruction index to report (repeatable)
  --function       also print the whole enclosing function for each --at
  --context K      instructions of context around each --at (default 12)

Indices are into the concatenated disassembly of the kext's
__TEXT_EXEC.__text in address order -- exactly the indexing kext_func_diff.py
uses, so its hunk headers can be pasted straight in.
"""
import argparse
import bisect
import json
import os
import re
import sys

import capstone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from kext_func_diff import get_section, kext_sections   # noqa: E402
from arm64_sweep import disasm_all                       # noqa: E402

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)


def load_symbols(path):
    with open(path) as f:
        raw = json.load(f)
    syms = sorted((int(k), v) for k, v in raw.items())
    return syms, [a for a, _ in syms]


def sym_at(addrs, syms, addr):
    i = bisect.bisect_right(addrs, addr) - 1
    if i < 0:
        return None, 0
    return syms[i][1], addr - syms[i][0]


def sym_near(addrs, syms, addr, slack):
    """(name, delta) only when a symbol sits within `slack` of addr.

    The kexts in this kernelcache are STRIPPED (the IOSurface fileset entry has
    nsyms 0), so a distant nearest-preceding symbol names the wrong thing. The
    default slack keeps a misleading name out of the report.
    """
    name, d = sym_at(addrs, syms, addr)
    if name is None:
        return None, d
    return (name, d) if d <= slack else (None, d)


ADRP_RE = re.compile(r"^([xw]\d+), (#0x[0-9a-fA-F]+)$")
ADD_RE = re.compile(r"^([xw]\d+), ([xw]\d+), (#0x[0-9a-fA-F]+)$")
LDR_RE = re.compile(r"^([xw]\d+), \[([xw]\d+), (#0x[0-9a-fA-F]+)\]$")


def cstring_at(sections, data, va):
    for seg, sn, addr, sz, fo in sections:
        if sz and addr <= va < addr + sz and "cstring" in sn:
            end = data.find(b"\x00", fo + (va - addr))
            if end > 0:
                return data[fo + (va - addr):end].decode("utf-8", "replace")
    return None


def build_stream(text, base, sections, data):
    """Mirror kext_func_diff.canon_insns: `adrp` is CONSUMED into the following
    add/ldr pair and never emitted, so that tool's instruction indices are ~2.4k
    lower than a plain capstone sweep of the same bytes. Reproducing the
    filtering here is what makes its hunk headers usable. adrp+add / adrp+ldr
    targets are additionally resolved to cstrings, which is how these functions
    get identified at all given the kext is stripped.
    """
    page = {}
    entries = []
    for insn in disasm_all(MD, text, base):
        m, ops = insn.mnemonic, insn.op_str
        if m == "adrp":
            g = ADRP_RE.match(ops)
            if g:
                page[g.group(1)] = int(g.group(2).lstrip("#"), 16)
            continue                       # consumed, never emitted
        comment = ""
        g = ADD_RE.match(ops) or LDR_RE.match(ops)
        if g and g.group(2) in page:
            va = page.pop(g.group(2)) + int(g.group(3).lstrip("#"), 16)
            s = cstring_at(sections, data, va)
            comment = f'"{s}"' if s is not None else f"0x{va:x}"
        else:
            for r in list(page):
                if re.search(rf"[^0-9a-zA-Z]{r}[^0-9a-zA-Z]", ops):
                    page.pop(r, None)
        entries.append((insn.address, m, ops, comment))
    return entries


def main(argv=None):
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("kernel")
    ap.add_argument("--symbols")
    ap.add_argument("--kext", default="com.apple.iokit.IOSurface")
    ap.add_argument("--at", type=int, action="append", default=[])
    ap.add_argument("--function", action="store_true")
    ap.add_argument("--context", type=int, default=12)
    ap.add_argument("--symslack", type=lambda x: int(x, 0), default=0x400,
                    help="max distance a symbol may sit from an address to be "
                         "trusted (these kexts are stripped)")
    args = ap.parse_args(argv)

    sympath = args.symbols
    if sympath is None:
        base = args.kernel.replace(".decompressed", "")
        for cand in (base + ".symbols.json", args.kernel + ".symbols.json"):
            if os.path.exists(cand):
                sympath = cand
                break
    syms, addrs = ([], [])
    if sympath and os.path.exists(sympath):
        syms, addrs = load_symbols(sympath)
    print(f"kernel : {args.kernel}")
    print(f"symbols: {sympath or '(none)'} - {len(syms)} named addresses")

    data = open(args.kernel, "rb").read()
    name, sections, (kbase, ktop) = kext_sections(data, args.kext)
    print(f"kext   : {name}  vmaddr 0x{kbase:x}..0x{ktop:x} "
          f"({len(sections)} sections)")

    taddr, text = get_section(data, sections, "__TEXT_EXEC", "__text")
    if not text:
        taddr, text = get_section(data, sections, "__TEXT", "__text")
    print(f"__text : 0x{taddr:x}, {len(text)} bytes")

    insns = build_stream(text, taddr, sections, data)
    print(f"insns  : {len(insns)} (adrp folded away, matching kext_func_diff; "
          f"kext is stripped, so names need -{args.symslack:#x} or closer)")

    starts = [i for i, e in enumerate(insns) if e[1] == "bti" and "c" in e[2]]
    if not starts or starts[0] != 0:
        starts = [0] + starts

    def enclosing(idx):
        j = bisect.bisect_right(starts, idx) - 1
        lo = starts[j]
        hi = starts[j + 1] if j + 1 < len(starts) else len(insns)
        return lo, hi

    def targets(ops):
        """Resolve every #0x hex operand to (label, delta, va).

        The label is a symbol ONLY when it is within --symslack; otherwise it is
        the raw target address. Printing a name that sits 13 KB away is worse
        than printing the address (these kexts are stripped).
        """
        out = []
        for tok in ops.replace("[", " ").replace("]", " ").split(","):
            tok = tok.strip()
            if tok.startswith("#0x"):
                try:
                    tgt = int(tok[1:], 16)
                except ValueError:
                    continue
                nm, off = sym_near(addrs, syms, tgt, args.symslack)
                out.append((nm or f"0x{tgt:x}", off, tgt))
        return out

    for idx in args.at:
        if not 0 <= idx < len(insns):
            print(f"\n[!] index {idx} out of range")
            continue
        lo, hi = enclosing(idx)
        addr = insns[idx][0]
        nm, off = sym_near(addrs, syms, addr, args.symslack)
        print(f"\n=== index {idx}  VA 0x{addr:x}  " +
              (f"symbol {nm}+0x{off:x}" if nm else "(unsymbolized)"))
        print(f"    enclosing fn: idx {lo}..{hi}  VA 0x{insns[lo][0]:x}.."
              f"0x{insns[hi-1][0]:x}  ({hi - lo} insns)")
        fnm, foff = sym_near(addrs, syms, insns[lo][0], args.symslack)
        if fnm:
            print(f"    fn symbol   : {fnm}+0x{foff:x}")
        a, b = (lo, hi) if args.function else (
            max(lo, idx - args.context), min(hi, idx + args.context + 1))
        for i in range(a, b):
            ia, im, io, cm = insns[i]
            mark = ">>" if i == idx else "  "
            line = f"{mark} {i:6d} 0x{ia:x}  {im:8s} {io}"
            if cm:
                line += f"    {cm}"
            tg = targets(io)
            if tg:
                line += "   ; -> " + ", ".join(f"{n}+0x{o:x}" for n, o, _ in tg)
            print(line)
        if args.function:
            print("    call targets in function:")
            seen = set()
            for i in range(lo, hi):
                _, im, io, _cm = insns[i]
                if im not in ("bl", "b", "blraa"):
                    continue
                for n, o, _ in targets(io):
                    if n not in seen:
                        seen.add(n)
                        print(f"      {im} {n}+0x{o:x}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
