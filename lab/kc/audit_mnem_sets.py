#!/usr/bin/env python3
"""Independently measure the false-negative surface of the hand-enumerated
store/load sets that several `lab/kc` scanners still carry.

For each legacy set (copied verbatim from the scanner that owns it) this counts,
over the whole 24A446 decompressed image (com.apple.kernel `__TEXT_EXEC` plus
every kext `__text`), how many instructions:

  * the legacy hand list would match, and
  * the central predicate `isa_mnem` would match,

and reports the difference (the *extra* rows the hand list silently dropped) with
a mnemonic histogram.  This is the independent check on the audit's claim that
those lists are blind to whole instruction families.

Read-only: it disassembles the static image and prints counts; it touches no
device, runs no code, and writes nothing.

Usage: audit_mnem_sets.py [kernel]
"""
import os
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

from arm64_sweep import disasm_all  # noqa: E402
import capstone  # noqa: E402
import isa_mnem  # noqa: E402
from kext_callers import kext_regions  # noqa: E402

DEFAULT = os.path.join(HERE, "kernel-24A446.decompressed")
MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)


# --- legacy sets, verbatim from the scanners under audit ---------------------
LEGACY = {
    "classify_tables.py:63 (args-load)": {
        "pred": isa_mnem.is_load,
        "set": ("ldr", "ldrb", "ldrh", "ldrsw", "ldur", "ldurb"),
    },
    "copyin_dst.py:180 (dst=MEM)": {
        "pred": isa_mnem.is_load,
        "set": ("ldr", "ldp", "ldur", "ldrb", "ldrh", "ldrsw", "ldrsb"),
    },
    "vamap.py:128 (mem-op)": {
        "pred": isa_mnem.is_memory_op,
        "set": ("ldr", "str", "ldrb", "strb", "ldrh", "strh", "ldrsw",
                "ldur", "stur"),
    },
    "verify_ghidra_leads.py:107 (store)": {
        "pred": isa_mnem.is_store,
        "set": ("str", "stp", "strb", "strh"),
    },
    "necp_tlv_stores.py:37 (store mark)": {
        "pred": isa_mnem.is_store,
        "set": ("str", "strb", "strh"),          # verifies startswith('str')
    },
    "delta_string_fingerprint.py:130 (scalar ld)": {
        "pred": isa_mnem.is_load,
        "set": ("ldr", "ldrb", "ldrh"),
    },
    "elimination_verify.py RMW (atom)": {
        "pred": isa_mnem.is_atomic_rmw,
        "set": ("ldadd", "ldadda", "ldaddl", "ldaddal", "ldaddab", "ldaddlb",
                "ldaddalb", "ldclr", "ldclra", "ldclrl", "ldclral", "ldset",
                "ldseta", "ldsetl", "ldsetal", "ldsmax", "ldsmaxl", "ldsmin",
                "ldsminl", "ldumax", "ldumaxl", "ldumin", "lduminl", "cas",
                "casa", "casl", "casal", "casb", "casab", "caslb", "casalb",
                "cash", "cashl", "swp", "swpa", "swpl", "swpal"),
    },
    "elimination_verify.py PAIRMEM": {
        "pred": isa_mnem.is_pair_memory,
        "set": ("stp", "ldp", "stxp", "ldxp", "stlxp", "ldaxp"),
    },
}


def text_regions(data):
    """(fileoff, filesize, vmaddr, name) for the core kernel + every kext __text.

    Deduplicated on (fileoff, filesize): `kext_regions` already yields the core
    kernel's `__TEXT_EXEC` section, so appending it again from the fileset
    section list would count every core-kernel instruction twice.  The earlier
    revision did exactly that and reported 12,951,104 instructions where the
    image holds ~10.71M (see results/scanner_fp_fn_recheck_2026-11-10.md).
    Set-inclusion results are unaffected (a duplicate row is the same
    instruction), but any instruction count or percentage derived from the old
    total was inflated by ~21%.
    """
    out = []
    from kcfileset import load_kernel
    _d, ks = load_kernel(DEFAULT)
    k = ks["com.apple.kernel"]
    for seg, sect, va, sz, fo in k.sections:
        if sect == "__text" and seg in ("__TEXT_EXEC", "__TEXT"):
            out.append((fo, sz, va, "com.apple.kernel/" + seg))
    for f0, f1, va, kn, sn in kext_regions(data):
        if (sn or "").endswith("__text"):
            out.append((f0, f1 - f0, va, kn))
    seen = set()
    uniq = []
    for f0, sz, va, nm in out:
        if (f0, sz) in seen:
            continue
        seen.add((f0, sz))
        uniq.append((f0, sz, va, nm))
    return uniq


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else DEFAULT
    data = open(path, "rb").read()
    regions = text_regions(data)

    stats = {k: {"legacy": 0, "pred": 0, "extra": Counter(), "missed": Counter()}
             for k in LEGACY}
    n_ins = 0
    for f0, sz, va, nm in regions:
        if sz <= 0:
            continue
        for ins in disasm_all(MD, data[f0:f0 + sz], va):
            n_ins += 1
            m = ins.mnemonic
            for name, spec in LEGACY.items():
                inleg = m in spec["set"]
                inpred = bool(spec["pred"](m))
                s = stats[name]
                if inleg:
                    s["legacy"] += 1
                if inpred:
                    s["pred"] += 1
                if inpred and not inleg:
                    s["extra"][m] += 1
                elif inleg and not inpred:
                    s["missed"][m] += 1

    print(f"image: {path}")
    print(f"text regions: {len(regions)}   instructions decoded: {n_ins}\n")
    for name, spec in LEGACY.items():
        s = stats[name]
        print(f"== {name}")
        print(f"   legacy={s['legacy']:8d}   isa_mnem={s['pred']:8d}   "
              f"extra(false-neg surface)={s['pred'] - s['legacy']:8d}   "
              f"legacy-not-covered(expect 0)={s['legacy'] - s['pred']:d}")
        if s["extra"]:
            top = ", ".join(f"{k}x{v}" for k, v in s["extra"].most_common(12))
            print(f"   extra mnemonics: {top}")
        if s["missed"]:
            print(f"   !! legacy matched but predicate did NOT: "
                  f"{dict(s['missed'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
