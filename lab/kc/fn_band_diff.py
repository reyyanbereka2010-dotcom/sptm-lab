#!/usr/bin/env python3
"""Banded Needleman-Wunsch instruction differ for a single kernel function pair.

Why.  `kernel_func_align.py` says *which* functions changed and the multiset of
added mnemonics, but not *where*.  The write-primitive shape we hunt is "a newly
inserted guard immediately dominating a register-indexed store", so we need the
insert positions exactly.  A plain `difflib.SequenceMatcher` on instruction text
slides on repeated blocks (fall-through chains, `stp/ldp` spills); a banded edit
alignment anchored on (mnemonic + register operands) stays put because a small
fix is a small edit distance.

Registers are preserved (deterministic codegen keeps them stable between the two
builds); immediates are blanked, because 27.2's struct-layout drift and constant
pool renumber change them without changing behaviour.

Usage:
  fn_band_diff.py <a-va> <b-va> [<a-va> <b-va> ...]
  fn_band_diff.py --scan-pairs pairs.json     # list of {"a":..,"b":..}
"""
import bisect
import json
import re
import sys

import os
_HERE = os.path.dirname(os.path.abspath(__file__))
_REPO = os.path.dirname(os.path.dirname(_HERE))
sys.path.insert(0, _HERE)
sys.path.insert(0, os.path.join(_REPO, 'lab'))
import capstone
import funcstarts
import isa_mnem
import kernel_func_match as KFM
from arm64_sweep import disasm_all  # noqa: E402

HERE = _HERE
A_PATH = HERE + "/kernel-24A446.decompressed"
B_PATH = HERE + "/kernel-24B119.decompressed"

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = False

_HEX = re.compile(r"0x[0-9a-fA-F]+")
_NUM = re.compile(r"#-?(0x[0-9a-fA-F]+|\d+)")

GUARD = re.compile(r"^(b\.|cbz|cbnz|tbz|tbnz|brk|tst|cmp|ccmp|ccmn)\b")
STORE = re.compile(r"^(str|stur|stp|st1|stxr|stlxr|stadd|ldadd|swp|cas|stllr)\b")
# register-indexed store (attacker-controlled offset shape): [Xn, Xm(, lsl)]
IDXSTORE = re.compile(
    r"^(?:str|stur|strh|strb|st1)\s+\w+,\s*\[[xw]\d+,\s*[xw]\d+"
    r"|^(?:stp|stnp)\s+\w+,\s*\w+,\s*\[[xw]\d+,\s*[xw]\d+")
CALL = re.compile(r"^bl\b")


try:  # device-identity guard: prints the image id, refuses $KC_EXPECT
    import kcimage
except ImportError:  # a bare copy still runs, without the guard
    kcimage = None

def norm(ins):
    s = _HEX.sub("#I", ins.op_str)
    s = _NUM.sub("#I", s)
    return f"{ins.mnemonic} {s}".strip()


def regs_of(ins):
    return tuple(m.group(0) for m in
                 re.finditer(r"\b([xwbhsdqv]\d+|sp|xzr|wzr)\b", ins.op_str))


class Img:
    def __init__(self, path):
        self.data = open(path, "rb").read()
        _, _, st = funcstarts.decode(self.data, "com.apple.kernel")
        self.starts = sorted(st)
        k = KFM.fileset_entry(self.data, "com.apple.kernel")
        self.vm, _, self.fo, _ = next(
            s[1:] for s in KFM.segments(self.data, k) if s[0] == "__TEXT_EXEC")
        self.text = self.data[self.fo:self.fo + 0x2934000]
        self.sset = set(self.starts)
        self.mkey = {}

    def dis(self, st):
        i = bisect.bisect_left(self.starts, st)
        end = self.starts[i + 1] if i + 1 < len(self.starts) else st + 0x400
        return list(disasm_all(MD, self.text[st - self.vm:end - self.vm], st))

    def key(self, st):
        if st not in self.mkey:
            self.mkey[st] = KFM.mnem_key(
                self.text[st - self.vm:self._end(st) - self.vm], st)[0]
        return self.mkey[st]

    def _end(self, st):
        i = bisect.bisect_left(self.starts, st)
        return self.starts[i + 1] if i + 1 < len(self.starts) else st + 0x400


def _eq(a, b):
    return a.mnemonic == b.mnemonic and regs_of(a) == regs_of(b)


def align(ia, ib, band=600):
    """Return list of (op, i, j) with op in M(match)/S(sub)/I(ins)/D(del)."""
    INF = 1 << 30
    n, m = len(ia), len(ib)
    moves = [None]
    prev = {j: j for j in range(0, min(m, band) + 1)}
    prev[-1] = INF
    rowlist = [dict(prev)]
    for i in range(1, n + 1):
        cur = {}
        lo = max(0, i - band)
        hi = min(m, i + band)
        cur[lo - 1] = INF
        backs = {}
        ai = ia[i - 1]
        for j in range(lo, hi + 1):
            if j == 0:
                best, mv = prev.get(0, INF) + 1, "D"
            else:
                c_sub = prev.get(j - 1, INF) + (0 if _eq(ai, ib[j - 1]) else 1)
                c_del = prev.get(j, INF) + 1
                c_ins = cur.get(j - 1, INF) + 1
                best = min(c_sub, c_del, c_ins)
                mv = "M" if c_sub == prev.get(j - 1, INF) else (
                    "S" if best == c_sub else ("D" if best == c_del else "I"))
            cur[j] = best
            backs[j] = mv
        moves.append(backs)
        prev = cur
    i, j = n, m
    ops = []
    while i > 0 or j > 0:
        if i == 0:                       # only insertions remain before the first A insn
            ops.append(("I", None, j - 1))
            j -= 1
            continue
        mv = moves[i].get(j, "D")
        if mv in ("M", "S"):
            ops.append((mv, i - 1, j - 1))
            i -= 1
            j -= 1
        elif mv == "D":
            ops.append(("D", i - 1, None))
            i -= 1
        else:
            ops.append(("I", None, j - 1))
            j -= 1
    ops.reverse()
    return ops


def shapes(IA, IB, a, b, band=600):
    """Return dict with insertion hunks and write-primitive shape hits."""
    ia = IA.dis(a)
    ib = IB.dis(b)
    ops = align(ia, ib, band=band)
    hunks = []
    cur = []
    stat = dict(match=0, sub=0, ins=0, dele=0)
    for mv, i, j in ops:
        if mv == "I":
            cur.append(j)
        else:
            if cur:
                hunks.append(cur)
                cur = []
        stat[{"M": "match", "S": "sub", "I": "ins", "D": "dele"}[mv]] += 1
    if cur:
        hunks.append(cur)
    idx = []
    gs = []
    for h in hunks:
        blk = ib[h[0]:h[-1] + 1]
        for x in blk:
            if IDXSTORE.match(f"{x.mnemonic} {x.op_str}"):
                idx.append((x.address, f"{x.mnemonic} {x.op_str}"))
        g = [i for i, x in enumerate(blk) if GUARD.match(x.mnemonic)]
        s = [i for i, x in enumerate(blk) if isa_mnem.is_store(x.mnemonic)]
        for gi in g:
            nsi = [si for si in s if gi < si <= gi + 5]
            if nsi:
                gs.append((blk[gi].address,
                           f"{blk[gi].mnemonic} {blk[gi].op_str}",
                           f"{blk[nsi[0]].mnemonic} {blk[nsi[0]].op_str}"))
    return dict(nA=len(ia), nB=len(ib), idx=idx, gs=gs, hunks=hunks, **stat)


def report(a, b, IA=None, IB=None, lookahead=6):
    if kcimage is not None:
        kcimage.guard_pair(A_PATH, B_PATH)
    IA = IA or Img(A_PATH)
    IB = IB or Img(B_PATH)
    r = shapes(IA, IB, a, b)
    print(f"=== A {a:#x} ({r['nA']}) -> B {b:#x} ({r['nB']})  "
          f"ins={r['ins']} del={r['dele']} sub={r['sub']} ===")
    for ad, t in r["idx"]:
        print(f"   *** INDEXED STORE {ad:#x}: {t}")
    for ad, g, s in r["gs"]:
        print(f"   guard->store {ad:#x}: {g} -> {s}")


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--scan-pairs":
        IA, IB = Img(A_PATH), Img(B_PATH)
        pairs = json.load(open(sys.argv[2]))
        tot_idx = 0
        for p in pairs:
            a = int(p["a"], 16) if isinstance(p["a"], str) else p["a"]
            b = int(p["b"], 16) if isinstance(p["b"], str) else p["b"]
            r = shapes(IA, IB, a, b)
            tot_idx += len(r["idx"])
            print("A %#x -> B %#x  ins=%d idx=%d gs=%d"
                  % (a, b, r["ins"], len(r["idx"]), len(r["gs"])))
        print("TOTAL INDEXED STORES IN INSERTED HUNKS:", tot_idx)
    else:
        args = sys.argv[1:]
        IA, IB = Img(A_PATH), Img(B_PATH)
        for k in range(0, len(args), 2):
            report(int(args[k], 0), int(args[k + 1], 0), IA, IB)
