#!/usr/bin/env python3
"""Focused A<->B function alignment over a VA window of the stripped core kernel.

Purpose: localise a changed function on the copy-on-write / VM-fault path
between two builds (24A446 vs 24B119) where BOTH kernels are stripped.

Method:
  * true function boundaries from LC_FUNCTION_STARTS (funcstarts.py);
  * whole-function disassembly with arm64_sweep.disasm_all (capstone 5.x
    Cs.disasm silently stops at the first undecodable word);
  * alignment across builds:
      - DP (LCS) on the mnemonic-multiset key of each function (order-preserving,
        relocation- and struct-offset-immune);
      - unmatched runs between anchors are paired greedily by masked-instruction
        sequence similarity (registers kept, all numeric immediates masked).
  * for each pair: ratio, mnemonic multiset delta (B minus A), branch-ish delta
    (cmp/tst/ccmp/cbz/tbz/b.* added in B) and call deltas -- the shape of a
    newly inserted check.

Modes:
  align A_kc A_lo A_hi B_kc B_lo B_hi [--json OUT] [--all]
      Pair the two windows; print pairs whose mnemonic key differs (real
      structure change) unless --all.
  diff A_kc A_va B_kc B_va [--max N]
      Full normalized instruction diff of one candidate pair, fn_norm_diff
      style (branch targets -> function-relative, adrp -> @delta, other
      immediates kept visible).
  list KC lo hi
      Dump function starts + insn counts in a window.
"""
import argparse
import collections
import difflib
import json
import os
import re
import struct
import sys

import capstone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))  # lab/ for arm64_sweep

import funcstarts  # noqa: E402
from arm64_sweep import disasm_all  # noqa: E402

U32 = lambda b, o: struct.unpack_from("<I", b, o)[0]
U64 = lambda b, o: struct.unpack_from("<Q", b, o)[0]
MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = False

BRANCHISH = ("cmp", "cmn", "tst", "ccmp", "ccmn", "cbz", "cbnz", "tbz", "tbnz")
BRANCHISH += tuple("b." + c for c in (
    "eq", "ne", "cs", "hs", "cc", "lo", "mi", "pl", "vs", "vc", "hi", "ls",
    "ge", "lt", "gt", "le", "al"))


def fileset_entry(data, name):
    off = 32
    for _ in range(U32(data, 16)):
        cmd, size = U32(data, off), U32(data, off + 4)
        if cmd == 0x80000035:
            nm = data[off + 32:off + 96].split(b"\0")[0].decode()
            if nm == name:
                return U64(data, off + 16)
        off += size


def segments(data, koff):
    o = koff + 32
    out = []
    for _ in range(U32(data, koff + 16)):
        cmd, size = U32(data, o), U32(data, o + 4)
        if cmd == 0x19:
            nm = data[o + 8:o + 24].split(b"\0")[0].decode()
            out.append((nm, U64(data, o + 24), U64(data, o + 32),
                        U64(data, o + 40), U64(data, o + 48)))
        o += size
    return out


def load_window(path, lo, hi):
    data = open(path, "rb").read()
    _, base, starts = funcstarts.decode(data, "com.apple.kernel")
    starts = sorted(starts)
    koff = fileset_entry(data, "com.apple.kernel")
    vm, vsz, fo, fsz = next(s[1:] for s in segments(data, koff)
                            if s[0] == "__TEXT_EXEC")
    text = data[fo:fo + fsz]
    funcs = []
    for i, st in enumerate(starts):
        if not (lo <= st < hi):
            continue
        end = starts[i + 1] if i + 1 < len(starts) else st + 0x400
        end = min(end, vm + fsz)
        insns = list(disasm_all(MD, text[st - vm:end - vm], st))
        funcs.append({"start": st, "end": end, "n": len(insns), "insns": insns})
    return funcs, vm


def masked(ins):
    ops = re.sub(r"#?-?0x[0-9a-f]+", "#@", ins.op_str)
    ops = re.sub(r"#-?\d+", "#@", ops)
    return f"{ins.mnemonic} {ops}".strip()


def mnem_key(insns):
    h = collections.Counter(i.mnemonic for i in insns)
    return ";".join("%s=%d" % (m, c) for m, c in sorted(h.items()))


def ratio(a, b):
    if not a or not b:
        return 0.0
    return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()


def lcs_anchors(ka, kb):
    """Return list of (i, j) anchor pairs with equal keys, order-preserving."""
    na, nb = len(ka), len(kb)
    dp = [[0] * (nb + 1) for _ in range(na + 1)]
    for i in range(na - 1, -1, -1):
        row, nrow = dp[i], dp[i + 1]
        for j in range(nb - 1, -1, -1):
            if ka[i] == kb[j]:
                row[j] = nrow[j + 1] + 1
            else:
                row[j] = max(nrow[j], row[j + 1])
    out = []
    i = j = 0
    while i < na and j < nb:
        if ka[i] == kb[j]:
            out.append((i, j))
            i += 1
            j += 1
        elif dp[i + 1][j] >= dp[i][j + 1]:
            i += 1
        else:
            j += 1
    return out


def align_window(A, B):
    ka = [mnem_key(f["insns"]) for f in A]
    kb = [mnem_key(f["insns"]) for f in B]
    anchors = lcs_anchors(ka, kb)
    pairs = []
    prev_i = prev_j = -1
    for (ai, bj) in anchors:
        pairs.extend(local_match(A, B, prev_i + 1, ai, prev_j + 1, bj))
        pairs.append((ai, bj))
        prev_i, prev_j = ai, bj
    pairs.extend(local_match(A, B, prev_i + 1, len(A), prev_j + 1, len(B)))
    return pairs


def local_match(A, B, a1, a2, b1, b2):
    """Greedy best-ratio matching for the unmatched run between anchors."""
    ma = list(range(a1, a2))
    mb = list(range(b1, b2))
    scored = []
    for ai in ma:
        sa = [masked(i) for i in A[ai]["insns"]]
        for bj in mb:
            sb = [masked(i) for i in B[bj]["insns"]]
            scored.append((ratio(sa, sb), ai, bj))
    scored.sort(reverse=True)
    used_a, used_b, out = set(), set(), []
    for r, ai, bj in scored:
        if ai in used_a or bj in used_b:
            continue
        # accept only plausible matches; leftovers are pure inserts/deletes
        if r >= 0.45 or (len(A[ai]["insns"]) <= 6 or len(B[bj]["insns"]) <= 6):
            used_a.add(ai)
            used_b.add(bj)
            out.append((ai, bj))
    return out


def mnem_delta(a_insns, b_insns):
    ca = collections.Counter(i.mnemonic for i in a_insns)
    cb = collections.Counter(i.mnemonic for i in b_insns)
    add = {m: cb[m] - ca.get(m, 0) for m in cb if cb[m] - ca.get(m, 0) > 0}
    return add


def cmd_align(args):
    A, _ = load_window(args.a, args.a_lo, args.a_hi)
    B, _ = load_window(args.b, args.b_lo, args.b_hi)
    print(f"window A: {len(A)} funcs   window B: {len(B)} funcs")
    pairs = align_window(A, B)
    rows = []
    used_a = {ai for ai, _ in pairs}
    used_b = {bj for _, bj in pairs}
    a_only = [{"start": A[i]["start"], "n": A[i]["n"]}
              for i in range(len(A)) if i not in used_a]
    b_only = [{"start": B[j]["start"], "n": B[j]["n"]}
              for j in range(len(B)) if j not in used_b]
    for ai, bj in pairs:
        a, b = A[ai], B[bj]
        ka, kb = mnem_key(a["insns"]), mnem_key(b["insns"])
        sa = [masked(i) for i in a["insns"]]
        sb = [masked(i) for i in b["insns"]]
        r = ratio(sa, sb)
        delta = mnem_delta(a["insns"], b["insns"])
        branchish = sum(n for m, n in delta.items() if m in BRANCHISH)
        row = {
            "a": a["start"], "a_end": a["end"], "a_n": a["n"],
            "b": b["start"], "b_end": b["end"], "b_n": b["n"],
            "key_same": ka == kb, "ratio": round(r, 4),
            "branchish": branchish,
            "delta": dict(sorted(delta.items(), key=lambda x: -x[1])),
        }
        rows.append(row)
    if args.json:
        json.dump({"pairs": rows, "a_only": a_only, "b_only": b_only},
                  open(args.json, "w"), indent=1)
        print(f"[written {args.json}]")
    print(f"\nA-only (deleted) funcs: {len(a_only)}")
    for r in a_only:
        print(f"   {r['start']:#x} ({r['n']})")
    print(f"\nB-only (inserted) funcs: {len(b_only)}")
    for r in b_only:
        print(f"   {r['start']:#x} ({r['n']})")
    changed = [r for r in rows if not r["key_same"] or (args.all and r["ratio"] < 1.0)]
    print(f"\nchanged pairs: {len(changed)} of {len(rows)}")
    for r in sorted(changed, key=lambda x: x["b"]):
        top = " ".join(f"{m}+{n}" for m, n in list(r["delta"].items())[:10])
        print(f"\nA {r['a']:#x} ({r['a_n']}) -> B {r['b']:#x} ({r['b_n']})"
              f"  ratio={r['ratio']}  branchish+{r['branchish']}")
        print(f"   added: {top[:170]}")
    return 0


def norm_insn(ins, start):
    mnem, ops = ins.mnemonic, ins.op_str
    if mnem in ("b", "bl", "cbz", "cbnz", "tbz", "tbnz") or mnem.startswith("b."):
        def repl(mo):
            t = int(mo.group(0), 16)
            d = t - start
            return f"@+0x{d:x}" if 0 <= d < 0x20000 else f"@{t:#x}"
        ops = re.sub(r"0x[0-9a-f]+", repl, ops)
    if mnem == "adrp":
        ops = re.sub(r"0x[0-9a-f]+",
                     lambda mo: f"@{int(mo.group(0), 16) - start:#x}", ops)
    return f"{mnem} {ops}".strip()


def load_fn(path, va):
    data = open(path, "rb").read()
    _, base, starts = funcstarts.decode(data, "com.apple.kernel")
    starts = sorted(starts)
    koff = fileset_entry(data, "com.apple.kernel")
    vm, vsz, fo, fsz = next(s[1:] for s in segments(data, koff)
                            if s[0] == "__TEXT_EXEC")
    text = data[fo:fo + fsz]
    import bisect
    i = bisect.bisect_right(starts, va) - 1
    if i < 0 or starts[i] != va:
        # not a function start; report the containing function
        st = starts[i] if i >= 0 else None
        raise SystemExit(f"{va:#x} is not a function start (containing: "
                         f"{st:#x} end {starts[i+1]:#x})" if st else "oob")
    end = starts[i + 1] if i + 1 < len(starts) else st + 0x400
    insns = list(disasm_all(MD, text[va - vm:min(end, vm + fsz) - vm], va))
    return insns, end


def cmd_diff(args):
    a, a_end = load_fn(args.a, args.a_va)
    b, b_end = load_fn(args.b, args.b_va)
    print(f"A {args.a_va:#x}..{a_end:#x} ({len(a)} insns)")
    print(f"B {args.b_va:#x}..{b_end:#x} ({len(b)} insns)")
    na = [norm_insn(i, args.a_va) for i in a]
    nb = [norm_insn(i, args.b_va) for i in b]
    sm = difflib.SequenceMatcher(None, na, nb, autojunk=False)
    print(f"similarity={sm.ratio():.4f}")
    shown = 0
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        print(f"\n  {tag.upper()}")
        for k in range(i1, i2):
            print(f"    - A+0x{a[k].address - args.a_va:04x}  {na[k]}")
        for k in range(j1, j2):
            print(f"    + B+0x{b[k].address - args.b_va:04x}  {nb[k]}")
        shown += 1
        if args.max and shown >= args.max:
            print("  ... (truncated)")
            break
    return 0


def cmd_list(args):
    funcs, vm = load_window(args.kc, args.lo, args.hi)
    for f in funcs:
        print(f"{f['start']:#x}  end {f['end']:#x}  {f['n']:5d} insns"
              f"  key_n={len(mnem_key(f['insns']))}")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="mode", required=True)

    pa = sub.add_parser("align")
    pa.add_argument("a"); pa.add_argument("a_lo", type=lambda x: int(x, 0))
    pa.add_argument("a_hi", type=lambda x: int(x, 0))
    pa.add_argument("b"); pa.add_argument("b_lo", type=lambda x: int(x, 0))
    pa.add_argument("b_hi", type=lambda x: int(x, 0))
    pa.add_argument("--json", default=None)
    pa.add_argument("--all", action="store_true")

    pd = sub.add_parser("diff")
    pd.add_argument("a"); pd.add_argument("a_va", type=lambda x: int(x, 0))
    pd.add_argument("b"); pd.add_argument("b_va", type=lambda x: int(x, 0))
    pd.add_argument("--max", type=int, default=40)

    pl = sub.add_parser("list")
    pl.add_argument("kc"); pl.add_argument("lo", type=lambda x: int(x, 0))
    pl.add_argument("hi", type=lambda x: int(x, 0))

    args = ap.parse_args()
    if args.mode == "align":
        return cmd_align(args)
    if args.mode == "diff":
        return cmd_diff(args)
    if args.mode == "list":
        return cmd_list(args)


if __name__ == "__main__":
    sys.exit(main())
