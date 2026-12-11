#!/usr/bin/env python3
"""
d8_this.py -- definitive +0xd8 store census with def-use slicing.

For every store to object-offset 0xd8 in a chosen set of kexts, walk the AArch64
def-use graph (capstone regs_access) backwards and report the *root* of both the
base register and the stored value. This answers the write-primitive question:

    is there a bucket-368 type whose +0xd8 is (a) written to `this`, and
    (b) sourced from a function argument (x1..x7) or from user-reachable data?

Roots are tagged: this(x0) / this_ss(x19.. = x0) / argN / call(alloc) / const /
load[..] / storechain. A site whose base root is `this` and whose src root is
`argN` or `load[argN..]` is an app-controllable +0xd8 => L2 candidate.

Usage: python3 d8_this.py <kext> [<kext> ...]     (no args: all bucket-368 kexts)
[INPUT] : ../kext_callers.kext_regions; capstone; symbolized 24A446 image.
[OUTPUT]: stdout census only.
[POS]   : lab/kc tooling. Supersedes d8_byclass.py (which only classified the
          src) by also rooting the base and by following register copies.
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
BASE = 0xfffffff007004000

md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
md.detail = True

XTRA = capstone.arm64.ARM64_REG_X0  # first x reg


def xname(rid):
    """capstone reg id -> 'x0'..'x30' or None for x-regs only."""
    if XTRA <= rid < XTRA + 31:
        return "x%d" % (rid - XTRA)
    return None


def off_of(va):
    for f0, f1, v, kn, sn in regions:
        if v <= va < v + (f1 - f0):
            return f0 + (va - v), kn, sn
    return None, None, None


def nearest_sym(va):
    i = bisect.bisect_right(keys, va) - 1
    if i < 0:
        return "?", 0
    return syms[str(keys[i])], va - keys[i]


def cstr(o):
    return data[o:o + 200].split(b"\0")[0].decode("ascii", "replace") if o else None


def fix(w):
    return BASE + (int.from_bytes(w, "little") & 0xFFFFFFFF)


def is_store_d8(w):
    off = (w >> 10) & 0xFFF
    if (w & 0xFFE00C00) == 0xF9000C00 and off == 27:
        return ("STR-X", (w >> 5) & 0x1F, w & 0x1F)
    if (w & 0xFFE00C00) == 0xB9000C00 and off == 54:
        return ("STR-W", (w >> 5) & 0x1F, w & 0x1F)
    if (w & 0xFFE00C00) == 0x39000C00 and off == 0xD8:
        return ("STRB", (w >> 5) & 0x1F, w & 0x1F)
    return None


def bucket368_kexts():
    ks = set()
    for f0, f1, v, kn, sn in regions:
        if sn != "__kalloc_type":
            continue
        for o in range(f0, f1 - 0x40 + 1, 0x40):
            sz = int.from_bytes(data[o + 0x2c:o + 0x30], "little")
            if 289 <= sz <= 368:
                ks.add(kn)
    return ks


def func_start(va):
    i = bisect.bisect_right(keys, va) - 1
    return keys[i] if i >= 0 else va


def root(insns, idx, reg, hops=0, seen=None):
    """Backward def-use slice. insns: list of capstone insns; idx: store index;
    reg: 'xN'. Returns (tag, text)."""
    if seen is None:
        seen = set()
    if hops > 24:
        return ("deep", reg)
    # find nearest instruction at <= idx (exclusive of the store for src? we pass idx-1)
    for j in range(idx, max(-1, idx - 200), -1):
        ins = insns[j]
        rr, rw = ins.regs_access()
        # does it write our reg?
        wrote = False
        for rid in rw:
            if xname(rid) == reg:
                wrote = True
                break
        if not wrote:
            continue
        m = ins.mnemonic
        key = (j, reg)
        if key in seen:
            return ("cycle", reg)
        seen.add(key)
        if m in ("bl", "blr"):
            return ("call", "%s %s" % (m, ins.op_str))
        # read regs (x-regs) excluding the written ones
        srcs = []
        for rid in rr:
            n = xname(rid)
            if n and n not in [xname(r) for r in rw]:
                srcs.append(n)
        ops = [o.strip() for o in ins.op_str.split(",")]
        dst = ops[0] if ops else ""
        if m.startswith(("ldr", "ldur", "ldrb", "ldrh", "ldrsb", "ldrsh", "ldrsw", "ldp", "ldar", "ldxr")):
            mem = ops[1] if len(ops) > 1 else "?"
            base = mem.split("[", 1)[1].split("]")[0].split(",")[0].strip() if "[" in mem else "?"
            if base == "sp":
                return ("ldr[sp]", ins.mnemonic + " " + ins.op_str)
            bt, _ = root(insns, j - 1, base, hops + 1, seen) if base.startswith("x") else ("?", base)
            return ("ldr[%s=%s]" % (base, bt), ins.mnemonic + " " + ins.op_str)
        if m in ("mov", "movz", "movk", "movn", "orr", "and", "add", "sub", "adrp", "lsl", "lsr", "csel", "bic", "ubfm", "sbfm", "mvn", "rev", "extr", "mul", "madd"):
            # is it `mov dst, xN` (register copy)?
            if m == "mov" and len(ops) >= 2 and ops[1].startswith("x") and ops[1][1:].isdigit():
                return root(insns, j - 1, ops[1], hops + 1, seen)
            if m in ("movz", "movk", "movn") or (m == "mov" and not ops[1].startswith("x")) or (m == "mov" and ops[1].startswith("w") and ops[1][1:].isdigit()):
                return ("const", ins.mnemonic + " " + ins.op_str)
            if m == "adrp":
                return ("adrp", ins.mnemonic + " " + ins.op_str)
            if not srcs:
                return ("?op", ins.mnemonic + " " + ins.op_str)
            # follow the first source register (heuristic)
            return root(insns, j - 1, srcs[0], hops + 1, seen)
        if m in ("str", "stp", "strb", "strh"):
            return ("src-is-mem", ins.mnemonic + " " + ins.op_str)
        return ("%s-imm" % m, ins.mnemonic + " " + ins.op_str)
    # no def found within window -> it was live-in
    return ("livein", reg)


def entry_root(reg):
    if reg == "x0":
        return "this"
    if reg in ("x1", "x2", "x3", "x4", "x5", "x6", "x7"):
        return "arg" + reg[1:]
    if reg in ("x19", "x20", "x21", "x22", "x23", "x24", "x25", "x26", "x27", "x28"):
        return "this_ss?"
    return reg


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
                # fixed byte window (symbol ranges are too coarse to be a function start)
                so = off - 0x120
                if so < f0:
                    so = f0
                win = []
                k = so
                while k <= off:
                    g = next(md.disasm(data[k:k + 4], v + (k - f0)), None)
                    if g is not None:
                        win.append(g)
                    k += 4
                if not win:
                    off += 4
                    continue
                si = len(win) - 1
                # base root
                if r[1] == 31:
                    btag = "zr"
                else:
                    btag, btxt = root(win, si - 1, "x%d" % r[1])
                    if btag == "livein":
                        btag = entry_root("x%d" % r[1])
                # src root
                stag, stxt = root(win, si - 1, "x%d" % r[2])
                if stag == "livein":
                    stag = entry_root("x%d" % r[2])
                n, d = nearest_sym(va)
                flag = ""
                if btag in ("this", "this_ss?") and (stag.startswith("arg") or stag.startswith("ldr[") and "arg" in stag):
                    flag = "   <<<< APP-CONTROLLABLE +0xd8?"
                print("  %-52s +0x%-5x %-5s base=%-10s src=%-26s %s" % (
                    n[:52], d, r[0], btag, stag, flag))
                total += 1
            off += 4
    if total == 0:
        print("  (no +0xd8 stores)")


if __name__ == "__main__":
    targets = sys.argv[1:]
    if not targets:
        targets = sorted(bucket368_kexts())
    for t in targets:
        analyze(t)
