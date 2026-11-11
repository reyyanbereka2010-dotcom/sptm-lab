#!/usr/bin/env python3
"""Enumerate `ipc_port` request-table consumers in the core kernel, with a
*fingerprint-correct* detection plus a corrected stride-16 predicate.

Why this exists
---------------
The shipped `ipc_port_request_table_scan.py` recognizes a request-table index
consumer only via the `ubfiz Xd, Xn, #4, #0x20` scale, so it misses the
equal-semantics `add Xd, Xn, Wm, uxtw #4` and `add Xd, Xn, Xm, lsl #4` forms
(e.g. the strongest site, Site-3 `..._sparm` 0xa214eac, computes its index with
`add x8, x8, w2, uxtw #4`).

A corrected predicate that just widens the stride test is *not* enough on its
own: a bare `movk #0xb9dc` "fingerprint" is not unique to the request-table
code, so a widened test throws false positives (e.g. `0xa215638`, a kalloc-zone
helper). The unambiguous request-table marker is the *writeback load of the
table pointer*:

    ldr  xN, [xM, #0x68]!        ; ipc_port.ip_requests (authenticated)
    movk xK, #0xb9dc, lsl #48
    autda xN, xK

This tool:
  1. finds every core-kernel function that performs that load (the true
     consumer set — walks and teardown included);
  2. inside each, finds every stride-16 index computation and whether its
     destination register is subsequently dereferenced;
  3. prints the index consumers, the fingerprint-only (walk/teardown) functions,
     and, with `--diff`, the false negatives / false positives of the shipped
     scanner's candidate list.

Usage:
  ./venv/bin/python lab/kc/ipc_idx_consumers.py [kernel]
  ./venv/bin/python lab/kc/ipc_idx_consumers.py --diff OLD_SCANNER_STDOUT
"""
from __future__ import annotations

import argparse
import bisect
import os
import re
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))
sys.path.insert(0, str(BASE_DIR.parent))

from arm64_sweep import disasm_all  # noqa: E402
from kext_func_diff import get_section, kext_sections  # noqa: E402
import funcstarts  # noqa: E402

import capstone  # noqa: E402

XREG = re.compile(r"^x\d+$")
MEM_X = re.compile(r"\[(x\d+)(?:[,!\]]|$)")


def rt_fingerprint(insns):
    """Return the address of the request-table writeback load, or None."""
    for i, ins in enumerate(insns):
        if ins.mnemonic != "ldr" or "#0x68]!" not in ins.op_str:
            continue
        win = insns[i + 1 : i + 9]
        if (any(y.mnemonic == "movk" and "0xb9dc" in y.op_str.lower() for y in win)
                and any(y.mnemonic == "autda" for y in win)):
            return ins.address
    return None


def stride16(ins):
    """Return (dst_reg, encoding) if `ins` scales a 32/64-bit index by 16."""
    m, o = ins.mnemonic, ins.op_str.replace(" ", "")
    if m == "ubfiz" and ("#4,#0x20" in o or "#4,#32" in o):
        dst = o.split(",")[0]
        return (dst, "ubfiz") if XREG.match(dst) else None
    if m == "add" and ("uxtw#4" in o):
        dst = o.split(",")[0]
        return (dst, "add-uxtw") if XREG.match(dst) else None
    if m == "add" and ("lsl#4" in o):
        dst = o.split(",")[0]
        return (dst, "add-lsl") if XREG.match(dst) else None
    return None


DEREF_MNEMONICS = {
    "ldr", "str", "ldrb", "strb", "ldrh", "strh", "ldur", "stur",
    "ldxr", "stxr", "cas", "ldadd", "swp", "ldar", "stlr",
}

# The stride-16 destination is an *address* register by construction, so a
# dereference is any memory op within the window that mentions it -- either as
# the sole address reg (`[x12]`) or as the index of `[base, xN]` (Site-1 read
# uses `ubfiz x9, x2, #4, #0x20` then `ldr x8, [x8, x9]`). A 16-instruction
# window is needed because the pointer is PAC re-signed between the `add` and
# the load/store (Site-4 has 11 instructions of `eor/tst/movk` in between).
DEREF_WINDOW = 16


def analyze(insns):
    fp = rt_fingerprint(insns)
    if fp is None:
        return None
    scales = []
    for i, ins in enumerate(insns):
        s = stride16(ins)
        if not s:
            continue
        dst, enc = s
        pat = re.compile(rf"\b{dst}\b")
        derefs, used = [], False
        for j in range(i + 1, min(i + DEREF_WINDOW, len(insns))):
            t = insns[j]
            if not pat.search(t.op_str):
                continue
            # `dst` appears as a *source* operand of a later instruction when it
            # is not that instruction's destination -> the scaled address was
            # consumed (dereferenced, tag-checked, or bound-compared).  Testing
            # "read at all" instead of "directly dereferenceable in-window"
            # avoids a liveness false negative: the relink reallocates registers
            # so the same index math can feed a `csel`/`eor` tag check rather
            # than a load, and a bare-deref test then drops a real consumer
            # (e.g. A 0xa21482c, which B reports as a consumer at 0xa254844).
            if t.op_str.split(",")[0].strip() != dst:
                used = True
            if t.mnemonic in DEREF_MNEMONICS:
                derefs.append(f"{t.address:#x} {t.mnemonic} {t.op_str}")
        scales.append((ins.address, enc, ins.op_str, derefs, used))
    return fp, scales, [s for s in scales if s[4]]


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("kernel", nargs="?",
                    default=str(BASE_DIR / "kernel-24A446.decompressed"))
    ap.add_argument("--diff", default=None,
                    help="shipped-scanner stdout to diff candidate list against")
    args = ap.parse_args()

    data = Path(args.kernel).read_bytes()
    _n, sections, _r = kext_sections(data, "com.apple.kernel")
    tva, text = get_section(data, sections, "__TEXT_EXEC", "__text")
    if not text:
        tva, text = get_section(data, sections, "__TEXT", "__text")
    starts = sorted(funcstarts.decode(data, "com.apple.kernel")[2])
    md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)

    fp_fns, consumers = [], []
    for i, f in enumerate(starts):
        nxt = starts[i + 1] if i + 1 < len(starts) else tva + len(text)
        insns = list(disasm_all(md, text[f - tva : nxt - tva], f))
        if len(insns) < 8:
            continue
        a = analyze(insns)
        if a is None:
            continue
        fp, scales, deref = a
        fp_fns.append((f, fp, scales, len(insns)))
        if deref:
            consumers.append((f, fp, deref, len(insns)))

    print(f"kernel: {args.kernel}")
    print(f"__TEXT_EXEC base {tva:#x}")
    print(f"request-table functions (ldr [x0,#0x68]! + autda 0xb9dc): {len(fp_fns)}")
    print(f"  of which index consumers (deref'd stride-16): {len(consumers)}\n")

    print("=== request-table functions ===")
    for f, fp, scales, n in fp_fns:
        encs = sorted({s[1] for s in scales})
        deref = [s for s in scales if s[4]]
        kind = f"index-consumer ({','.join(encs)})" if deref else "walk/teardown (no stride-16 index)"
        print(f"  {f:#x}  rt-load@{fp:#x}  insns={n}  -> {kind}")

    print("\n=== index consumers (candidate OOB shapes) ===")
    for f, fp, deref, n in consumers:
        encs = sorted({s[1] for s in deref})
        print(f"  {f:#x}  encodings={','.join(encs)}  index-uses={len(deref)}")
        for s in deref[:3]:
            tgt = s[3][0] if s[3] else "(consumed; no direct deref in window)"
            print(f"        [{s[1]}] {s[2]}  ->  {tgt}")

    if args.diff and os.path.exists(args.diff):
        old = set()
        for ln in open(args.diff):
            m = re.match(r"\s*(0x[0-9a-fA-F]+)\s", ln)
            if m:
                old.add(int(m.group(1), 16))
        fset = {f for f, _fp, _s, _n in fp_fns}
        cset = {f for f, _fp, _d, _n in consumers}
        print("\n=== diff vs shipped scanner candidate list ===")
        print(f"shipped candidates parsed: {len(old)}")
        fn = sorted(cset - old)
        print(f"\nfalse NEGATIVES (index consumers shipped scanner missed): {len(fn)}")
        for f in fn:
            print(f"  {f:#x}")
        fp_only = sorted((old & fset) - cset)
        print(f"\nshipped candidates that touch the table but are not index consumers: {len(fp_only)}")
        for f in fp_only:
            print(f"  {f:#x}")
        stray = sorted(old - fset)
        print(f"\nshipped candidates with NO request-table fingerprint (false positives): {len(stray)}")
        for f in stray:
            print(f"  {f:#x}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
