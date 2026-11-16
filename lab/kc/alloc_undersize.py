#!/usr/bin/env python3
"""G5 decisive test -- undersized-allocation copyin trace with a *structurally
identified* allocator set (no symbols required).

Why this tool.  STATUS item 104 (2026-11-02) ran the undersized-alloc write
hunt but reached an "allocator + size" for only 11 of 416 `bl copyin` sites and
declared even those false positives, because it could not name the allocators
(the 24A446 core kernel is stripped: `LC_SYMTAB nsyms = 0`).  G5's original
decisive test (resolve `kalloc_type`/`kheap_alloc` from the KDK symbol table)
was refuted -- the KDK ships an arm64e core kernel with 0 function symbols
(`results/kdk_kext_symbols_2026-11-15.md` 6).  G5 was therefore re-scoped to
identify the allocator *structurally*.

Method (this file).
  1. Locate the allocator by its own anchor strings.  Every kalloc.c/zalloc.c
     message is referenced as `adrp`+`add` to a `__TEXT` cstring.  A correct
     AArch64 ADRP decode MUST (a) shift the 21-bit immediate left by 12 and
     (b) sign-extend it (it is a signed page offset in +-4 GiB).  Getting either
     wrong -- as the earlier pass did -- yields 0 references.  With it right,
     `"kalloc.c"` resolves to code at 0xa2446d4 / 0xa244d5c ..., `"zalloc.c"` to
     0xa2b3xxx, and `"kalloc_type_view(%s)..."` to 0xaa6exxx.
  2. The function that owns `kalloc.c` computes a *zone* from a size argument
     (`sub w11,w10,#1; clz; lsr; add w11,w9,w11; ...; umaddl x19,w9,#0xc0,zone_array`)
     and calls the zone core at 0xa2b6a18.  That function -- 0xa244988 -- is
     `kalloc_type_impl`: (x0 = kalloc_type_view*, x1 = size, x2 = flags) -> x0.
     0xa24541c is the sibling entry (same shape, 678 callers).  Both ARE size-
     taking allocators; item 104's "pointer-returning helper / add x0,x0,#0xe68"
     verdict mistook the *zone selection* csel inside them for the function's
     whole body.
  3. Taint-trace x1 (the `copyin` destination) forward through each enclosing
     function.  A `bl` to a known allocator plants provenance
     ('alloc', alloc_va, size_arg_taint) on x0; a later `mov x1,x0` (possibly
     via a callee-saved reg) carries it into the destination.  At the copyin we
     compare the allocator's size argument against the copy length (x2).

Output: for every copyin site, one line; then a summary of recall and of any
*resolvable* site where the copy length is not provably <= the allocation.

Usage:
  alloc_undersize.py [--kernel PATH] [--json OUT]
"""
import argparse
import bisect
import json
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import capstone  # noqa: E402

from kext_callers import kext_regions, va_of  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
KERNEL = os.path.join(REPO, "lab/kc/kernel-24A446.decompressed")

COPYIN = 0xFFFF_FFF0_0A3A_CEC0

# `copyout(kaddr, uaddr, len)`: the kernel->user N-byte copy -- the *read* half of
# the same pair.  Identified structurally (2026-11-15): it is the wrapper in the
# `copyio` cluster that validates its x1 as a user range, canonicalises it, and
# calls the *bulk* engine at 0xa1f4bb4 with `x0 = kernel source`, `x2 = len`.
# (Siblings in the cluster are the `fuword`/`suword` accessors and `copyinstr`
# = 0xa3ad8b0, which takes a 4th `lencopied` arg.)  Module docstring bank.
COPYOUT = 0xFFFF_FFF0_0A3A_DA3C

# prim -> (target_va, register to trace).  For copyin the kernel buffer is the
# *destination* (x1); for copyout it is the *source* (x0).  In both, len = x2.
PRIMS = {
    "copyin": (COPYIN, "x1"),
    "copyout": (COPYOUT, "x0"),
}

# Structurally identified allocators (see module docstring).  reg -> size arg.
ALLOCATORS = {
    0xFFFF_FFF0_0A24_4988: "x1",   # kalloc_type_impl  (view, size, flags)
    0xFFFF_FFF0_0A24_541C: "x1",   # kalloc_type sibling
}

BL_OPC = 0x94000000
B_OPC = 0x14000000
B_MASK = 0xFC000000

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = True

# First operand is read, not written.
_READONLY_FIRST = {
    "cmp", "cmn", "tst", "ccmp", "ccmn", "str", "stp", "stur", "strb", "strh",
    "strd", "st1", "sturh", "sturb", "sttr", "stlrb", "stlr", "stnp", "stxr",
    "stlxr", "b", "bl", "br", "blr", "ret", "retab", "cbz", "cbnz", "tbz",
    "tbnz", "b.eq", "b.ne", "b.hs", "b.lo", "b.hi", "b.ls", "b.ge", "b.le",
    "b.gt", "b.lt", "b.cs", "b.cc", "b.mi", "b.pl", "b.vs", "b.vc", "fcmp",
    "fcmpe", "nop", "hint", "prfm", "pacibsp", "autibsp", "paciasp",
    "autiasp", "stlxrb", "stllr", "casp", "cas", "stxrb", "sxt", "bfi",
    "cfinv", "csdb", "sb", "isb", "dsb", "dmb", "eret", "brk",
}


def build_index(data, regions):
    """target_va -> [caller_va] for every bl/b in the image."""
    n = len(data) // 4
    words = struct.unpack_from(f"<{n}I", data, 0)
    idx = {}
    for i, w in enumerate(words):
        op = w & B_MASK
        if op not in (BL_OPC, B_OPC):
            continue
        off = w & 0x03FFFFFF
        if off & 0x02000000:
            off -= 0x04000000
        cva, _kn, _sn = va_of(regions, i * 4)
        if cva is None:
            continue
        idx.setdefault(cva + (off << 2), []).append(cva)
    return idx


def v2f(regions, va):
    for f0, f1, va0, kn, sn in regions:
        if va0 <= va < va0 + (f1 - f0):
            return f0 + (va - va0)
    return None


_STARTS = {}


def starts_for(data, kext):
    if kext in _STARTS:
        return _STARTS[kext]
    try:
        from funcstarts import decode
        _nm, _b, st = decode(data, kext)
        s = sorted(st)
    except Exception:
        s = None
    _STARTS[kext] = s
    return s


def func_start(data, regions, va):
    _fo, kn, sn = va_of_region(regions, va)
    if kn is None:
        return None
    st = starts_for(data, kn)
    if st:
        i = bisect.bisect_right(st, va) - 1
        if i >= 0 and va - st[i] < 0x40000:
            return st[i]
    return None


def va_of_region(regions, va):
    for f0, f1, va0, kn, sn in regions:
        if va0 <= va < va0 + (f1 - f0):
            return f0 + (va - va0), kn, sn
    return None, None, None


def canon(reg):
    """Canonicalise an AArch64 register name to its 64-bit form.

    `w21` and `x21` are the same physical register; treating them as distinct
    (as an earlier pass did) silently loses `csel w24, …; mov w21, w24;
    mov x1, x21` — a tripwire for the very size-vs-length identity we compare.
    """
    if reg in ("wsp",):
        return "sp"
    if reg in ("wzr",):
        return "xzr"
    if reg == "fp":
        return "x29"
    if len(reg) >= 2 and reg[0] == "w" and reg[1:].isdigit():
        return "x" + reg[1:]
    return reg


def taint_function(data, regions, fstart, site, target_va, trace_reg):
    """Forward taint from fstart; return the taint at the copy *site*.

    `site` is the address of the specific `bl`/`b` to `target_va` to report at.
    A function may contain several such calls; returning at the first one seen
    (the earlier behaviour) reports one site's state for all of them and
    fabricates converges (e.g. `0x…a792b58`, where the second `copyin` writes a
    `sp+8` stack buffer).  `trace_reg` is the register holding the kernel buffer
    (x1 for copyin's destination, x0 for copyout's source); the copy length is
    x2 for both.
    """
    fo = v2f(regions, fstart)
    if fo is None:
        return None
    buf = data[fo:fo + (min(site, fstart + 0x8000) - fstart) + 4]
    # T[reg]  : x1-linkage provenance  ('alloc',tgt,size_sym,size_const,site) ...
    # S[reg]  : symbolic value         ('imm',v) | ('aff',var,mult,add) | ('expr',s)
    # C[reg]  : integer constant when known
    T, S, C = {}, {}, {}
    for i in range(8):
        S[f"x{i}"] = ("aff", f"a{i}", 1, 0)

    def wr(rd, rs):
        T[rd] = T.get(rs)
        S[rd] = S.get(rs)
        if rs in C:
            C[rd] = C[rs]
        else:
            C.pop(rd, None)

    for ins in MD.disasm(buf, fstart):
        if ins.address > site:
            break
        m = ins.mnemonic
        ops = ins.operands
        # ---- calls ----------------------------------------------------------
        if m in ("bl", "b") and ops and ops[0].type == capstone.arm64.ARM64_OP_IMM:
            tgt = ops[0].imm & 0xFFFFFFFFFFFFFFFF
            if tgt == target_va and ins.address == site:
                ts = T.get(trace_reg)
                szsym = ts[2] if (isinstance(ts, tuple) and ts and ts[0] == "alloc") else None
                return (ts, T.get("x2"), C.get(trace_reg), C.get("x2"), szsym, S.get("x2"))
            if m == "b":
                continue              # internal jump / sibling tail call: args unchanged
            if tgt in ALLOCATORS:
                sr = ALLOCATORS[tgt]
                T["x0"] = ("alloc", tgt, S.get(sr), C.get(sr), ins.address)
                S["x0"] = ("expr", f"alloc{tgt:#x}@{ins.address:#x}")
                C.pop("x0", None)
            else:
                for i in range(19):
                    T.pop(f"x{i}", None); S.pop(f"x{i}", None); C.pop(f"x{i}", None)
                T["x0"] = ("callret", tgt, ins.address)
                S["x0"] = ("expr", f"ret{tgt:#x}@{ins.address:#x}")
            continue
        # ---- writes to first operand ----------------------------------------
        if not ops:
            continue
        o0 = ops[0]
        if o0.type != capstone.arm64.ARM64_OP_REG:
            continue
        raw_rd = ins.reg_name(o0.reg)
        rd = canon(raw_rd)
        if m in _READONLY_FIRST:
            continue
        if m in ("movz", "movn"):
            if len(ops) >= 2 and ops[1].type == capstone.arm64.ARM64_OP_IMM:
                v = ops[1].imm
                sh = ops[3].imm if (len(ops) >= 4 and ops[3].type == capstone.arm64.ARM64_OP_IMM) else 0
                if m == "movn":
                    v = (~v) & (0xFFFFFFFF if raw_rd.startswith("w") else 0xFFFFFFFFFFFFFFFF)
                C[rd] = (v << sh) & 0xFFFFFFFFFFFFFFFF
                T[rd] = ("imm", C[rd]); S[rd] = ("imm", C[rd])
                continue
        if m == "movk":
            if len(ops) >= 2 and ops[1].type == capstone.arm64.ARM64_OP_IMM:
                sh = ops[3].imm if (len(ops) >= 4 and ops[3].type == capstone.arm64.ARM64_OP_IMM) else 0
                v = C.get(rd, 0) | ((ops[1].imm & 0xFFFF) << sh)
                C[rd] = v; T[rd] = ("imm", v); S[rd] = ("imm", v)
                continue
        if m in ("mov", "orr", "and", "lsl", "lsr", "asr", "uxth", "uxtw", "sxtw"):
            if len(ops) >= 2 and ops[1].type == capstone.arm64.ARM64_OP_REG:
                rs = canon(ins.reg_name(ops[1].reg))
                if m in ("lsl", "lsr", "asr") and len(ops) >= 3 and ops[2].type == capstone.arm64.ARM64_OP_IMM:
                    sv = S.get(rs)
                    if sv and sv[0] == "aff" and m == "lsl":
                        S[rd] = ("aff", sv[1], sv[2] << ops[2].imm, sv[3])
                    elif sv and sv[0] == "aff" and m in ("lsr", "asr"):
                        S[rd] = ("aff", sv[1], max(1, sv[2] >> ops[2].imm), sv[3] >> ops[2].imm)
                    else:
                        S[rd] = ("expr", f"({sv}<<{ops[2].imm})") if sv else ("undef", ins.address)
                elif m == "and" and len(ops) >= 3 and ops[2].type == capstone.arm64.ARM64_OP_IMM:
                    S[rd] = ("expr", f"({S.get(rs)}&{ops[2].imm:#x})@{ins.address:#x}")
                else:
                    S[rd] = S.get(rs)
                T[rd] = T.get(rs)
                if rs in C and m in ("mov", "orr"):
                    C[rd] = C[rs]
                else:
                    C.pop(rd, None)
                continue
        if m in ("add", "sub") and len(ops) >= 3:
            if ops[1].type == capstone.arm64.ARM64_OP_REG and ops[2].type == capstone.arm64.ARM64_OP_IMM:
                rs = canon(ins.reg_name(ops[1].reg)); imm = ops[2].imm if m == "add" else -ops[2].imm
                sv = S.get(rs)
                if rs in C:
                    C[rd] = (C[rs] + imm) & 0xFFFFFFFFFFFFFFFF
                    T[rd] = ("imm", C[rd]); S[rd] = ("imm", C[rd])
                elif sv and sv[0] == "aff":
                    S[rd] = ("aff", sv[1], sv[2], sv[3] + imm)
                    T[rd] = T.get(rs); C.pop(rd, None)
                else:
                    S[rd] = ("expr", f"({sv}{imm:+d})") if sv else ("undef", ins.address)
                    T[rd] = T.get(rs); C.pop(rd, None)
                continue
            if ops[1].type == capstone.arm64.ARM64_OP_REG and ops[2].type == capstone.arm64.ARM64_OP_REG:
                r1, r2 = canon(ins.reg_name(ops[1].reg)), canon(ins.reg_name(ops[2].reg))
                S[rd] = ("expr", f"({S.get(r1)}+{S.get(r2)})@{ins.address:#x}")
                T[rd] = T.get(r1); C.pop(rd, None)
                continue
        if m in ("csel", "csinc", "csinv", "csneg") and len(ops) >= 3:
            # Conditional select.  If both sources agree, the result is that
            # value; otherwise it is one of two — keep the arm most likely to
            # carry the size (prefer a symbolic 'aff' over a bare constant).
            s1 = S.get(canon(ins.reg_name(ops[1].reg))) if ops[1].type == capstone.arm64.ARM64_OP_REG else None
            s2 = S.get(canon(ins.reg_name(ops[2].reg))) if ops[2].type == capstone.arm64.ARM64_OP_REG else None
            if s1 is not None and s1 == s2:
                S[rd] = s1
            elif s1 and s1[0] == "aff" and (s2 is None or s2[0] != "aff"):
                S[rd] = s1
            elif s2 and s2[0] == "aff" and (s1 is None or s1[0] != "aff"):
                S[rd] = s2
            elif s1 is not None and s2 is not None and s1[0] == "imm" and s2[0] == "imm":
                S[rd] = ("imm", max(s1[1], s2[1]))
                C[rd] = S[rd][1]
            else:
                S[rd] = ("expr", f"csel({s1},{s2})@{ins.address:#x}")
            T[rd] = None; C.pop(rd, None)
            continue
        if m == "neg" and len(ops) >= 2 and ops[1].type == capstone.arm64.ARM64_OP_REG:
            rs = canon(ins.reg_name(ops[1].reg))
            sv = S.get(rs)
            if rs in C:
                C[rd] = (-C[rs]) & 0xFFFFFFFFFFFFFFFF
                T[rd] = ("imm", C[rd]); S[rd] = ("imm", C[rd])
            elif sv and sv[0] == "aff":
                S[rd] = ("aff", sv[1], -sv[2], -sv[3]); T[rd] = None; C.pop(rd, None)
            else:
                S[rd] = ("expr", f"neg({sv})"); T[rd] = None; C.pop(rd, None)
            continue
        if m == "mvn" and len(ops) >= 2 and ops[1].type == capstone.arm64.ARM64_OP_REG:
            rs = canon(ins.reg_name(ops[1].reg))
            if rs in C:
                C[rd] = (~C[rs]) & 0xFFFFFFFFFFFFFFFF
                T[rd] = ("imm", C[rd]); S[rd] = ("imm", C[rd])
            else:
                S[rd] = ("expr", f"mvn({S.get(rs)})"); T[rd] = None; C.pop(rd, None)
            continue
        if m in ("mul", "madd", "umaddl") and len(ops) >= 3:
            r1, r2 = canon(ins.reg_name(ops[1].reg)), canon(ins.reg_name(ops[2].reg))
            v1, v2 = C.get(r1), C.get(r2)
            s1, s2 = S.get(r1), S.get(r2)
            if v1 is not None and s2 and s2[0] == "aff":
                S[rd] = ("aff", s2[1], s2[2] * v1, s2[3] * v1)
            elif v2 is not None and s1 and s1[0] == "aff":
                S[rd] = ("aff", s1[1], s1[2] * v2, s1[3] * v2)
            else:
                S[rd] = ("expr", f"({s1}*{s2})@{ins.address:#x}")
            T[rd] = None; C.pop(rd, None)
            continue
        if m.startswith("ldr") or m.startswith("ldp") or m.startswith("ldur"):
            T[rd] = ("mem", ins.address); S[rd] = ("mem", ins.address); C.pop(rd, None)
            continue
        T[rd] = ("def", ins.address); S[rd] = ("undef", ins.address); C.pop(rd, None)
    return None


def _srep(s):
    """Compact human form of a symbolic value."""
    if s is None:
        return "?"
    if isinstance(s, tuple):
        if s[0] == "imm":
            return hex(s[1])
        if s[0] == "aff":
            return f"{s[1]}*{s[2]}{s[3]:+d}"
        if s[0] == "mem":
            return f"mem@{s[1]:#x}"
        if s[0] == "undef":
            return f"?@{s[1]:#x}"
        return str(s[1])
    return str(s)


def size_compare(asz, lsz, ac, lc):
    """Classify (alloc size, copy len). Returns a short verdict string."""
    if asz is None:
        return "no-size"
    # Identical expressions are always equal — the strongest possible
    # convergence (alloc size == copy length, literally the same register/value).
    if lsz is not None and asz == lsz:
        return "converge"
    if ac is not None and lc is not None:
        return "converge" if lc <= ac else "OVERFLOW"
    if isinstance(asz, tuple) and isinstance(lsz, tuple):
        if asz[0] == "imm" and lsz[0] == "imm":
            return "converge" if lsz[1] <= asz[1] else "OVERFLOW"
        if asz[0] == "aff" and lsz[0] == "aff":
            if asz[1] == lsz[1]:                      # same source variable
                if lsz[2] <= asz[2] and lsz[3] <= asz[3]:
                    return "converge"
                return "SUSPECT-stride"               # copy grows faster than alloc
            return "differ-var"
    return "unknown"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kernel", default=KERNEL)
    ap.add_argument("--json", default=None)
    ap.add_argument("--prim", choices=sorted(PRIMS), default="copyin",
                    help="which copy primitive to trace: copyin (kernel write; "
                         "traces x1) or copyout (kernel read; traces x0)")
    a = ap.parse_args()
    target, trace_reg = PRIMS[a.prim]

    data = open(a.kernel, "rb").read()
    regions = kext_regions(data)
    idx = build_index(data, regions)
    sites = sorted(idx.get(target, []))
    print(f"kernel           : {a.kernel}")
    print(f"{a.prim:16s} : {target:#x}   (tracing {trace_reg}, len x2)")
    print(f"allocators (structurally identified): "
          + ", ".join(f"{k:#x}({v})" for k, v in ALLOCATORS.items()))
    print(f"{a.prim} call sites: {len(sites)}")

    resolved = 0
    resolvable = []
    kinds = {}
    verdicts = {}
    suspects = []
    for cva in sites:
        fs = func_start(data, regions, cva)
        if fs is None:
            kinds["no-funcstart"] = kinds.get("no-funcstart", 0) + 1
            continue
        r = taint_function(data, regions, fs, cva, target, trace_reg)
        if not r:
            kinds["no-disasm"] = kinds.get("no-disasm", 0) + 1
            continue
        tsrc, tx2, c1, c2, szsym, lsym = r
        if isinstance(tsrc, tuple) and tsrc and tsrc[0] == "alloc":
            resolved += 1
            allocva = tsrc[1]
            szconst = tsrc[3]
            allocsite = tsrc[4]
            v = size_compare(szsym, lsym, szconst, c2)
            verdicts[v] = verdicts.get(v, 0) + 1
            rec = {
                a.prim: hex(cva), "func": hex(fs),
                "alloc": hex(allocva), "alloc_site": hex(allocsite),
                "alloc_size_sym": _srep(szsym), "copy_len_sym": _srep(lsym),
                "alloc_size_const": None if szconst is None else hex(szconst),
                "copy_len_const": None if c2 is None else hex(c2),
                "verdict": v,
            }
            resolvable.append(rec)
            kinds["alloc-resolved"] = kinds.get("alloc-resolved", 0) + 1
            if v in ("OVERFLOW", "SUSPECT-stride"):
                suspects.append(rec)
        else:
            key = trace_reg + "=" + (tsrc[0] if isinstance(tsrc, tuple) and tsrc else "clobber/undef")
            kinds[key] = kinds.get(key, 0) + 1

    print(f"\nrecall ({trace_reg} traced to a structural allocator): {resolved}/{len(sites)}")
    print("classification breakdown:")
    for k, v in sorted(kinds.items(), key=lambda kv: -kv[1]):
        print(f"   {v:5d}  {k}")
    print("\nsize verdicts over resolved sites:")
    for k, v in sorted(verdicts.items(), key=lambda kv: -kv[1]):
        print(f"   {v:5d}  {k}")
    print("\nresolvable sites (alloc identity, alloc size expr, copy len expr):")
    for r in resolvable:
        print(f"   {a.prim} {r[a.prim]}  func {r['func']}  "
              f"alloc {r['alloc']}  "
              f"alloc_size=[{r['alloc_size_sym']} / {r['alloc_size_const']}]  "
              f"copy_len=[{r['copy_len_sym']} / {r['copy_len_const']}]  "
              f"-> {r['verdict']}")
    print(f"\nSUSPECT sites (copy length not provably <= alloc size): {len(suspects)}")
    for r in suspects:
        print("   ", r)

    if a.json:
        root = {a.prim: hex(target), "prim": a.prim, "sites": len(sites),
                "resolved": resolved, "verdicts": verdicts,
                "resolvable": resolvable, "suspects": suspects, "kinds": kinds}
        json.dump(root, open(a.json, "w"), indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
