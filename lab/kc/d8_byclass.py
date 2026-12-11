#!/usr/bin/env python3
"""
d8_byclass.py -- per-IOKit-class +0xd8 write census.

For each class that owns a bucket-368 (size 289..368) kalloc_type view, collect every
symbol named "<Class>::...", disassemble it, and report every store to object-offset 0xd8
with a shallow provenance slice for the stored value. This maps a *type* (not a kext) to
its +0xd8 writers, which is what the write-primitive L2 search needs.

[INPUT] : ../kext_callers.kext_regions; the symbolized 24A446 image.
[OUTPUT]: stdout census: <class> <sz> <func> +0xNN STR[W/X] src=<class> | <insn>
[POS]   : lab/kc tooling. Sibling of d8_prov.py (kext-wide); this one is class-wide and
          survives symbol-based attribution.
"""
import sys, json, bisect, struct
sys.path.insert(0, "."); sys.path.insert(0, ".."); sys.path.insert(0, "../..")
from kext_callers import kext_regions
import capstone

IMG = "kernel-24A446.decompressed"
data = open(IMG, "rb").read()
regions = kext_regions(data)
syms = json.load(open(IMG + ".symbols.json"))
BASE = 0xfffffff007004000
keys = sorted(int(k) for k in syms)


def off_of(va):
    for f0, f1, v, kn, sn in regions:
        if v <= va < v + (f1 - f0):
            return f0 + (va - v), sn
    return None, None


def cstr(o):
    return data[o:o + 240].split(b"\0")[0].decode("ascii", "replace") if o is not None else None


def fix(w):
    return BASE + (int.from_bytes(w, "little") & 0xFFFFFFFF)


md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)


def is_store_d8(w):
    if (w & 0xFFE00C00) == 0xF9000C00 and ((w >> 10) & 0xFFF) == 27 and (w & 0x1f) != 31:
        return ("STR-X", (w >> 5) & 0x1f, w & 0x1f)
    if (w & 0xFFE00C00) == 0xB9000C00 and ((w >> 10) & 0xFFF) == 54 and (w & 0x1f) != 31:
        return ("STR-W", (w >> 5) & 0x1f, w & 0x1f)
    return None


DEFOPS = {"ldr", "ldur", "ldrb", "ldrh", "ldrsb", "ldrsh", "ldrsw", "mov", "movz", "movk",
          "add", "sub", "adrp", "orr", "and", "eor", "lsl", "lsr", "ubfm", "sbfm", "ldp",
          "csel", "cset", "mvn", "rev", "extr", "madd", "mul", "smull", "umull", "bic", "movn"}


def dst_reg(mnem, ops):
    if mnem not in DEFOPS:
        return None
    o0 = ops[0].strip()
    if o0 and o0[0] in "wx" and o0[1:].isdigit():
        return int(o0[1:])
    return None


def slice_src(win, idx, src):
    """win: list of (addr, insn). Return (class, text) for src reaching win[idx]."""
    cur = src
    for j in range(idx - 1, max(-1, idx - 40), -1):
        _, g = win[j]
        ops = [o.strip() for o in g.op_str.split(",")]
        if g.mnemonic in ("bl", "blr"):
            if cur in (0, 1, 2, 3, 4, 5, 6, 7):
                return ("callret", g.mnemonic + " " + g.op_str)
            continue
        if dst_reg(g.mnemonic, ops) != cur:
            continue
        if g.mnemonic.startswith(("ldr", "ldur")):
            return ("load[" + (ops[1] if len(ops) > 1 else "?") + "]", g.mnemonic + " " + g.op_str)
        if g.mnemonic == "ldp":
            return ("ldp", g.mnemonic + " " + g.op_str)
        if g.mnemonic in ("mov", "movz", "movk", "movn", "mvn"):
            r = ops[1] if len(ops) > 1 else ""
            if r and r[0] in "wx" and r[1:].isdigit():
                cur = int(r[1:]); continue
            return ("const", g.mnemonic + " " + g.op_str)
        return (g.mnemonic, g.mnemonic + " " + g.op_str)
    if cur in (1, 2, 3, 4, 5, 6, 7):
        return ("ARG", "x%d" % cur)
    return ("?", "(no def)")


def main(classes=None):
    # bucket-368 class -> (size, kext)
    cls = {}
    for f0, f1, v, kn, sn in regions:
        if sn != "__kalloc_type":
            continue
        for off in range(f0, f1 - 0x40 + 1, 0x40):
            sz = int.from_bytes(data[off + 0x2c:off + 0x30], "little")
            if not (289 <= sz <= 368):
                continue
            nm = (cstr(off_of(fix(data[off + 0x10:off + 0x18]))[0]) or "?")
            nm = nm.replace("site.", "")
            if nm.startswith("struct ") or nm.startswith("typeof"):
                continue
            cls.setdefault(nm, (sz, kn))
    if classes:
        cls = {k: v for k, v in cls.items() if any(c in k for c in classes)}
    # symbol index by prefix
    pref = {}
    for k in keys:
        nm = syms[str(k)]
        if "::" in nm and "vtable" not in nm and "MetaClass" not in nm and "gMetaClass" not in nm:
            p = nm.split("::")[0]
            pref.setdefault(p, []).append(k)
    out = 0
    for cname, (sz, kn) in sorted(cls.items()):
        vs = pref.get(cname, [])
        if not vs:
            continue
        rows = []
        for va in vs:
            o, sn = off_of(va)
            if o is None or sn != "__text":
                continue
            # function extent: until next symbol or 0x4000
            i = bisect.bisect_right(keys, va)
            end = keys[i] if i < len(keys) else va + 0x4000
            ln = min(end - va, 0x8000)
            k2 = o
            while k2 < o + ln:
                w = struct.unpack_from("<I", data, k2)[0]
                r = is_store_d8(w)
                if r:
                    st = max(o, k2 - 0xC0)
                    win = []
                    kk = st
                    while kk <= k2:
                        g = next(md.disasm(data[kk:kk + 4], va + (kk - o)), None)
                        if g:
                            win.append((kk, g))
                        kk += 4
                    if win:
                        c, t = slice_src(win, len(win) - 1, r[2])
                        rows.append((va, k2 - o, r[0], c, t))
                k2 += 4
        if rows:
            print("### %s  sz=%#x  %s  (%d symbols)" % (cname, sz, kn, len(vs)))
            for va, off, knd, c, t in rows:
                print("    %s +%#x  %-5s src=%s | %s" % (syms[str(va)], off, knd, c, t[:44]))
                out += 1
    print("total +0xd8 sites:", out)


if __name__ == "__main__":
    main(sys.argv[1:] or None)
