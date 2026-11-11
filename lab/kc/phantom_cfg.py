#!/usr/bin/env python3
"""Read-only CFG pass over the linear sweep: reachable vs unresolved vs likely data.

`mnem_census.py` classified every mnemonic by *what it is*.  It could not ask
the complementary question: "is this word actually executed code, or did a
linear sweep decode data as an instruction?"  A linear sweep resynchronises
after every undecodable word, so it will happily produce a store mnemonic from
four bytes of a jump table, a literal pool, or zero-fill padding.

This tool answers that, conservatively.

Method
------
Seeds   : every `LC_FUNCTION_STARTS` entry (the linker's own function list, not
          a backwards scan for `bti c` -- see funcstarts.py for why that
          heuristic is wrong).
Walk    : intra-procedural recursive descent over the decoded words.  A `b`
          /`b.cond`/`cbz`/`tzbz` target is a successor; `bl` continues at the
          next instruction and its target is enqueued as a new seed; `ret`/`eret`
          end the path; `br`/`blr` (and the PAC-fused `braa`/`blraa`/...) are
          recorded as *indirect* because their target cannot be resolved here.

Buckets (per instruction of the linear sweep)
---------------------------------------------
  CONFIRMED_CODE  reached by the walk from a declared function start
  LIKELY_DATA     not reached, and independently evidenced as data:
                    (a) part of a run of >=2 zero words (padding / zero fill)
                    (b) read by reachable code through a PC-relative literal
                        load (an embedded literal pool)
                    (c) inside a function whose control flow is *fully resolved*
                        (no reached indirect transfer) and whose enclosing
                        unreached run is not a `bti` landing pad
  UNRESOLVED      not reached, and the CFG cannot rule out code

Direction of proof (this is the whole point)
--------------------------------------------
Reachability proves CODE.  Unreachability does NOT prove data.  So UNRESOLVED
is the default and LIKELY_DATA requires positive evidence; the two are never
merged.  A scanner that treats "not reached" as "not a store" would be making
exactly the error this tool exists to avoid.

Known limitations (all quantified in the report, none hidden)
------------------------------------------------------------
  * Indirect branches (`br`/`blr`/`braa`/`blraa`) are not resolved to targets.
    Every jump-table landing pad therefore lands in UNRESOLVED, not CONFIRMED.
  * Entry points are exactly LC_FUNCTION_STARTS.  A function reached only
    through a table/pointer and absent from that list is never seeded, so its
    whole body is UNRESOLVED (or, if its function is fully resolved, could be
    LIKELY_DATA -- see the report's caveat).
  * A `bti` landing pad is guarded against LIKELY_DATA (evidence (c) is not
    applied to it), because it is an indirect-branch target, i.e. code.  This
    relies on Branch Target Identification being enabled (it is, in this
    kernel); without BTI an indirect code entry after a terminal could still be
    mislabelled data.  The residual LIKELY_DATA=(c) population is dominated by
    literal-pool-looking runs after `ret`, which is consistent with data but is
    not a proof.
  * The walk is intra-procedural.  A tail `b` into another region is followed,
    but the call graph is not otherwise traversed.
  * `CONFIRMED_CODE` means "is code", not "is reachable from userspace".  A
    declared but never-called function is still CONFIRMED_CODE.

Read-only.  Writes nothing unless --json PATH is given.

Usage:
    ./venv/bin/python lab/kc/phantom_cfg.py [kernel] [--json PATH] [--validate]
    ./venv/bin/python lab/kc/phantom_cfg.py --selftest
"""
import argparse
import bisect
import collections
import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

import capstone  # noqa: E402
from capstone.arm64 import (  # noqa: E402
    ARM64_OP_IMM, ARM64_GRP_JUMP, ARM64_GRP_CALL)

from arm64_sweep import disasm_all  # noqa: E402
from dart_kext_analyze import find_fileset_entries  # noqa: E402
from isa_mnem import is_store  # noqa: E402
from kext_callers import kext_regions  # noqa: E402
import funcstarts  # noqa: E402

DEFAULT = os.path.join(HERE, "kernel-24A446.decompressed")
MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MASK64 = (1 << 64) - 1

ZERO_RUN_MIN = 2   # a single zero word can be a real `udf`; a run is padding


# ---------------------------------------------------------------------------
# Word-level control-flow classification (masks, not Capstone: the walk decodes
# millions of words and only needs the successor relation).
# ---------------------------------------------------------------------------
def _m(w, mask, val):
    return (w & mask) == val


def _any(w, masks):
    for mask, val in masks:
        if (w & mask) == val:
            return True
    return False


# Indirect branch/call families.  Two encodings per family: the two-register
# PAC form (`braa Xn, Xm`, base 0xD71F0800/0xD73F0800; Rn bits 9..5 and Rm bits
# 20..16 both free -> mask 0xFFFFFC00) and the "Z" form with an implicit XZR
# modifier (`braaz Xn`, base 0xD61F081F/0xD63F081F; only Rn free -> 0xFFFFFC1F).
# An earlier version listed only the Z forms, so the far more common
# two-register forms fell through as ordinary instructions.
_BR_MASKS = (
    (0xFFFFFC1F, 0xD61F0000),   # br   Xn
    (0xFFFFFC1F, 0xD61F081F),   # braaz  Xn
    (0xFFFFFC1F, 0xD61F0C1F),   # brabz  Xn
    (0xFFFFFC00, 0xD71F0800),   # braa Xn, Xm
    (0xFFFFFC00, 0xD71F0C00),   # brab Xn, Xm
)
_BLR_MASKS = (
    (0xFFFFFC1F, 0xD63F0000),   # blr  Xn
    (0xFFFFFC1F, 0xD63F081F),   # blraaz Xn
    (0xFFFFFC1F, 0xD63F0C1F),   # blrabz Xn
    (0xFFFFFC00, 0xD73F0800),   # blraa Xn, Xm
    (0xFFFFFC00, 0xD73F0C00),   # blrab Xn, Xm
)

# All four `bti` forms (`bti`, `bti c`, `bti j`, `bti jc`) share this mask; the
# low three bits that vary are the op2 field.  With Branch Target Identification
# enabled every legal indirect-branch target carries a `bti`, so a `bti` at the
# head of an otherwise-unreached run is positive evidence of *code*.
BTI_MASK, BTI_VAL = 0xFFFFFF1F, 0xD503241F


def step(w, addr):
    """(local_successors, seed_targets, is_indirect) for the word at `addr`."""
    # B (imm26, bit31=0) is an unconditional branch: its target is the only
    # successor.  BL (imm26, bit31=1) is a call: execution continues at addr+4
    # AND the target is enqueued as a function seed.  The earlier mask was
    # 0x7C000000 (bits 30..26 only), which does not include bit31 and so
    # matched BOTH encodings -- every BL was taken for a tail B, dropping the
    # fallthrough.  Mask bit31 too.
    if _m(w, 0xFC000000, 0x14000000):
        return [addr + _sext(w & 0x03FFFFFF, 26) * 4], [], False
    if _m(w, 0xFC000000, 0x94000000):
        return [addr + 4], [addr + _sext(w & 0x03FFFFFF, 26) * 4], False
    # B.cond (imm19)
    if _m(w, 0xFF000010, 0x54000000):
        t = addr + _sext((w >> 5) & 0x7FFFF, 19) * 4
        return [t, addr + 4], [], False
    # CBZ / CBNZ (imm19)
    if _m(w, 0x7E000000, 0x34000000):
        t = addr + _sext((w >> 5) & 0x7FFFF, 19) * 4
        return [t, addr + 4], [], False
    # TBZ / TBNZ (imm14)
    if _m(w, 0x7E000000, 0x36000000):
        t = addr + _sext((w >> 5) & 0x3FFF, 14) * 4
        return [t, addr + 4], [], False
    # RET / RETAA / RETAB
    if _m(w, 0xFFFFFC1F, 0xD65F0000) or w in (0xD65F0BFF, 0xD65F0FFF):
        return [], [], False
    # BR / BRAA / BRAB  (indirect) -- terminal
    if _any(w, _BR_MASKS):
        return [], [], True
    # BLR / BLRAA / BLRAB  (indirect call; execution continues after it)
    if _any(w, _BLR_MASKS):
        return [addr + 4], [], True
    # ERET / ERETAA / ERETAB / BRK / HLT: no successor
    if w in (0xD69F03E0, 0xD69F0BFF, 0xD69F0FFF) \
            or _m(w, 0xFFE0001F, 0xD4200000) \
            or _m(w, 0xFFE0001F, 0xD4400000):
        return [], [], False
    return [addr + 4], [], False


def _sext(v, bits):
    return v - (1 << bits) if (v >> (bits - 1)) & 1 else v


INDIRECT_MASK = lambda w: _any(w, _BR_MASKS + _BLR_MASKS)


class Region:
    def __init__(self, data, ri, f0, f1, va, kn, sn):
        self.ri = ri
        self.f0, self.f1, self.va, self.kn, self.sn = f0, f1, va, kn, sn
        n = (f1 - f0) // 4
        self.n = n
        self.words = np.frombuffer(data, dtype="<u4", offset=f0, count=n)
        self.end = va + n * 4

    def idx(self, a):
        j = (a - self.va) // 4
        return j if (a - self.va) % 4 == 0 and 0 <= j < self.n else None


# ---------------------------------------------------------------------------
# Positive-evidence masks.  Shared by the classifier and the validator so the
# two cannot drift.
# ---------------------------------------------------------------------------
def bti_code_runs(r, un):
    """Mask of unreached words inside a run headed by a `bti` landing pad.

    `un` is the unreached mask.  A run of unreached words whose first word is a
    `bti` is code entered through an indirect branch, not data.
    """
    code_run = np.zeros(r.n, dtype=bool)
    if not un.any():
        return code_run
    is_bti = (r.words & BTI_MASK) == BTI_VAL
    d = np.diff(un.astype(np.int8))
    rs = np.nonzero(np.concatenate(([un[0]], d == 1)))[0]
    re = np.nonzero(np.concatenate((d == -1, [un[-1]])))[0] + 1
    for s0, e0 in zip(rs, re):
        if is_bti[s0]:
            code_run[s0:e0] = True
    return code_run


def zero_runs(r):
    """Mask of words in a run of >= ZERO_RUN_MIN zero words (padding)."""
    zero = (r.words == 0)
    runs = np.zeros(r.n, dtype=bool)
    if zero.any():
        zi = np.nonzero(zero)[0]
        cuts = np.nonzero(np.diff(zi) > 1)[0]
        for g in np.split(zi, cuts + 1):
            if len(g) >= ZERO_RUN_MIN:
                runs[g] = True
    return runs


def literal_targets(r, reached):
    """Addresses reachable code reads via a PC-relative literal load.

    Encoding mask 0x3B000000/0x18000000 == LDR/LDRSW/PRFM (literal); validated
    against Capstone over the whole corpus with 0 false positives and 0 false
    negatives, so no detail-enabled decode pass is needed.
    """
    lit = set()
    lm = ((r.words & 0x3B000000) == 0x18000000) & reached
    for jj in np.nonzero(lm)[0]:
        j = int(jj)
        w = int(r.words[j])
        imm19 = (w >> 5) & 0x7FFFF
        off = (imm19 - (1 << 19)) if (imm19 & 0x40000) else imm19
        t0 = r.va + 4 * j + off * 4
        opc = (w >> 30) & 3
        v = (w >> 26) & 1
        width = 16 if (v and opc >= 2) else (8 if opc == 1 else 4)
        for k in range(0, width, 4):
            lit.add(t0 + k)
    return lit


# ---------------------------------------------------------------------------
# Independent validation.  These do not feed the buckets; they check that the
# buckets rest on a correct successor relation and a complete walk.
# ---------------------------------------------------------------------------
_TERMSET = {"ret", "retaa", "retab", "eret", "eretaa", "eretab", "brk", "hlt"}


def _capstone_expected(ins):
    """(local, seed, indirect, class) for a Capstone insn, from its groups.

    Uses Capstone's instruction *groups* (JUMP/CALL), not a mnemonic table, so
    it is independent of the masks in `step()`.
    """
    a = ins.address
    imms = [o.imm & MASK64 for o in ins.operands if o.type == ARM64_OP_IMM]
    t = max(imms) if imms else None
    g = set(ins.groups)
    if ins.mnemonic in _TERMSET:
        return [], [], False, "term"
    if ARM64_GRP_CALL in g and t is None:
        return [a + 4], [], True, "ind_call"
    if ARM64_GRP_CALL in g:
        return [a + 4], [t], False, "call"
    if ARM64_GRP_JUMP in g and t is None:
        return [], [], True, "ind_jump"
    if ARM64_GRP_JUMP in g and ins.mnemonic == "b":
        return [t], [], False, "jump"
    if ARM64_GRP_JUMP in g:
        return [t, a + 4], [], False, "cjump"
    return [a + 4], [], False, "plain"


def validate(regions, data, seen_all, ind_all, start_idx, locate):
    print("\n-- validation --")

    # (1) decode agreement: step() vs Capstone groups, whole corpus
    _t = time.perf_counter()
    MDd = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
    MDd.detail = True
    n_tot = 0
    mism = collections.Counter()
    ex = collections.defaultdict(list)
    for r in regions:
        for ins in disasm_all(MDd, data[r.f0:r.f1], r.va):
            j = (ins.address - r.va) // 4
            if not (0 <= j < r.n):
                continue
            local, seed, ind = step(int(r.words[j]), ins.address)
            el, es, ei, cls = _capstone_expected(ins)
            n_tot += 1
            if (sorted(set(local)) != sorted(set(el))
                    or sorted(set(seed)) != sorted(set(es)) or bool(ind) != ei):
                mism[cls] += 1
                if len(ex[cls]) < 6:
                    ex[cls].append((ins.mnemonic, ins.op_str, hex(ins.address)))
    print(f"  decode agreement (step vs Capstone groups): {n_tot:,} insns, "
          f"{sum(mism.values())} mismatch(es)  [{time.perf_counter()-_t:.1f}s]")
    for k, v in mism.most_common():
        print(f"     {k}: {v}   e.g. {ex[k][:3]}")

    # (2) walk closure: every reached word's in-corpus successors must be reached
    _t = time.perf_counter()
    viol = collections.Counter()
    vex = collections.defaultdict(list)
    out_of_corpus = 0
    for r in regions:
        seen = seen_all[r.ri]
        for jj in np.nonzero(seen)[0]:
            j = int(jj)
            a = r.va + 4 * j
            local, seed, _ind = step(int(r.words[j]), a)
            for s in local + seed:
                if r.va <= s < r.end:
                    k = (s - r.va) // 4
                    ok = 0 <= k < r.n and seen[k]
                    where = "same-region"
                else:
                    t, tj = locate(s)
                    if t is None:
                        out_of_corpus += 1
                        continue
                    ok = seen_all[t.ri][tj]
                    where = "cross-region"
                if not ok:
                    viol[where] += 1
                    if len(vex[where]) < 6:
                        vex[where].append((r.kn, hex(a), hex(s)))
    print(f"  walk closure (reached -> successors reached): "
          f"{viol['same-region']} same-region + {viol['cross-region']} cross-region "
          f"unreached successor(s); {out_of_corpus} target(s) outside the corpus"
          f"  [{time.perf_counter()-_t:.1f}s]")
    for k in ("same-region", "cross-region"):
        if vex[k]:
            print(f"     {k} e.g. {vex[k][:4]}")

    # (3) function-boundary coverage over LC_FUNCTION_STARTS spans, with the
    #     unreached part of each "suspicious" span decomposed into the same
    #     categories the classifier uses, so code vs data is visible.
    _t = time.perf_counter()
    full = 0
    part_ind = 0
    susp = []
    no_seed = 0
    for r in regions:
        st = start_idx[r.ri]
        if not st:
            no_seed += 1
            continue
        seen = seen_all[r.ri]
        ind = ind_all[r.ri]
        n = r.n
        reached = np.frombuffer(bytes(seen), dtype=np.uint8).astype(bool)
        indr = np.frombuffer(bytes(ind), dtype=np.uint8).astype(bool)
        # The classifier only ever sees *decoded* instructions; restrict the
        # category columns to those so they reconcile with the bucket totals.
        dec = np.zeros(n, dtype=bool)
        for ins in disasm_all(MD, data[r.f0:r.f1], r.va):
            jj = (ins.address - r.va) // 4
            if 0 <= jj < n:
                dec[jj] = True
        un = ~reached
        runs = zero_runs(r)
        code_run = bti_code_runs(r, un)
        lit = literal_targets(r, reached)
        litmask = np.zeros(n, dtype=bool)
        for a in lit:
            d = a - r.va
            if d % 4 == 0 and 0 <= d // 4 < n:
                litmask[d // 4] = True
        st_arr = np.array(st, dtype=np.int64)
        p = np.concatenate(([0], np.cumsum(ind)))
        ends = np.append(st_arr[1:], n)
        func_ok = (p[ends] - p[st_arr]) == 0
        k = np.searchsorted(st_arr, np.arange(n), side="right") - 1
        rf = np.zeros(n, dtype=bool)
        ok = k >= 0
        rf[ok] = func_ok[k[ok]]
        # priority identical to the classifier: zero-run, then bti pad, then
        # literal target, then fully-resolved, else plain unresolved.
        cls = np.zeros(n, dtype=np.uint8)
        cls[un & runs] = 2
        cls[un & ~runs & code_run] = 1
        cls[un & ~runs & ~code_run & litmask] = 3
        cls[un & ~runs & ~code_run & ~litmask & rf] = 4
        cls[un & ~runs & ~code_run & ~litmask & ~rf] = 5
        bounds = list(st) + [n]
        for s, e in zip(st, bounds[1:]):
            span = e - s
            rc = int(np.count_nonzero(reached[s:e]))
            if rc == span:
                full += 1
            elif indr[s:e].any():
                part_ind += 1
            else:
                b = np.bincount(cls[s:e][dec[s:e]], minlength=6)
                nun = int(np.count_nonzero(dec[s:e] & un[s:e]))
                susp.append((r.kn, r.va + 4 * s, span, rc, nun,
                             int(b[1]), int(b[2]), int(b[3]), int(b[4]), int(b[5])))
    print(f"  function boundaries (LC_FUNCTION_STARTS): {full} fully reached, "
          f"{part_ind} partial-with-indirect (expected), {len(susp)} partial "
          f"without any indirect transfer (suspicious)  [{time.perf_counter()-_t:.1f}s]")
    if no_seed:
        print(f"     regions with no seeds: {no_seed}")
    if susp:
        tot = sum(x[4] for x in susp)
        agg = [sum(x[i] for x in susp) for i in range(5, 10)]
        print(f"     unreached decoded instructions in those spans: {tot:,}")
        print(f"        {agg[0]:>9,}  bti landing-pad run (code -> UNRESOLVED)")
        print(f"        {agg[1]:>9,}  zero-fill run (LIKELY_DATA)")
        print(f"        {agg[2]:>9,}  PC-relative literal-load target (LIKELY_DATA)")
        print(f"        {agg[3]:>9,}  fully-resolved function, no bti pad (LIKELY_DATA)")
        print(f"        {agg[4]:>9,}  reachable indirect transfer in function (UNRESOLVED)")
        print(f"     (span/reach in raw 4-byte words; remaining columns decoded)")
        print(f"     {'kext':<44} {'addr':>18} {'span':>7} {'reach':>7} "
              f"{'unrech':>7} {'bti':>7} {'zero':>6} {'lit':>5} {'resolv':>7} {'ind':>6}")
        for kn, a, span, rc, nun, c1, c2, c3, c4, c5 in sorted(
                susp, key=lambda x: -x[4])[:12]:
            print(f"     {kn:<44} {a:>#18x} {span:>7} {rc:>7} "
                  f"{nun:>7} {c1:>7} {c2:>6} {c3:>5} {c4:>7} {c5:>6}")


def _selftest():
    """Regression test for the successor relation and the evidence masks.

    Every assertion here corresponds to a bug found in this pass: the B/BL
    mask (bug #1), the PAC two-register indirect families (bug #2), the `bti`
    guard that keeps landing pads out of LIKELY_DATA, and the literal-load
    encoding used as data evidence.
    """
    A = 0x1000
    # B (bit31=0) is a tail branch: target only, no fallthrough.
    assert step(0x14000000, A) == ([A], [], False)
    assert step(0x14000001, A) == ([A + 4], [], False)
    # BL (bit31=1) calls: fallthrough AND a seed. The old 0x7C000000 mask
    # matched these as B.
    assert step(0x94000000, A) == ([A + 4], [A], False)
    assert step(0x94000001, A) == ([A + 4], [A + 4], False)
    # indirect branch / call, plain and PAC, both encodings per family
    for w, exp in (
            (0xD61F0200, ([], [], True)),        # br x16
            (0xD63F0200, ([A + 4], [], True)),   # blr x16
            (0xD71F0A10, ([], [], True)),        # braa x16, x17
            (0xD71F0E10, ([], [], True)),        # brab x16, x17
            (0xD61F0A1F, ([], [], True)),        # braaz x16
            (0xD73F0A10, ([A + 4], [], True)),   # blraa x16, x17
            (0xD73F0E10, ([A + 4], [], True)),   # blrab x16, x17
            (0xD63F0A1F, ([A + 4], [], True))):  # blraaz x16
        assert step(w, A) == exp, (hex(w), step(w, A), exp)
    # terminals
    for w in (0xD65F03C0, 0xD65F0BFF, 0xD65F0FFF, 0xD69F03E0,
              0xD69F0BFF, 0xD69F0FFF, 0xD4200000):
        assert step(w, A) == ([], [], False), hex(w)
    # bti mask: all four forms match, nop does not
    for w in (0xD503241F, 0xD503245F, 0xD503249F, 0xD50324DF):
        assert (w & BTI_MASK) == BTI_VAL, hex(w)
    assert (0xD503201F & BTI_MASK) != BTI_VAL       # nop
    # literal-load encoding: LDR/LDRSW/PRFM/SIMD literal match; LDR immediate,
    # and ordinary stores/loads, do not
    for w in (0x18000000, 0x58000000, 0x98000000, 0xD8000000, 0x1C000000,
              0x5C000000, 0x9C000000):
        assert (w & 0x3B000000) == 0x18000000, hex(w)
    for w in (0xF9400020, 0xB9400020, 0xF9000020, 0xD503201F):
        assert (w & 0x3B000000) != 0x18000000, hex(w)
    print("phantom_cfg self-test: OK")


def main():
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("kernel", nargs="?", default=DEFAULT)
    ap.add_argument("--json")
    ap.add_argument("--max-passes", type=int, default=6)
    ap.add_argument("--validate", action="store_true",
                    help="run the independent validators (decode agreement vs "
                         "Capstone, walk closure, function-boundary coverage)")
    args = ap.parse_args()

    data = open(args.kernel, "rb").read()

    # --- corpus: exactly the census corpus (core kernel + every kext __text) --
    regions = []
    for f0, f1, va, kn, sn in kext_regions(data):
        if (sn or "").endswith("__text") and f1 - f0 >= 4:
            regions.append(Region(data, len(regions), f0, f1, va, kn, sn))
    regions.sort(key=lambda r: r.va)

    # --- seeds: LC_FUNCTION_STARTS per kext --------------------------------
    starts_by_kext = {}
    fs_fail = []
    for fo, vm, nm in find_fileset_entries(data):
        try:
            _n, _b, st = funcstarts.decode(data, nm)
            starts_by_kext[nm] = sorted(st)
        except SystemExit:
            fs_fail.append(nm)

    va_lo = [r.va for r in regions]

    def locate(a):
        i = bisect.bisect_right(va_lo, a) - 1
        if i < 0 or a >= regions[i].end:
            return None, None
        r = regions[i]
        return r, r.idx(a)

    # per-region sorted start indices
    start_idx = [[] for _ in regions]
    for r in regions:
        for s in starts_by_kext.get(r.kn, ()):
            j = r.idx(s)
            if j is not None:
                start_idx[r.ri].append(j)
    for lst in start_idx:
        lst.sort()

    def walk(r, seeds, extra_out):
        """DFS within `r`.  Returns (visited bytearray, ind_reached bytearray).

        Cross-region targets are accumulated in `extra_out` (list of sets).
        """
        n = r.n
        seen = bytearray(n)
        ind = bytearray(n)
        stack = list(seeds)
        while stack:
            j = stack.pop()
            if j is None or j < 0 or j >= n or seen[j]:
                continue
            seen[j] = 1
            w = int(r.words[j])
            local, seedt, is_ind = step(w, r.va + 4 * j)
            if is_ind:
                ind[j] = 1
            for s in local:
                if r.va <= s < r.end:
                    stack.append((s - r.va) // 4)
                else:
                    t, tj = locate(s)
                    if t is not None:
                        extra_out[t.ri].add(tj)
            for s in seedt:
                t, tj = locate(s)
                if t is not None:
                    extra_out[t.ri].add(tj)
        return seen, ind

    # --- fixpoint over cross-region seeds ----------------------------------
    extra = [set() for _ in regions]
    passes = 0
    for _ in range(args.max_passes):
        passes += 1
        new_extra = [set() for _ in regions]
        for r in regions:
            seeds = list(start_idx[r.ri]) + [j for j in extra[r.ri] if j < r.n]
            walk(r, seeds, new_extra)
        changed = False
        for i in range(len(regions)):
            d = new_extra[i] - extra[i]
            if d:
                extra[i] |= d
                changed = True
        if not changed:
            break

    # --- final pass: reachability + classification -------------------------
    # every reachable *indirect transfer* is what blocks the "fully resolved"
    # data inference; we only need its per-function count, via a prefix sum.
    total = collections.Counter()
    per_region = []
    mnem_by_cat = collections.defaultdict(collections.Counter)
    data_stores = collections.Counter()
    unresolved_reason = collections.Counter()
    data_reason = collections.Counter()
    samples = collections.defaultdict(list)
    seen_all = []
    ind_all = []

    for r in regions:
        seeds = list(start_idx[r.ri]) + [j for j in extra[r.ri] if j < r.n]
        _drop = [set() for _ in regions]
        seen, ind = walk(r, seeds, _drop)
        seen_all.append(seen)
        ind_all.append(ind)

        # undecodable-ness + zero runs
        runs = zero_runs(r)

        # prefix sums of reachable indirect transfers, and of reached code
        p_ind = np.concatenate(([0], np.cumsum(ind))).astype(np.int64)
        st = np.array(start_idx[r.ri], dtype=np.int64)
        st_list = st.tolist()          # hoisted: resolved_func is called per insn

        def resolved_func(j):
            """True if the function containing j has no reached indirect xfer.

            Must return a *Python* bool: `p_ind[b] - p_ind[a]` is a numpy
            integer, so `... == 0` yields np.bool_, and the caller's
            `if rf is True:` identity test would then never match -- every
            unreached word would silently fall through to UNRESOLVED even when
            this rule held.  (This was the "rule reports zero" bug.)
            """
            if not st_list:
                return None
            k = bisect.bisect_right(st_list, j) - 1
            if k < 0:
                return None
            a = st_list[k]
            b = st_list[k + 1] if k + 1 < len(st_list) else r.n
            return int(p_ind[b] - p_ind[a]) == 0

        # An unreached run whose first word is a `bti` is a *branch-target
        # landing pad*: code entered through an indirect branch from elsewhere,
        # not data.  In this kernel, 89% of the words the "fully resolved" rule
        # below would otherwise fire on are `bti` pads (e.g. 23 KB in
        # FairPlayIOKit reachable only via indirect jumps).
        reached = np.frombuffer(bytes(seen), dtype=np.uint8).astype(bool)
        code_run = bti_code_runs(r, ~reached)

        # Positive *data* evidence independent of reachability: an unreached word
        # that reachable code reads through a PC-relative literal load is an
        # embedded literal pool (data in __text).
        lit = literal_targets(r, reached)

        # linear sweep (identical to the census) for mnemonic attribution
        for ins in disasm_all(MD, data[r.f0:r.f1], r.va):
            j = (ins.address - r.va) // 4
            m = ins.mnemonic
            if not (0 <= j < r.n):
                continue
            total["instructions"] += 1
            if seen[j]:
                cat = "CONFIRMED_CODE"
            elif runs[j]:
                cat = "LIKELY_DATA"
                data_reason["zero-fill run"] += 1
            elif code_run[j]:
                cat = "UNRESOLVED"
                unresolved_reason[
                    "unreached branch-target landing pad (bti)"] += 1
            elif (r.va + 4 * j) in lit:
                cat = "LIKELY_DATA"
                data_reason["PC-relative literal-load target"] += 1
            else:
                rf = resolved_func(j)
                if rf is True:
                    cat = "LIKELY_DATA"
                    data_reason["unreachable span, control flow fully resolved"] += 1
                else:
                    cat = "UNRESOLVED"
                    if rf is None:
                        unresolved_reason[
                            "region has no LC_FUNCTION_STARTS seeds"] += 1
                    else:
                        unresolved_reason[
                            "reachable indirect transfer in function "
                            "(br/blr target unresolved)"] += 1
            total[cat] += 1
            mnem_by_cat[cat][m] += 1
            if cat == "LIKELY_DATA" and is_store(m, ins.op_str):
                data_stores[m] += 1
                if len(samples[m]) < 6:
                    samples[m].append("%s %s @ %#x [%s]"
                                      % (m, ins.op_str, ins.address, r.kn))
        per_region.append({"kext": r.kn, "va": r.va, "n": r.n})

    n_ins = total["instructions"]
    print(f"image: {args.kernel}")
    print(f"text regions: {len(regions)}   instructions (linear sweep): {n_ins:,}")
    print(f"kexts with LC_FUNCTION_STARTS: "
          f"{len(starts_by_kext)}   without: {len(fs_fail)}")
    print(f"fixpoint passes: {passes}")
    print()
    for cat in ("CONFIRMED_CODE", "UNRESOLVED", "LIKELY_DATA"):
        c = total[cat]
        print(f"== {cat:16s} {c:>12,}  ({100.0*c/max(n_ins,1):7.4f}%)")
    print(f"== (sum) {'':16s} {total['CONFIRMED_CODE']+total['UNRESOLVED']+total['LIKELY_DATA']:>12,}")

    print("\n-- UNRESOLVED, why the CFG cannot rule out code --")
    for k, v in unresolved_reason.most_common():
        print(f"   {v:>12,}  {k}")

    print("\n-- LIKELY_DATA, positive evidence --")
    for k, v in data_reason.most_common():
        print(f"   {v:>12,}  {k}")

    print("\n-- LIKELY_DATA that are STORE mnemonics (candidate phantoms) --")
    if data_stores:
        for m, c in data_stores.most_common(20):
            print(f"   {m:<12} {c:>10,}")
            for s in samples.get(m, [])[:3]:
                print(f"        {s}")
    else:
        print("   (none)")

    print("\n-- top mnemonics per bucket --")
    for cat in ("LIKELY_DATA", "UNRESOLVED"):
        top = ", ".join(f"{m}x{c}" for m, c in mnem_by_cat[cat].most_common(12))
        print(f"   {cat}: {top}")

    if args.validate:
        validate(regions, data, seen_all, ind_all, start_idx, locate)

    if args.json:
        with open(args.json, "w") as f:
            json.dump({
                "image": args.kernel, "instructions": n_ins,
                "regions": len(regions),
                "seeded_kexts": len(starts_by_kext),
                "function_starts": sum(len(v) for v in starts_by_kext.values()),
                "fixpoint_passes": passes,
                "buckets": {k: total[k] for k in
                            ("CONFIRMED_CODE", "UNRESOLVED", "LIKELY_DATA")},
                "unresolved_reasons": dict(unresolved_reason),
                "likely_data_reasons": dict(data_reason),
                "likely_data_store_mnemonics": dict(data_stores),
                "likely_data_store_samples": {k: v for k, v in samples.items()},
                "mnemonics_by_bucket": {k: dict(v) for k, v in
                                        mnem_by_cat.items()},
            }, f, indent=1)
        print(f"\n[json {args.json}]")
    return 0


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        _selftest()
    else:
        raise SystemExit(main())
