#!/usr/bin/env python3
"""Function-level diff of a kext between two decompressed kernelcaches.

For a kext present in both kernelcaches (e.g. com.apple.iokit.IOUSBHostFamily):
  * extract __TEXT_EXEC.__text and __TEXT.__cstring of both,
  * split __text into functions at `bti c` boundaries (arm64e: every
    function starts with BTI C),
  * hash-match functions in address order (first/last hunks reported),
  * report changed / added / removed functions, and new cstrings.

Usage: kext_func_diff.py <old.decompressed> <new.decompressed> <kext-name> [--disasm]
"""
import difflib
import re
import struct
import sys

import os

import capstone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from arm64_sweep import disasm_all  # noqa: E402
from dart_kext_analyze import find_fileset_entries
from kext_names import KextNameError, resolve_kext_name

MH_MAGIC_64 = 0xFEEDFACF


def u32(buf, off):
    return struct.unpack_from("<I", buf, off)[0]


def u64(buf, off):
    return struct.unpack_from("<Q", buf, off)[0]


def kext_sections(data, name_filter):
    """Resolve `name_filter` uniquely, then return that kext's sections.

    First-substring matching is forbidden: it silently picks the wrong kext
    when several names share a token (e.g. Compression).
    """
    known = [nm for _fo, _vm, nm in find_fileset_entries(data)]
    try:
        want = resolve_kext_name(name_filter, known)
    except KextNameError as exc:
        raise SystemExit(str(exc)) from exc
    match = None
    for fo, vm, nm in find_fileset_entries(data):
        if nm == want:
            match = (fo, vm, nm)
            break
    if match is None:
        raise SystemExit(f"no fileset entry matching {name_filter!r}")
    koff, kvm, kname = match
    if u32(data, koff) != MH_MAGIC_64:
        raise SystemExit("kext header magic mismatch")
    off = koff + 32
    ncmds = u32(data, koff + 16)
    sections = []
    kbase = None
    ktop = None
    for _ in range(ncmds):
        cmd, size = u32(data, off), u32(data, off + 4)
        if cmd == 0x19:  # LC_SEGMENT_64
            segname = data[off + 8: off + 24].rstrip(b"\x00").decode()
            nsects = u32(data, off + 64)
            sect_off = off + 72
            for _ in range(nsects):
                sn = data[sect_off: sect_off + 16].rstrip(b"\x00").decode()
                sect_addr = u64(data, sect_off + 32)
                sect_size = u64(data, sect_off + 40)
                sect_fo = u32(data, sect_off + 48)
                sections.append((segname, sn, sect_addr, sect_size,
                                 sect_fo))
                if kbase is None and sect_size:
                    kbase = sect_addr
                if sect_size:
                    ktop = max(ktop or 0, sect_addr + sect_size)
                sect_off += 80
        off += size
    return kname, sections, (kbase, ktop or 0)


def get_section(data, sections, segname, sectname):
    # Prefer an exact segment+section match; fall back to section name only so
    # callers that pass a preferred segment still find a unique __text blob.
    for sn, so, addr, sz, fo in sections:
        if sn == segname and so == sectname:
            return addr, data[fo: fo + sz]
    for sn, so, addr, sz, fo in sections:
        if so == sectname:
            return addr, data[fo: fo + sz]
    return None, b""


def split_functions(text):
    """Split at every `bti c` (0xD503245F). Returns list of (offset, bytes)."""
    funcs = []
    starts = [i for i in range(0, len(text) - 4, 4)
              if struct.unpack_from("<I", text, i)[0] == 0xD503245F]
    # dedup consecutive hits, ensure the section starts one function
    if not starts or starts[0] != 0:
        starts = [0] + starts
    for i, s in enumerate(starts):
        e = starts[i + 1] if i + 1 < len(starts) else len(text)
        funcs.append((s, text[s:e]))
    return funcs


MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
ABS_RE = re.compile(r"0x[0-9a-fA-F]{12,}")


def canon_insns(text, base, sections):
    """Disassemble text and canonicalize absolute VM addresses to
    (section, offset-within-section) so the same code hashes identically at
    different kext vmaddrs/layouts. adrp+add pairs are folded to a single
    canonical address via light register tracking."""
    secmap = []
    for seg, sn, addr, sz, fo in sections:
        if sz:
            if addr >= (1 << 63):
                addr -= (1 << 64)
            secmap.append((addr, addr + sz, f"{seg}__{sn}"))
    out = []
    adrp_regs = {}
    for insn in disasm_all(MD, text, base):
        s = f"{insn.mnemonic} {insn.op_str}"
        def canon(v):
            v = v if v < (1 << 63) else v - (1 << 64)
            for lo, hi, nm in secmap:
                if lo <= v < hi:
                    return f"{nm}+0x{v - lo:x}"
            return None
        # fold adrp+add: adrp xd, #page ; add xd, xd, #off -> page+off
        m = re.match(r"adrp ([xw]\d+), (#0x[0-9a-fA-F]+)$", s)
        if m:
            adrp_regs[m.group(1)] = int(m.group(2).lstrip("#"), 16)
            continue
        m = re.match(r"(add ([xw]\d+), ([xw]\d+), )(#0x[0-9a-fA-F]+)$", s)
        if not m:
            m = re.match(r"(ldr ([xw]\d+), \[([xw]\d+), )(#0x[0-9a-fA-F]+)\]$", s)
        if m and m.group(2) == m.group(3) and m.group(2) in adrp_regs:
            full = adrp_regs.pop(m.group(2)) + int(m.group(4).lstrip("#"), 16)
            c = canon(full)
            if c:
                s = f"{m.group(1)}#<{c}>"
            else:
                s = f"{m.group(1)}{m.group(4)}"
        else:
            # any other mention of a tracked adrp register consumes it
            for r in list(adrp_regs):
                if re.search(rf"[^0-9a-zA-Z]{r}[^0-9a-zA-Z]", s):
                    adrp_regs.pop(r, None)
        s = ABS_RE.sub(lambda m: canon(int(m.group(0), 16)) or m.group(0), s)
        out.append(s)
    return out


def hashed_functions(otext, oaddr, osec, ntext, naddr, nsec):
    """Return (old_lines, new_lines, old_funcs, new_funcs) where funcs are
    (insn_index, hash) with absolute VM addresses canonicalized to
    (section, offset) form."""
    olines = canon_insns(otext, oaddr, osec)
    nlines = canon_insns(ntext, naddr, nsec)
    ofuncs, nfuncs = [], []
    for lines, out in ((olines, ofuncs), (nlines, nfuncs)):
        starts = [i for i, l in enumerate(lines) if l.startswith("bti ")]
        if not starts or starts[0] != 0:
            starts = [0] + starts
        for i, s in enumerate(starts):
            e = starts[i + 1] if i + 1 < len(starts) else len(lines)
            out.append((s, hash("\n".join(lines[s:e]))))
    return olines, nlines, ofuncs, nfuncs


def cstrings(blob):
    return [s for s in blob.split(b"\x00") if len(s) > 0]


def main():
    old_data = open(sys.argv[1], "rb").read()
    new_data = open(sys.argv[2], "rb").read()
    kname = sys.argv[3]
    want_disasm = "--disasm" in sys.argv

    okname, osec, okspan = kext_sections(old_data, kname)
    nkname, nsec, nkspan = kext_sections(new_data, kname)
    print(f"kext: {okname} (old) / {nkname} (new)")

    otaddr, otext = get_section(old_data, osec, "__TEXT_EXEC", "__text")
    ntaddr, ntext = get_section(new_data, nsec, "__TEXT_EXEC", "__text")
    _, ocstr = get_section(old_data, osec, "__TEXT", "__cstring")
    _, ncstr = get_section(new_data, nsec, "__TEXT", "__cstring")
    print(f"__text: old {len(otext):#x} @ {otaddr:#x}  new {len(ntext):#x} @ "
          f"{ntaddr:#x}  (delta {len(ntext) - len(otext):+#x})")

    # --- cstring diff ---
    oc, nc = cstrings(ocstr), cstrings(ncstr)
    added = [s for s in nc if s not in set(oc)]
    removed = [s for s in oc if s not in set(nc)]
    print(f"\ncstrings: {len(oc)} old, {len(nc)} new; "
          f"+{len(added)} added, -{len(removed)} removed")
    for s in added:
        print(f"  + {s.decode('utf-8', 'replace')}")
    for s in removed:
        print(f"  - {s.decode('utf-8', 'replace')}")

    # --- function diff (VM addresses canonicalized to text-relative) ---
    olines, nlines, ofuncs, nfuncs = hashed_functions(otext, otaddr, osec,
                                                      ntext, ntaddr, nsec)
    print(f"\nfunctions (bti c): old {len(ofuncs)}, new {len(nfuncs)}")

    oh = [f[1] for f in ofuncs]
    nh = [f[1] for f in nfuncs]
    sm = difflib.SequenceMatcher(None, oh, nh, autojunk=False)
    changed = []
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            continue
        print(f"  {op}: old[{i1}:{i2}] -> new[{j1}:{j2}]")
        for k in range(i1, i2):
            print(f"    - func {k}: insn {ofuncs[k][0]} @ "
                  f"{otaddr + ofuncs[k][0] * 4:#x} "
                  f"({ofuncs[k][1]} hash)")
        for k in range(j1, j2):
            print(f"    + func {k}: insn {nfuncs[k][0]} @ "
                  f"{ntaddr + nfuncs[k][0] * 4:#x} "
                  f"({nfuncs[k][1]} hash)")
        changed.append((op, i1, i2, j1, j2))

    if want_disasm:
        print("\n--- disassembly of changed functions (old vs new) ---")
        for op, i1, i2, j1, j2 in changed:
            for tag, lines, funcs, base in (("-", olines, ofuncs, otaddr),
                                           ("+", nlines, nfuncs, ntaddr)):
                for k in range(i1 if tag == "-" else j1,
                               i2 if tag == "-" else j2):
                    s = funcs[k][0]
                    e = funcs[k + 1][0] if k + 1 < len(funcs) else len(lines)
                    print(f"\n{tag} func {k} @ {base + s * 4:#x} "
                          f"({e - s} insns)")
                    for l in lines[s:e][:0x800]:
                        print(f"  {l}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
