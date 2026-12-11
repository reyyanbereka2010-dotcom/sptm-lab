#!/usr/bin/env python3
"""
d8_prov.py -- for a set of kexts, find every store to object-offset 0xd8 and classify
the *source* of the stored value. The write primitive needs *(client+0xd8) to be a value
the app can choose; a store fed by a function argument (or data reached through one) is the
candidate; a store that is a fresh allocator result / constant / self-load is not.

Usage: python3 d8_prov.py <kextname> [<kextname> ...]
Prints one line per store:
  <kext> <func> +0xNN  STR{64,32}  base=<this|other>  src=<class>  | <disasm of src def>
[INPUT] : depends on kext_regions (kext section map) from ../kext_callers; capstone; the
          symbolized 24A446 image.
[OUTPUT]: stdout census only.
[POS]   : lab/kc tooling. Sibling of d8_writers.py; this one adds base==this filtering and a
          backward register-definition slice so symbol misattribution cannot fake a hit.
"""
import sys, json, bisect, struct
sys.path.insert(0, "."); sys.path.insert(0, ".."); sys.path.insert(0, "../..")
from kext_callers import kext_regions
import capstone

IMG = "kernel-24A446.decompressed"
data = open(IMG, "rb").read()
regions = kext_regions(data)
syms = json.load(open(IMG + ".symbols.json"))
keys = sorted(int(k) for k in syms)


def sym_bounds(va):
    i = bisect.bisect_right(keys, va) - 1
    if i < 0:
        return None
    return syms[str(keys[i])]


def off_of(va):
    for f0, f1, v, kn, sn in regions:
        if v <= va < v + (f1 - f0):
            return f0 + (va - v), kn
    return None, None


md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
md.detail = True

STORE64 = 0xF9000C00
MASK64 = 0xFFE00C00
STORE32 = 0xB9000C00
STORE8 = 0x39000C00


def is_store_d8(w):
    off = (w >> 10) & 0xFFF
    if (w & MASK64) == STORE64 and off == 27:      # str xN,[xM,#0xd8]
        return ("STR-X", (w >> 5) & 0x1F, w & 0x1F)
    if (w & MASK64) == STORE32 and off == 54:      # str wN,[xM,#0xd8]
        return ("STR-W", (w >> 5) & 0x1F, w & 0x1F)
    if (w & MASK64) == STORE8 and off == 0xd8:
        return ("STRB", (w >> 5) & 0x1F, w & 0x1F)
    return None


def reg(n):
    return "x%d" % n


def defs_of(ins):
    """return the destination register name written by ins, or None"""
    w = ins.word if hasattr(ins, "word") else None
    if w is None:
        return None
    # str/stp/... don't define; skip stores and branches
    m = ins.mnemonic
    if m.startswith("str") or m.startswith("stp") or m.startswith("b") or m in ("ret", "retab", "bl", "blr", "cbz", "cbnz", "tbz", "tbnz"):
        return None
    ops = ins.op_str.split(",")
    if not ops:
        return None
    dst = ops[0].strip()
    # normalize w<n> -> x<n> for tracking
    if dst[:1] == "w" and dst[1:].isdigit():
        return "x" + dst[1:]
    if dst[:1] == "x" and dst[1:].isdigit():
        return dst
    return None


def src_text(ins):
    return "%s %s" % (ins.mnemonic, ins.op_str)


def classify_src(insns, idx, src):
    """backward slice for src within insns[0..idx]; return (class, text)"""
    cur = src
    steps = 0
    for j in range(idx - 1, max(-1, idx - 24), -1):
        ins = insns[j]
        m = ins.mnemonic
        if m in ("bl", "blr"):
            # a call defines x0..x7 (return / args via pointers); if we are chasing one of those
            if cur in ("x0", "x1", "x2", "x3", "x4", "x5", "x6", "x7"):
                return ("callret", src_text(ins))
            continue
        d = defs_of(ins)
        if d != cur:
            continue
        steps += 1
        ops = [o.strip() for o in ins.op_str.split(",")]
        if m in ("ldr", "ldur", "ldrb", "ldrh", "ldrsb", "ldrsh", "ldrsw", "ldp"):
            return ("load[" + (ops[1] if len(ops) > 1 else "?") + "]", src_text(ins))
        if m in ("mov", "movz", "movk"):
            rest = ops[1] if len(ops) > 1 else ""
            if rest.startswith("x") or rest.startswith("w"):
                cur = "x" + rest.strip("xw") if rest[1:].isdigit() else rest
                if steps > 6:
                    return ("chain", src_text(ins))
                continue
            return ("const", src_text(ins))
        if m in ("add", "adrp", "sub"):
            return ("addr", src_text(ins))
        if m == "orr":
            return ("orr", src_text(ins))
        return (m, src_text(ins))
    if cur in ("x1", "x2", "x3", "x4", "x5", "x6", "x7"):
        return ("arg", cur + " (function argument, unchanged)")
    return ("?", "(no def in window)")


def analyze(kext):
    print("### %s" % kext)
    total = 0
    for f0, f1, v, kn, sn in regions:
        if sn != "__text" or kn != kext:
            continue
        off = f0
        while off < f1 - 4:
            w = struct.unpack_from("<I", data, off)[0]
            r = is_store_d8(w)
            if r and r[1] != 31:
                va = v + (off - f0)
                # decode word-by-word so a literal pool inside the function cannot stop the
                # window before the store (capstone's linear disasm does).
                W = 0x80
                st = off - W
                if st < f0:
                    st = f0
                win = []
                k = st
                while k < off + 4:
                    g = next(md.disasm(data[k:k + 4], v + (k - f0)), None)
                    if g is not None:
                        win.append(g)
                    k += 4
                if win:
                    # base register: is it x0 (this)?
                    basesrc = "?"
                    for k in range(len(win) - 1, max(-1, len(win) - 10), -1):
                        d = defs_of(win[k])
                        if d == reg(r[1]):
                            basesrc = "%s <- %s" % (reg(r[1]), src_text(win[k]))
                            break
                        if win[k].mnemonic in ("bl", "blr"):
                            break
                    cls, txt = classify_src(win, len(win) - 1, reg(r[2]))
                    print("  %s +0x%x  %-5s base=%s  src=%s  | %s" % (
                        sym_bounds(va), va - keys[bisect.bisect_right(keys, va) - 1], r[0], basesrc, cls, txt))
                    total += 1
            off += 4
    if total == 0:
        print("  (no object-offset 0xd8 stores)")


if __name__ == "__main__":
    targets = sys.argv[1:] or ["com.apple.driver.AppleM2ScalerCSCDriver"]
    for t in targets:
        analyze(t)
