#!/usr/bin/env python3
"""Per-kext 24A446 -> 24B119 instruction-level delta, write-primitive lens.

The closed surfaces so far covered `com.apple.kernel` (core) and the BSD/mach
syscall entry tables.  This tool closes the remaining delta surface: EVERY kext
in the fileset, matched function-by-function, scanned for the one shape that
matters for a kernel write primitive:

    an inserted register-indexed store  ( str/stur/strh/strb/st1 Xt,[Xn,Xm] ,
                                          stp/stnp Xa,Xb,[Xn,Xm] )
    or a guard that newly dominates such a store.

Those are the shapes a bounds-fix ADDS in the fixed build (guard + indexed
store) and the shapes a vulnerable build LACKS.  We only ever report what B119
*added* relative to A446, because the operator's live target is A446.

Method (per kext):
  * function boundaries from that kext's own LC_FUNCTION_STARTS,
  * functions paired by mnemonic-multiset signature (equal signatures pair in
    VA order); the unmatched remainder is paired by register-preserving content
    Jaccard, so a function that gained instructions still finds its twin,
  * a pair whose register-preserving normal form is identical is skipped
    (immediate/struct drift cannot masquerade as change),
  * surviving pairs are banded-Needleman-Wunsch aligned (fn_band_diff.align);
    inserted hunks are scanned for indexed stores and guard->indexed-store.

Usage:
  kext_idxstore_delta.py [--kext SUBSTR] [--json OUT] [--txt OUT] [--quiet]
"""
import argparse
import collections
import json
import os
import re
import struct
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

import capstone  # noqa: E402
import kcfileset as KF  # noqa: E402
import funcstarts as FS  # noqa: E402
import fn_band_diff as FBD  # noqa: E402
from arm64_sweep import disasm_all  # noqa: E402

A_PATH = os.path.join(HERE, "kernel-24A446.decompressed")
B_PATH = os.path.join(HERE, "kernel-24B119.decompressed")

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = False
MD.skipdata = True

# ARM64e prologue markers used to subdivide spans that LC_FUNCTION_STARTS does
# not cover (some kexts — e.g. FairPlayIOKit — omit function starts over large
# assembly/crypto regions, leaving 100 KB+ "functions").
PROLOGUES = frozenset((0xD503245F,   # bti c
                       0xD503237F,   # pacibsp
                       0xD503233F))  # paciasp


try:  # device-identity guard: prints the image id, refuses $KC_EXPECT
    import kcimage
except ImportError:  # a bare copy still runs, without the guard
    kcimage = None

def _subdivide(data, K, st, end, thresh=0x2000):
    """Split a span longer than thresh at prologue markers. Returns [(s,e)]."""
    if end - st <= thresh:
        return [(st, end)]
    off = K.va_to_off(st)
    if off is None:
        return [(st, end)]
    blob = data[off:off + (end - st)]
    n = len(blob) // 4
    if n < 4:
        return [(st, end)]
    words = struct.unpack_from("<%dI" % n, blob, 0)
    marks = [0]
    for i in range(1, n):
        if words[i] in PROLOGUES:
            marks.append(i)
    if len(marks) == 1:
        return [(st, end)]
    spans = []
    for k, m in enumerate(marks):
        s = st + m * 4
        e = st + (marks[k + 1] * 4 if k + 1 < len(marks) else (end - st))
        if e > s:
            spans.append((s, e))
    return spans


def kext_objs(data, names=None):
    out = {}
    for fo, vm, nm in KF.fileset_entries(data):
        if names is not None and nm not in names:
            continue
        out[nm] = KF.Kext(data, fo, vm, nm)
    return out


def build_funcs(data, K, starts):
    """Return list of function dicts for one kext."""
    starts = sorted(starts)
    # segment end containing the code (for the final function's true extent)
    def seg_end(va):
        best = va + 0x400
        for seg, vmaddr, vmsize, fo, fsz in K.segments:
            if vmaddr <= va < vmaddr + vmsize:
                return vmaddr + vmsize
        return best

    fns = []
    for i, st in enumerate(starts):
        end = starts[i + 1] if i + 1 < len(starts) else seg_end(st)
        if end <= st:
            continue
        for s, e in _subdivide(data, K, st, end):
            off = K.va_to_off(s)
            if off is None:
                continue
            body = data[off:off + (e - s)]
            ins = list(disasm_all(MD, body, s))
            if not ins:
                continue
            # mnemonic multiset signature
            hist = collections.Counter(x.mnemonic for x in ins)
            sig = tuple(sorted(hist.items()))
            # register-preserving normal form: immediates blanked, regs kept
            nrm = tuple(FBD.norm(x) for x in ins)
            fns.append({"va": s, "end": e, "ins": ins, "sig": sig, "nrm": nrm})
    return fns


def pair_functions(fa, fb):
    """Pair A<->B functions. Returns (pairs, new_b)."""
    b_by_sig = collections.defaultdict(list)
    for j, f in enumerate(fb):
        b_by_sig[f["sig"]].append(j)
    used_b = [False] * len(fb)
    pairs = []
    la = []
    for i, f in enumerate(fa):
        lst = b_by_sig.get(f["sig"], ())
        j = None
        for c in lst:
            if not used_b[c]:
                j = c
                break
        if j is not None:
            used_b[j] = True
            pairs.append((i, j))
        else:
            la.append(i)
    lb = [j for j in range(len(fb)) if not used_b[j]]

    # Re-pair the remainder by register-preserving content Jaccard.
    # inverted index: normal-form instruction -> A indices (only in remainder)
    a_index = collections.defaultdict(list)
    for i in la:
        for s in set(fa[i]["nrm"]):
            a_index[s].append(i)
    free = set(la)
    new_b = []
    for j in lb:
        scores = collections.Counter()
        for s in set(fb[j]["nrm"]):
            for i in a_index.get(s, ()):
                scores[i] += 1
        if not scores:
            new_b.append(j)
            continue
        nbj = len(set(fb[j]["nrm"]))
        best = None
        bestsc = 0.0
        for i, ov in scores.items():
            if i not in free:
                continue
            jac = ov / (nbj + len(set(fa[i]["nrm"])) - ov)
            # prefer higher Jaccard, then closer VA
            key = (jac, -abs(fa[i]["va"] - fb[j]["va"]))
            if best is None or key > bestsc:
                best, bestsc = i, key
        if best is not None and bestsc[0] >= 0.30 and best in free:
            free.discard(best)
            pairs.append((best, j))
        else:
            new_b.append(j)
    return pairs, new_b, sorted(free)


def scan_pair(fa_f, fb_f, lookahead=5):
    """Return (idx_hits, guard_hits, matchfrac) for one paired, changed function.

    matchfrac = matched / max(nA,nB): a low value means the two functions are not
    really the same function (a Jaccard fallback mispair), so any 'insertion' is
    noise, not a code change.
    """
    ops = FBD.align(fa_f["ins"], fb_f["ins"], band=800)
    hunks = []
    cur = []
    nmatch = 0
    for mv, i, j in ops:
        if mv == "I":
            cur.append(j)
        else:
            if mv in ("M", "S"):
                nmatch += 1
            if cur:
                hunks.append(cur)
                cur = []
    if cur:
        hunks.append(cur)
    matchfrac = nmatch / max(1, max(len(fa_f["ins"]), len(fb_f["ins"])))
    ins_set = set()
    for h in hunks:
        ins_set.update(h)
    ins = fb_f["ins"]
    idx = []
    gs = []
    for h in hunks:
        blk = ins[h[0]:h[-1] + 1]
        for x in blk:
            t = f"{x.mnemonic} {x.op_str}"
            if FBD.IDXSTORE.match(t):
                idx.append((x.address, t))
        gpos = [k for k, x in enumerate(blk) if FBD.GUARD.match(x.mnemonic)]
        spos = [k for k, x in enumerate(blk)
                if FBD.IDXSTORE.match(f"{x.mnemonic} {x.op_str}")]
        for gk in gpos:
            # guard inside the inserted hunk; look ahead in the FULL B stream
            abs_g = h[0] + gk
            for si in range(abs_g + 1, min(len(ins), abs_g + 1 + lookahead)):
                t = f"{ins[si].mnemonic} {ins[si].op_str}"
                if FBD.IDXSTORE.match(t):
                    gs.append((ins[abs_g].address,
                               f"{ins[abs_g].mnemonic} {ins[abs_g].op_str}",
                               f"{ins[si].mnemonic} {ins[si].op_str}",
                               si in ins_set))
                    break
    return idx, gs, hunks, matchfrac


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--kext", default=None, help="substring filter")
    ap.add_argument("--json", default=None)
    ap.add_argument("--txt", default=None)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)
    if kcimage is not None:
        kcimage.guard_pair(A_PATH, B_PATH)

    t0 = time.time()
    da = open(A_PATH, "rb").read()
    db = open(B_PATH, "rb").read()
    names = set(nm for _, _, nm in KF.fileset_entries(da)) & \
        set(nm for _, _, nm in KF.fileset_entries(db))
    names.discard("com.apple.kernel")          # closed by §142/§152
    if args.kext:
        names = {n for n in names if args.kext in n}
    names = sorted(names)
    print(f"kexts to scan: {len(names)} (excl. com.apple.kernel)", flush=True)

    KA = kext_objs(da, names)
    KB = kext_objs(db, names)

    report = {}
    hits = []          # ranked: (n_idx, kext, a_va, b_va, idx, gs)
    new_hits = []
    tot_funcs = 0
    for n_i, nm in enumerate(names, 1):
        ts = time.time()
        try:
            _n, _tb, sa = FS.decode(da, nm)
            _n2, _tb2, sb = FS.decode(db, nm)
        except (SystemExit, Exception):
            if not args.quiet:
                print(f"  [{n_i}/{len(names)}] {nm}: no function starts; skip")
            continue
        fs_a = build_funcs(da, KA[nm], sa)
        fs_b = build_funcs(db, KB[nm], sb)
        tot_funcs += len(fs_a) + len(fs_b)
        pairs, new_b, unpaired_a = pair_functions(fs_a, fs_b)
        rec = {"nA": len(fs_a), "nB": len(fs_b),
               "pairs": len(pairs), "newB": len(new_b), "unpairedA": len(unpaired_a)}

        for i, j in pairs:
            a, b = fs_a[i], fs_b[j]
            if a["nrm"] == b["nrm"]:
                continue
            idx, gs, hunks, mf = scan_pair(a, b)
            if mf < 0.5:
                continue                       # mispair, not a real delta
            if idx or gs:
                hits.append({"kext": nm, "a_va": a["va"], "b_va": b["va"],
                             "nA": len(a["ins"]), "nB": len(b["ins"]),
                             "mf": round(mf, 3),
                             "idx": [[ad, t] for ad, t in idx],
                             "gs": [list(g) for g in gs]})
        for j in new_b:
            b = fs_b[j]
            idx = [(x.address, f"{x.mnemonic} {x.op_str}")
                   for x in b["ins"]
                   if FBD.IDXSTORE.match(f"{x.mnemonic} {x.op_str}")]
            if idx:
                new_hits.append({"kext": nm, "b_va": b["va"],
                                 "nB": len(b["ins"]), "idx": [[ad, t] for ad, t in idx]})
        report[nm] = rec
        if not args.quiet:
            nh = sum(1 for h in hits if h["kext"] == nm)
            print(f"  [{n_i:3d}/{len(names)}] {nm:64s} "
                  f"fA={rec['nA']:5d} fB={rec['nB']:5d} pairs={rec['pairs']:5d} "
                  f"newB={rec['newB']:3d} hits={nh:2d} ({time.time()-ts:.1f}s)",
                  flush=True)

    hits.sort(key=lambda h: (-len(h["idx"]), -len(h["gs"])))
    new_hits.sort(key=lambda h: -len(h["idx"]))

    lines = []
    lines.append(f"PER-KEXT A(24A446)->B(24B119) INDEXED-STORE DELTA")
    lines.append(f"kexts scanned: {len(report)}  funcs(A+B): {tot_funcs}  "
                 f"elapsed {time.time()-t0:.0f}s")
    lines.append(f"paired-changed functions with an INSERTED indexed store/guard: {len(hits)}")
    lines.append(f"new-in-B functions containing an indexed store: {len(new_hits)}")
    lines.append("")
    lines.append("=== PAIRED-CHANGED: inserted indexed stores (write-primitive shape) ===")
    for h in hits:
        lines.append("")
        lines.append(f"{h['kext']}  A {h['a_va']:#x} -> B {h['b_va']:#x}  "
                     f"(nA={h['nA']} nB={h['nB']} matchfrac={h['mf']})")
        for ad, t in h["idx"]:
            lines.append(f"    *** INDEXED STORE  B {ad:#x}: {t}")
        for g in h["gs"]:
            ad, gg, ss = g[0], g[1], g[2]
            inh = g[3] if len(g) > 3 else "?"
            lines.append(f"    guard->store  B {ad:#x}: {gg}  ->  {ss}"
                         f"   (store_in_hunk={inh})")
    lines.append("")
    lines.append("=== NEW-IN-B functions containing an indexed store ===")
    for h in new_hits:
        lines.append(f"  {h['kext']}  B {h['b_va']:#x} (nB={h['nB']})")
        for ad, t in h["idx"][:6]:
            lines.append(f"      {ad:#x}: {t}")

    txt = "\n".join(lines)
    print("\n" + txt)
    if args.txt:
        open(args.txt, "w").write(txt + "\n")
        print(f"\n[written {args.txt}]")
    if args.json:
        json.dump({"report": report, "hits": hits, "new_hits": new_hits},
                  open(args.json, "w"))
        print(f"[written {args.json}]")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
