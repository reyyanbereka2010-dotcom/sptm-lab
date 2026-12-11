#!/usr/bin/env python3
"""atomic_fix_pair.py — pair 24A446↔24B119 functions and find added overflow checks.

Goal: localize the 27.2 saturation trap around an atomic counter (the reported
CVE-2026-84495/112474 `vm_map_entry` shared-lock fix) without an address-based diff.

Method (single linear pass per kernel, no O(n^2) slicing):
  1. walk each kernel's `__TEXT_EXEC` once, splitting at `pacibsp`, recording the
     mnemonic tuple per function and the addresses of atomic instructions;
  2. functions with an identical tuple exist unchanged -> skipped;
  3. for atomics-bearing functions of bounded size, pair with the most similar
     function of the other build (same-length buckets, SequenceMatcher >= 0.80);
  4. align the pair and report atomic windows where B has a trap-ish instruction
     (brk / b.vs / b.hs / b.cs ...) that A lacks at the aligned index.

    ~/pwnenv/bin/python lab/kc/atomic_fix_pair.py [--top N] [--maxlen N]
"""
import argparse
import collections
import difflib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import capstone  # noqa: E402
import indirect_calls as IC  # noqa: E402

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
MD.skipdata = True
A = "lab/kc/kernel-24A446.decompressed"
B = "lab/kc/kernel-24B119.decompressed"
ATOMIC = ("ldadd", "ldaxr", "cas", "ldset", "ldclr", "ldeor", "swp", "ldumax", "ldsmax")
TRAPISH = ("brk", "b.vs", "b.vc", "b.hs", "b.lo", "b.cc", "b.cs")


try:  # device-identity guard: prints the image id, refuses $KC_EXPECT
    import kcimage
except ImportError:  # a bare copy still runs, without the guard
    kcimage = None

def functions(path):
    """[(entry, mnemonic tuple, [(index, va) of atomics])] in one linear pass."""
    img = IC.Image(path=path)
    out = []
    for seg, vm, fo, fs, _s in IC.segments(img.data, img.ks):
        if seg != "__TEXT_EXEC":
            continue
        blob = img.data[fo:fo + fs]
        cur = None
        seq = []
        atom = []
        for t in MD.disasm(blob, vm):
            if t.mnemonic == "pacibsp":
                if cur is not None and seq:
                    out.append((cur, tuple(seq), atom))
                cur = t.address
                seq = []
                atom = []
                continue
            if cur is None or t.mnemonic == ".byte":
                continue
            if t.mnemonic.startswith(ATOMIC):
                atom.append((len(seq), t.address))
            seq.append(t.mnemonic)
        if cur is not None and seq:
            out.append((cur, tuple(seq), atom))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--top", type=int, default=10)
    ap.add_argument("--ratio", type=float, default=0.80)
    ap.add_argument("--maxlen", type=int, default=320)
    args = ap.parse_args()
    if kcimage is not None:
        kcimage.guard_pair(A, B)

    fa, fb = functions(A), functions(B)
    print("functions: A=%d B=%d" % (len(fa), len(fb)))
    ha = collections.defaultdict(list)
    for e, seq, _a in fa:
        ha[seq].append(e)
    identical = sum(1 for _e, seq, _a in fb if seq in ha)
    print("unchanged (identical mnemonic tuple): %d of %d" % (identical, len(fb)))

    by_len = collections.defaultdict(list)
    for e, seq, atom in fa:
        if atom and len(seq) <= args.maxlen:
            by_len[len(seq)].append((e, seq))
    print("A atomic functions (<=%d insns): %d" % (args.maxlen, sum(len(v) for v in by_len.values())))

    findings, tried = [], 0
    for e, seq, atom in fb:
        if not atom or seq in ha or len(seq) > args.maxlen:
            continue
        trap_here = any(
            any(m in TRAPISH for m in seq[i:i + 8]) for i, _va in atom
        )
        if not trap_here:
            continue
        pool = []
        for d in (-2, -1, 0, 1, 2):
            pool += by_len.get(len(seq) + d, [])
        if not pool:
            continue
        tried += 1
        best = None
        for ae, aseq in pool:
            r = difflib.SequenceMatcher(None, aseq, seq, autojunk=False).ratio()
            if best is None or r > best[0]:
                best = (r, ae, aseq)
        if not best or best[0] < args.ratio:
            continue
        r, ae, aseq = best
        sm = difflib.SequenceMatcher(None, aseq, seq, autojunk=False)
        amap = {}
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag == "equal":
                for d in range(i2 - i1):
                    amap[j1 + d] = i1 + d
        for i, va in atom:
            bwin = list(seq[i:i + 8])
            if not any(m in TRAPISH for m in bwin):
                continue
            ai = amap.get(i)
            if ai is None:
                continue
            awin = list(aseq[ai:ai + 8])
            if not any(m in TRAPISH for m in awin):
                findings.append((r, ae, e, va, " ".join(bwin), " ".join(awin)))
    print("B candidates paired: %d" % tried)
    print("\ncandidate added-check pairs: %d" % len(findings))
    for r, ae, be, va, bwin, awin in findings[:args.top]:
        print("  ratio %.3f  A 0x%x  B 0x%x  atomic 0x%x" % (r, ae, be, va))
        print("      B: %s" % bwin)
        print("      A: %s" % awin)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
