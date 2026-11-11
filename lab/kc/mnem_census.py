#!/usr/bin/env python3
"""Census the *actual* mnemonic domain of a kernelcache, and score `isa_mnem`
against it in both directions.

`audit_mnem_sets.py` proved `hand_list <= isa_mnem` (the false-negative fix).
It never tested `isa_mnem` itself, because it had no ground truth: a predicate
that admits a mnemonic which is not a memory access is invisible to a
set-inclusion check.  This script supplies the missing half.

Phase 1 (census, Capstone only)
    Walk every `__text`/`__TEXT_EXEC` region of the image with `disasm_all`
    and record every distinct mnemonic, its frequency, and one sample word.

Phase 2 (independent verdict, optional)
    If pyvex is importable (run under the angr venv), lift each mnemonic's
    sample word and ask VEX whether the instruction performs a memory Store
    and/or a memory Load.  VEX is a decoder independent of Capstone's mnemonic
    strings, so it cannot share a prefix bug with `isa_mnem`.

Phase 3 (adjudication)
    VEX is *not* authoritative for the atomic read-modify-write family: it
    lifts `cas` as neither load nor store and `ldadd` as load-only.  Those rows
    are reported as VEX_UNDERMODELLED and resolved against the ARM ARM family
    table in GROUND_TRUTH below, never against `isa_mnem`'s own prefixes.

Verdicts per mnemonic:
    AGREE        isa_mnem and ground truth agree
    FALSE_POSITIVE   isa_mnem says memory access, ground truth says it is not
    FALSE_NEGATIVE   ground truth says memory access, isa_mnem misses it
    UNRESOLVED   no ground truth: needs manual adjudication (printed)

Read-only by default: disassembles the static image and prints.  With `--json
PATH` it also writes the full census there (the caller supplies the path so this
script never overwrites an existing report).  Touches no device, runs no code.

Usage:
    venv/bin/python lab/kc/mnem_census.py [kernel] [--json PATH]
    /Users/USER/angr-lab/.venv/bin/python lab/kc/mnem_census.py [kernel]
"""
import collections
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

import capstone  # noqa: E402

import isa_mnem  # noqa: E402
from arm64_sweep import disasm_all  # noqa: E402
from kext_callers import kext_regions  # noqa: E402

DEFAULT = os.path.join(HERE, "kernel-24A446.decompressed")
MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)

# ---------------------------------------------------------------------------
# Ground truth: instruction families that do / do not touch data memory.
# Enumerated from the ARM ARM (A64, DDI0487) chapters C4/C6 by *family name*,
# not by prefix.  Prefix shortcuts are exactly the bug class under test, so the
# oracle must not use them.
# ---------------------------------------------------------------------------
TRUE_STORE = {
    # Load/store register (all sizes, scaled/unscaled/pre/post-indexed)
    "str", "strb", "strh", "stur", "sturb", "sturh",
    # Unprivileged
    "sttr", "sttrb", "sttrh", "stlur", "stlurb", "stlurh",
    # RCpc
    "stlr", "stlrb", "stlrh",
    # Exclusive / pair exclusive
    "stxr", "stlxr", "stxp", "stlxp",
    "stxrb", "stxrh", "stlxrb", "stlxrh",
    # Pair
    "stp", "stnp",
    # SIMD multiple structures / SVE+ SME stores
    "st1", "st2", "st3", "st4", "st1b", "st1h", "st1w", "st1d", "st1q",
    "st2b", "st2h", "st2w", "st2d", "st3b", "st3h", "st3w", "st3d",
    "st4b", "st4h", "st4w", "st4d",
    "stnt1b", "stnt1h", "stnt1w", "stnt1d",
    "st2g", "stzg", "stz2g", "stgm", "stzgm",
    # 64-byte store (FEAT_LS64)
    "st64b", "st64bv", "st64bv0",
    # MTE tag stores
    "stg", "st2g",
    # Atomic SWAP (writes memory)
    "swp", "swpa", "swpl", "swpal", "swpb", "swpab", "swplb", "swpalb",
    "swph", "swpah", "swplh", "swpalh",
    # Atomic compare-and-swap (writes memory)
    "cas", "casa", "casl", "casal",
    "casb", "casab", "caslb", "casalb",
    "cash", "casah", "caslh", "casalh",
    "casp", "caspa", "caspl", "caspal",
    # Atomic memory operations: LDADD/LDSET/LDCLR/LDEOR/LDSMAX/LDSMIN/
    # LDUMAX/LDUMIN all store back to memory
    *{f"ldadd{s}" for s in ("", "a", "l", "al", "b", "ab", "lb", "alb",
                            "h", "ah", "lh", "alh")},
    *{f"ldset{s}" for s in ("", "a", "l", "al", "b", "ab", "lb", "alb",
                            "h", "ah", "lh", "alh")},
    *{f"ldclr{s}" for s in ("", "a", "l", "al", "b", "ab", "lb", "alb",
                            "h", "ah", "lh", "alh")},
    *{f"ldeor{s}" for s in ("", "a", "l", "al", "b", "ab", "lb", "alb",
                            "h", "ah", "lh", "alh")},
    *{f"ldsmax{s}" for s in ("", "a", "l", "al", "b", "ab", "lb", "alb",
                             "h", "ah", "lh", "alh")},
    *{f"ldsmin{s}" for s in ("", "a", "l", "al", "b", "ab", "lb", "alb",
                             "h", "ah", "lh", "alh")},
    *{f"ldumax{s}" for s in ("", "a", "l", "al", "b", "ab", "lb", "alb",
                             "h", "ah", "lh", "alh")},
    *{f"ldumin{s}" for s in ("", "a", "l", "al", "b", "ab", "lb", "alb",
                             "h", "ah", "lh", "alh")},
}

# mnemonics that write memory *without* a store mnemonic (documented boundary
# of the predicate) -- `dc zva` zeroes a 64-byte block.
NON_PREFIX_STORE = {"dc"}

TRUE_LOAD = {
    "ldr", "ldrb", "ldrh", "ldrsb", "ldrsh", "ldrsw",
    "ldur", "ldurb", "ldurh", "ldursb", "ldursh", "ldursw",
    "ldtr", "ldtrb", "ldtrh", "ldtrsb", "ldtrsh", "ldtrsw",
    "ldapur", "ldapurb", "ldapurh", "ldapursb", "ldapursh", "ldapursw",
    "ldlar", "ldlarb", "ldlarh",
    "ldar", "ldarb", "ldarh", "ldapr", "ldaprb", "ldaprh",
    "ldxr", "ldaxr", "ldxp", "ldaxp",
    "ldxrb", "ldxrh", "ldaxrb", "ldaxrh",
    "ldp", "ldnp", "ldpsw",
    "ld1", "ld2", "ld3", "ld4", "ld1b", "ld1h", "ld1w", "ld1d", "ld1q",
    "ld1sb", "ld1sh", "ld1sw",
    "ld2b", "ld2h", "ld2w", "ld2d",
    "ld3b", "ld3h", "ld3w", "ld3d",
    "ld4b", "ld4h", "ld4w", "ld4d",
    "ldnt1b", "ldnt1h", "ldnt1w", "ldnt1d",
    "ld64b", "ldg", "ldgm",
    # replicating / first-fault SVE loads (census-confirmed present)
    "ld1r", "ld2r", "ld3r", "ld4r",
    "ld1rb", "ld1rh", "ld1rw", "ld1rd", "ld1rsb", "ld1rsh", "ld1rsw",
    "ldff1b", "ldff1h", "ldff1w", "ldff1d",
    "ldff1sb", "ldff1sh", "ldff1sw",
}
# The atomic RMW family is a load AND a store.
TRUE_LOAD |= {m for m in TRUE_STORE
              if m.startswith(("cas", "swp", "ldadd", "ldset", "ldclr",
                               "ldeor", "ldsmax", "ldsmin", "ldumax",
                               "ldumin"))}

# Instructions that are neither a load nor a store, but that appear in memory-
# adjacent tooling and are easy to mis-bucket.
NEITHER = {
    "prfm", "prfum", "nop", "dmb", "dsb", "isb", "hint", "yield", "wfe",
    "sev", "brk", "hlt", "bl", "b", "br", "blr", "ret", "retaa", "retab",
    "adrp", "adr", "mov", "movk", "movz", "mvn", "add", "adds", "sub",
    "subs", "cmp", "cmn", "tst", "neg", "csel", "csinc", "csinv", "csneg",
    "ccmp", "ccmn", "and", "ands", "orr", "orrk", "orn", "eor", "eon",
    "bic", "lsl", "lsr", "asr", "ror", "ubfx", "sbfx", "bfi", "bfxil",
    "sxtb", "sxth", "sxtw", "uxtb", "uxth", "uxtw", "madd", "msub",
    "mul", "mneg", "smull", "umull", "smulh", "umulh", "sdiv", "udiv",
    "clz", "cls", "rbit", "rev", "rev16", "rev32", "crc32b", "crc32h",
    "crc32w", "crc32x", "crc32cb", "crc32ch", "crc32cw", "crc32cx",
    "mrs", "msr", "sys", "sysl", "at", "tlbi", "ic", "dc",
    "pacibsp", "paciasp", "paciaz", "pacibz", "autia", "autib", "autda",
    "autdb", "autiasp", "autibsp", "xpaci", "xpaclri", "pacia", "pacib",
    "bti", "sb", "esb", "axflag", "xaflag",
    "fmov", "fadd", "fsub", "fmul", "fdiv", "fmadd", "fcmp", "fcsel",
    "fabs", "fneg", "fsqrt", "frinta", "frintm", "frintn", "frintp",
    "frintz", "fcvt", "fcvtzs", "fcvtzu", "scvtf", "ucvtf",
    "dup", "ins", "umov", "smov", "ext", "zip1", "zip2", "uzp1", "uzp2",
    "trn1", "trn2", "tbl", "tbx", "cnt", "not", "eor3", "bsl", "bit",
    "bif", "cmeq", "cmge", "cmgt", "cmhi", "cmhs", "cmtst", "addv",
    "saddlv", "uaddlv", "smaxv", "sminv", "umaxv", "uminv", "shl", "sshr",
    "ushr", "sli", "sri", "xtn", "sqxtn", "uqxtn", "sxtl", "uxtl",
    "ptrue", "ptrues", "whilelt", "whilele", "whilelo", "whilels",
    "setffr", "rdffr", "wrffr", "smstart", "smstop", "msr", "cntb",
    "cntw", "cntd", "incb", "incw", "incd", "decb", "decw", "decd",
}

# VEX lifts these as neither load nor store although they do access memory.
VEX_UNDERMODELLED = {m for m in TRUE_STORE if m.startswith(("cas",))}


def truth(mnemonic):
    """(is_store, is_load) per the ARM ARM family table, or (None, None)."""
    m = mnemonic
    if m.startswith("dc "):
        # `dc zva` zeroes a 64-byte block (a data write); `dc civac`/`cisw`/
        # `cvau`/... are cache maintenance over the same address (no data
        # value is written to memory).
        return (m == "dc zva"), False
    if m in NON_PREFIX_STORE:
        return True, False
    if m.startswith("b.") or m in NEITHER:
        return False, False
    if m in TRUE_STORE:
        return True, m in TRUE_LOAD
    if m in TRUE_LOAD:
        return False, True
    return None, None


def text_regions(path, data):
    """(fileoff, size, vmaddr, label) for the core kernel + every kext __text.

    Mirrors `audit_mnem_sets.text_regions` so the two tools measure the same
    corpus; the decoded-instruction total is then a checksum between them.
    """
    out = []
    try:
        from kcfileset import load_kernel
        _d, ks = load_kernel(path)
        k = ks["com.apple.kernel"]
        for seg, sect, va, sz, fo in k.sections:
            if sect == "__text" and seg in ("__TEXT_EXEC", "__TEXT"):
                out.append((fo, sz, va, "com.apple.kernel/" + seg))
    except Exception as e:
        # Never silently narrow the corpus: a missing core kernel would drop
        # ~2.2M instructions and make the coverage claim false.
        print("!! core-kernel region enumeration failed: %s: %s"
              % (type(e).__name__, e), file=sys.stderr)
    # kexts (this also yields a com.apple.kernel entry for some images; the
    # (fileoff, size) dedup below keeps the corpus identical to
    # audit_mnem_sets.text_regions).
    for f0, f1, va, kn, sn in kext_regions(data):
        if (sn or "").endswith("__text") and f1 - f0 >= 4:
            out.append((f0, f1 - f0, va, kn))
    seen = set()
    uniq = []
    for f0, sz, va, kn in out:
        if (f0, sz) in seen:
            continue
        seen.add((f0, sz))
        uniq.append((f0, sz, va, kn))
    return uniq


def census(path):
    data = open(path, "rb").read()
    counts = collections.Counter()
    dc_forms = collections.Counter()
    sample = {}
    n_ins = 0
    regions = 0
    for f0, sz, va, kn in text_regions(path, data):
        if sz < 4:
            continue
        regions += 1
        for ins in disasm_all(MD, data[f0:f0 + sz], va):
            n_ins += 1
            key = ins.mnemonic
            if key == "dc":
                # `dc zva` is a data write, every other `dc` form is not, so
                # the operand is part of the identity here.
                key = "dc " + (ins.op_str.split(",")[0] or "?").strip()
                dc_forms[key[3:]] += 1
            counts[key] += 1
            if key not in sample:
                off = ins.address - va
                sample[key] = (int.from_bytes(
                    data[f0 + off:f0 + off + 4], "little"), ins.address, kn,
                    ins.op_str)
    return data, counts, sample, n_ins, regions, dc_forms


def vex_verdict(word):
    """(store, load, ok) from pyvex, or (None, None, False) if unavailable."""
    try:
        import archinfo
        import pyvex
    except Exception:
        return None, None, False
    arch = archinfo.arch_from_id("aarch64")
    code = word.to_bytes(4, "little")
    try:
        irsb = pyvex.lift(code, 0x1000, arch)
    except Exception:
        return None, None, False
    if irsb.jumpkind == "Ijk_NoDecode":
        return None, None, False
    store = any(type(s).__name__ == "Store" for s in irsb.statements)
    seen = set()

    def walk(e):
        seen.add(type(e).__name__)
        for c in e.child_expressions:
            walk(c)

    for st in irsb.statements:
        for e in st.expressions:
            walk(e)
    return store, ("Load" in seen), True


def main():
    argv = sys.argv[1:]
    json_out = None
    if "--json" in argv:
        i = argv.index("--json")
        json_out = argv[i + 1]
        del argv[i:i + 2]
    path = argv[0] if argv else DEFAULT
    data, counts, sample, n_ins, regions, dc_forms = census(path)

    print(f"image: {path}")
    print(f"text regions: {regions}   instructions: {n_ins:,}   "
          f"distinct mnemonics: {len(counts)}")

    fp, fn, unresolved, agree = [], [], [], []
    nonmemory = []
    vex_disagree = collections.Counter()

    for m in sorted(counts, key=lambda k: -counts[k]):
        st_tru, ld_tru = truth(m)
        word, addr, kname, ops = sample[m]
        base = m.split(" ", 1)[0]
        op_arg = ops if base == "dc" else None
        st_isa = isa_mnem.is_store(base, op_arg)
        ld_isa = isa_mnem.is_load(base)
        v_st, v_ld, v_ok = vex_verdict(word)

        row = {
            "mnemonic": m, "count": counts[m], "word": f"0x{word:08x}",
            "sample_addr": addr, "region": kname,
            "isa_store": st_isa, "isa_load": ld_isa,
            "truth_store": st_tru, "truth_load": ld_tru,
            "vex_store": v_st, "vex_load": v_ld, "vex_ok": v_ok,
        }
        if st_tru is None and ld_tru is None:
            # Completeness guard: an unknown mnemonic may only be treated as
            # non-memory if nothing independently suggests otherwise.  A store
            # that `isa_mnem` missed would be exactly the thing hidden here, so
            # any VEX memory op -- or a memory-family prefix -- escalates
            # instead of being assumed harmless.
            if v_st is True or m.startswith(("st", "ld", "cas", "swp")):
                row["reason"] = ("VEX store" if v_st is True
                                 else "memory-family prefix")
                unresolved.append(row)
            else:
                nonmemory.append(row)
            continue
        isa_mem = (st_isa, ld_isa)
        tru_mem = (st_tru, ld_tru)
        if isa_mem == tru_mem:
            agree.append(row)
        elif any(isa_mem) and not any(tru_mem):
            fp.append(row)
        elif any(tru_mem) and not any(isa_mem):
            fn.append(row)
        else:
            # partial: e.g. truth says store+load, isa says store only
            (fp if isa_mem[0] and not tru_mem[0] else fn).append(row)

        if v_ok and (v_st, v_ld) != (st_tru, ld_tru):
            vex_disagree[m] += counts[m]

    def show(title, rows):
        print(f"\n== {title}: {len(rows)} mnemonics, "
              f"{sum(r['count'] for r in rows):,} instructions")
        for r in rows[:40]:
            print(f"   {r['mnemonic']:<10} n={r['count']:<7} "
                  f"isa(st={int(r['isa_store'])},ld={int(r['isa_load'])}) "
                  f"truth(st={int(r['truth_store'])},ld={int(r['truth_load'])}) "
                  f"vex={r['vex_store']}/{r['vex_load']}  {r['word']}")

    show("FALSE POSITIVE (isa_mnem admits, ground truth says not memory)", fp)
    show("FALSE NEGATIVE (ground truth says memory, isa_mnem misses)", fn)
    if fn and dc_forms:
        print(f"   `dc` forms in image: "
              f"{', '.join(f'{k}x{v}' for k, v in dc_forms.most_common())}"
              f"   (only `dc zva` writes memory -- it zeroes a 64-byte block)")
    print(f"\n== AGREED: {len(agree)} mnemonics, "
          f"{sum(r['count'] for r in agree):,} instructions")
    print(f"== RESOLVED NON-MEMORY (guard: no VEX memory op, no memory-family "
          f"prefix): {len(nonmemory)} mnemonics, "
          f"{sum(r['count'] for r in nonmemory):,} instructions")
    print(f"== ESCALATED (unresolved AND memory-suspicious): {len(unresolved)}")
    for r in unresolved:
        print(f"   {r['mnemonic']:<10} n={r['count']:<7} {r['word']}  "
              f"vex={r['vex_store']}/{r['vex_load']}  reason={r.get('reason')}")
    scored = (sum(r["count"] for r in agree)
              + sum(r["count"] for r in fp)
              + sum(r["count"] for r in fn)
              + sum(r["count"] for r in nonmemory))
    print(f"== COVERAGE: {scored:,}/{n_ins:,} instructions classified "
          f"({100.0 * scored / max(n_ins, 1):.4f}%)")
    if vex_disagree:
        print("\n== VEX disagrees with ground truth (VEX is under-modelling; "
              "not evidence against isa_mnem)")
        for m, c in vex_disagree.most_common(20):
            print(f"   {m:<10} n={c}")

    if json_out:
        with open(json_out, "w") as f:
            json.dump({"image": path, "instructions": n_ins,
                       "regions": regions, "distinct": len(counts),
                       "false_positive": fp, "false_negative": fn,
                       "unresolved": unresolved, "agreed": agree,
                       "vex_undermodelled": dict(vex_disagree)}, f, indent=1)
        print(f"\n[json {json_out}]")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
