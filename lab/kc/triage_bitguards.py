#!/usr/bin/env python3
"""Classify a kext_delta_scan JSON's added guards as *bounds* vs *bit-gate*.

`kext_delta_scan --json` records, per candidate, the added guard mnemonics
(`added_guards`) and the subset that are unsigned bounds (`added_ub`).  When
`ANYGUARD` was widened to accept `tbz`/`tbnz` (STATUS 291), the candidate list
gained a new class: functions whose *only* added guard is a single-bit
test-and-branch.  Those are not the ANE-fix/bounds shape; they are flag or
state gates.  This tool separates them so a `tbz`/`tbnz`-only candidate is not
mistaken for a recovered bounds check.

A guard is classified by the instruction that *produces the tested register*:

  bit-gate   : tbz/tbnz whose tested register was loaded from a struct field
               (`ldr`/`ldrb`/`ldrh`/`ldur*`) or returned by a `bl` (a status
               or error flag), or masked by a logical op then tested.
  bounds     : the candidate carries an added unsigned compare (`cmp`/`subs`
               feeding `b.hi/lo/hs/ls/cs/cc`) around an indexed access.

Usage:
  triage_bitguards.py --json kds.json [--kernel A.decompressed] [--top N]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

KC = Path(__file__).resolve().parent
sys.path.insert(0, str(KC))
sys.path.insert(0, str(KC.parent))

from arm64_sweep import disasm_all  # noqa: E402
from dump_action_diff import func_insns  # noqa: E402
from kext_func_diff import get_section, kext_sections  # noqa: E402
import funcstarts  # noqa: E402
import capstone  # noqa: E402

BIGHEX = re.compile(r"0x[0-9a-fA-F]{4,}")

# --- kernel decode cache -----------------------------------------------------
# func_insns() re-reads and re-decodes the whole kernelcache per call, which is
# prohibitively slow when classifying hundreds of candidates.  Cache the
# (text, base, sorted starts) triple per kernel path once.
_KCACHE = {}


try:  # device-identity guard: prints the image id, refuses $KC_EXPECT
    import kcimage
except ImportError:  # a bare copy still runs, without the guard
    kcimage = None

def _kload(path, name="com.apple.kernel"):
    key = (str(path), name)
    if key in _KCACHE:
        return _KCACHE[key]
    data = Path(path).read_bytes()
    _n, sections, _r = kext_sections(data, name)
    tva, text = get_section(data, sections, "__TEXT_EXEC", "__text")
    if not text:
        tva, text = get_section(data, sections, "__TEXT", "__text")
    starts = sorted(funcstarts.decode(data, name)[2])
    _KCACHE[key] = (text, tva, starts)
    return _KCACHE[key]


def _finsns(path, addr, name="com.apple.kernel"):
    import bisect
    text, tva, starts = _kload(path, name)
    i = bisect.bisect_left(starts, addr)
    if i >= len(starts) or starts[i] != addr:
        return None
    nxt = starts[i + 1] if i + 1 < len(starts) else tva + len(text)
    md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
    return norm(disasm_all(md, text[addr - tva:nxt - tva], addr))

BITBR = re.compile(r"^(tbz|tbnz)\b")
LOAD = re.compile(r"^(ldr|ldrb|ldrh|ldursb|ldursh|ldur|ldursw|ldrsw)\b")
LOGIC = re.compile(r"^(and|orr|eor|ands)\b")
# Mnemonics whose first operand is a register destination (used to find the
# instruction that produced the value a tbz/tbnz tests).  Excludes stores
# (st*, first operand is a source) and branches.
PRODUCER = re.compile(
    r"^(ldr|ldrb|ldrh|ldursb|ldursh|ldur|ldursw|ldrsw|mov|movz|movk|movn|"
    r"and|orr|eor|ands|lsl|lsr|asr|ubfx|sbfx|add|sub|adds|subs|mul|"
    r"ldaxr|ldxr|ldar|ldapr|ldset|ldadd|ldclr|ldeor|swp|bl|blr|csel|csinc)\b")


def _regnum(r):
    return re.sub(r"^[wx]", "", r)


def _dest(ins_str):
    m = re.match(r"^(\w+)\s+([\w.#-]+)", ins_str)
    if not m:
        return None
    mn, op = m.group(1), m.group(2)
    # A call defines the return register (w0/x0); treat it as a producer so a
    # `bl; tbz w0, #b` status/error-flag gate is classified, not left unknown.
    if mn in ("bl", "blr"):
        return "w0"
    if not PRODUCER.match(mn):
        return None
    d = op.split(".")[0]
    return d if re.match(r"^[wx]\d+$", d) else None


def norm(insns):
    return [f"{i.mnemonic} {BIGHEX.sub('0xA', i.op_str)}".strip() for i in insns]


def classify_added(ka, kb, a_va, b_va, added_guards, name="com.apple.kernel"):
    """Return (verdict, [ (guard, producer_insn, kind) ]).

    A and B are *different* kernels with different function-start tables, so
    each address must be decoded against its own kernel, and the kext ``name``
    selects the right fileset entry (non-kernel kexts have their own text).
    """
    import difflib
    a = _finsns(ka, a_va, name)
    b = _finsns(kb, b_va, name)
    if a is None or b is None:
        return "unknown(addr-not-fn-start)", []
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    added_idx = set()
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag in ("insert", "replace"):
            added_idx.update(range(j1, j2))
    kinds = []
    for k in sorted(added_idx):
        s = b[k]
        if not BITBR.match(s):
            continue
        reg = re.match(r"^tbn?z\s+([wx]\d+)", s)
        num = _regnum(reg.group(1)) if reg else "?"
        # Search backwards for the insn that defines the tested register.
        prod, lo = None, max(0, k - 12)
        for j in range(k - 1, lo - 1, -1):
            d = _dest(b[j])
            if d and _regnum(d) == num:
                prod = b[j]
                break
        kind = "unknown"
        if prod:
            if LOAD.match(prod):
                kind = "bit-gate(struct-field / status load)"
            elif prod.startswith(("bl", "blr")):
                kind = "bit-gate(call return value)"
            elif LOGIC.match(prod):
                kind = "bit-gate(masked flag)"
            elif prod.startswith(("mov", "movz", "movk", "movn")):
                kind = "bit-gate(local flag)"
            elif re.match(r"^(ldset|ldadd|ldclr|ldeor|swp|ldxr|ldaxr|ldar|ldapr)", prod):
                kind = "bit-gate(atomic status)"
            elif re.match(r"^(add|sub|adds|subs|csel|csinc|ubfx|sbfx|lsl|lsr|asr|mul)", prod):
                kind = "flag-gate(computed)"
        kinds.append((s, prod, kind))
    verdict = "bit-gate" if kinds and all(
        k[2].startswith("bit-gate") for k in kinds) else (
        "bounds" if added_guards and not any(
            g.startswith(("tbz", "tbnz")) for g in added_guards) else "mixed/unknown")
    return verdict, kinds


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", required=True)
    ap.add_argument("--kernel-a", default=str(KC / "kernel-24A446.decompressed"))
    ap.add_argument("--kernel-b", default=str(KC / "kernel-24B119.decompressed"))
    ap.add_argument("--top", type=int, default=40)
    args = ap.parse_args(argv)
    if kcimage is not None:
        kcimage.guard_pair(args.kernel_a, args.kernel_b)

    rep = json.load(open(args.json))
    rows = []
    for nm, v in rep.items():
        for c in v["cand"]:
            ag = c["added_guards"]
            if not ag:
                continue
            n_bit = sum(1 for g in ag if g.startswith(("tbz", "tbnz")))
            if n_bit == 0:
                continue
            rows.append((nm, c))
    rows.sort(key=lambda t: -float(t[1]["ratio"]))

    print(f"candidates with >=1 tbz/tbnz added guard: {len(rows)}")
    print(f"{'verdict':16s} {'ratio':>6s} {'+guards':>7s}  A -> B\n")
    counts = {}
    for idx, (nm, c) in enumerate(rows):
        # Cheap pre-classification from the JSON: a candidate with an added
        # unsigned bound is bounds-shaped; otherwise inspect the bit-test.
        has_ub = bool(c["added_ub"])
        if has_ub:
            verdict, kinds = "bounds(+ub)", []
        else:
            verdict, kinds = classify_added(
                Path(args.kernel_a), Path(args.kernel_b),
                int(c["a_va"], 16), int(c["b_va"], 16), c["added_guards"], nm)
        counts[verdict] = counts.get(verdict, 0) + 1
        if idx >= args.top:
            continue
        print(f"{verdict:16s} {c['ratio']:>6} {len(c['added_guards']):>7}  "
              f"{c['a_va']} -> {c['b_va']}")
        for g, prod, kind in kinds[:2]:
            print(f"        {g}   <- {prod}   [{kind}]")
    print("\nverdict counts:", json.dumps(counts, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
