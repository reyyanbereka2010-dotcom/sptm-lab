#!/usr/bin/env python3
"""Shape-level diff + global similarity search for stripped-kernel function pairs.

Two problems this solves:

1. `fn_norm_diff` / `cow_region_align diff` keep register names and far-away
   literals, so a rebuilt function reports dozens of false REPLACE hunks from
   relocation and register allocation churn. `shape()` masks every register
   name to `R` and every immediate/address to `#`, leaving only
   mnemonic+operand-structure. A `maskdiff` hunk is therefore a real structural
   change; the raw instructions are printed alongside for quoting.

2. "Is function X (in build B) present elsewhere in build A?" cannot be answered
   by mnemonic-multiset equality (any 1-instruction difference breaks the key).
   `find` scans all functions of A within a size band and ranks by masked
   sequence similarity.

3. `kdk` compares a stripped-kernel target with named functions of a macOS KDK
   arm64e kernel (symbol list + Mach-O), so anonymous iOS functions can be
   matched to KDK names by structure.

Usage:
  cow_maskdiff.py diff  A_kc A_va B_kc B_va [--max N]
  cow_maskdiff.py find  A_kc B_kc B_va[,B_va...] [--band 0.35] [--top 8]
  cow_maskdiff.py kdk   B_kc B_va kdk_binary kdk_syms.txt [--pref vm_fault,vm_object,vm_page,vm_map] [--top 6]
"""
import argparse
import bisect
import collections
import difflib
import os
import re
import struct
import sys

import capstone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

import funcstarts  # noqa: E402
from arm64_sweep import disasm_all  # noqa: E402

U32 = lambda b, o: struct.unpack_from("<I", b, o)[0]
U64 = lambda b, o: struct.unpack_from("<Q", b, o)[0]
MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = False

REG_RE = re.compile(r"\b(x\d+|w\d+|sp|wsp|lr|xzr|wzr|x29|x30)\b")
IMM_RE = re.compile(r"#-?(0x[0-9a-f]+|\d+)")


def shape(ins):
    ops = ins.op_str.lower()
    ops = REG_RE.sub("R", ops)
    ops = IMM_RE.sub("#", ops)
    return f"{ins.mnemonic} {ops}".strip()


def masked(ins):
    ops = re.sub(r"#?-?0x[0-9a-f]+", "#@", ins.op_str)
    ops = re.sub(r"#-?\d+", "#@", ops)
    return f"{ins.mnemonic} {ops}".strip()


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


def load_kernel(path):
    data = open(path, "rb").read()
    _, base, starts = funcstarts.decode(data, "com.apple.kernel")
    starts = sorted(starts)
    koff = fileset_entry(data, "com.apple.kernel")
    vm, vsz, fo, fsz = next(s[1:] for s in segments(data, koff)
                            if s[0] == "__TEXT_EXEC")
    return data, starts, vm, fo, fsz


def load_fn(kern, va):
    data, starts, vm, fo, fsz = kern
    i = bisect.bisect_right(starts, va) - 1
    if i < 0 or starts[i] != va:
        raise SystemExit(f"{va:#x} not a function start (containing "
                         f"{starts[i]:#x})")
    end = starts[i + 1] if i + 1 < len(starts) else starts[i] + 0x400
    insns = list(disasm_all(MD, data[fo + va - vm: fo + min(end, vm + fsz) - vm], va))
    return insns, end


def cmd_diff(args):
    A = load_kernel(args.a)
    B = load_kernel(args.b)
    fa, a_end = load_fn(A, args.a_va)
    fb, b_end = load_fn(B, args.b_va)
    print(f"A {args.a_va:#x}..{a_end:#x} ({len(fa)} insns)")
    print(f"B {args.b_va:#x}..{b_end:#x} ({len(fb)} insns)")
    sa = [shape(i) for i in fa]
    sb = [shape(i) for i in fb]
    sm = difflib.SequenceMatcher(None, sa, sb, autojunk=False)
    print(f"shape similarity={sm.ratio():.4f}")
    n = 0
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        print(f"\n  {tag}  A[{i1}:{i2}] B[{j1}:{j2}]")
        for k in range(i1, i2):
            print(f"    - A+0x{fa[k].address - args.a_va:04x}  {fa[k].mnemonic} {fa[k].op_str}")
        for k in range(j1, j2):
            print(f"    + B+0x{fb[k].address - args.b_va:04x}  {fb[k].mnemonic} {fb[k].op_str}")
        n += 1
        if args.max and n >= args.max:
            print("  ... truncated")
            break
    return 0


def cmd_find(args):
    A = load_kernel(args.a)
    B = load_kernel(args.b)
    targets = [int(x, 0) for x in args.targets.split(",")]
    for tva in targets:
        tins, tend = load_fn(B, tva)
        tgt = [masked(i) for i in tins]
        tshp = [shape(i) for i in tins]
        n = len(tins)
        lo, hi = int(n * (1 - args.band)), int(n * (1 + args.band)) + 4
        scored = []
        for st in A[1]:
            i = bisect.bisect_left(A[1], st)
            end = A[1][i + 1] if i + 1 < len(A[1]) else st + 0x400
            c = (end - st) // 4
            if not (lo <= c <= hi):
                continue
            ins = list(disasm_all(MD, A[0][A[3] + st - A[2]: A[3] + min(end, A[2] + A[4]) - A[2]], st))
            if not ins:
                continue
            r = difflib.SequenceMatcher(None, tgt, [masked(j) for j in ins],
                                        autojunk=False).ratio()
            scored.append((r, st, c))
        scored.sort(reverse=True)
        print(f"\n== target B {tva:#x} ({n} insns): top matches in A")
        for r, st, c in scored[:args.top]:
            print(f"   A {st:#x} ({c} insns)  masked-ratio={r:.4f}")
    return 0


def load_kdk(binary, syms_path):
    data = open(binary, "rb").read()
    segs = []
    off = 32
    for _ in range(U32(data, 16)):
        cmd, size = U32(data, off), U32(data, off + 4)
        if cmd == 0x19:
            nm = data[off + 8:off + 24].split(b"\0")[0].decode()
            segs.append((nm, U64(data, off + 24), U64(data, off + 32),
                         U64(data, off + 40), U64(data, off + 48)))
        off += size
    syms = []
    for line in open(syms_path):
        p = line.split()
        if len(p) >= 3:
            try:
                a = int(p[0], 16)
            except ValueError:
                continue
            syms.append((a, p[1], p[2]))
    syms.sort()
    return data, segs, syms


def kdk_fn(data, segs, syms, va):
    i = bisect.bisect_right([s[0] for s in syms], va) - 1
    if i < 0:
        return None, None, None
    st = syms[i][0]
    end = syms[i + 1][0] if i + 1 < len(syms) else st + 0x400
    for nm, vmaddr, vsize, fo, fsz in segs:
        if vmaddr <= st < vmaddr + vsize:
            foff = fo + st - vmaddr
            break
    else:
        return None, None, None
    insns = list(disasm_all(MD, data[foff:foff + (end - st)], st))
    return insns, st, syms[i][2]


def cmd_kdk(args):
    B = load_kernel(args.b)
    tins, tend = load_fn(B, args.b_va)
    tgt = [masked(i) for i in tins]
    n = len(tins)
    data, segs, syms = load_kdk(args.binary, args.syms)
    prefs = args.pref.split(",")
    lo, hi = int(n * 0.5), int(n * 1.8) + 4
    scored = []
    for i, (a, t, nm) in enumerate(syms):
        base_nm = nm.lstrip("_")
        if not any(base_nm.startswith(p) for p in prefs):
            continue
        end = syms[i + 1][0] if i + 1 < len(syms) else a + 0x400
        c = (end - a) // 4
        if not (lo <= c <= hi):
            continue
        insns, st, name = kdk_fn(data, segs, syms, a)
        if not insns:
            continue
        r = difflib.SequenceMatcher(None, tgt, [masked(j) for j in insns],
                                    autojunk=False).ratio()
        scored.append((r, a, c, name))
    scored.sort(reverse=True)
    print(f"== target B {args.b_va:#x} ({n} insns): top KDK {args.pref} matches")
    for r, a, c, name in scored[:args.top]:
        print(f"   {name} @ {a:#x} ({c} insns)  masked-ratio={r:.4f}")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="mode", required=True)

    pd = sub.add_parser("diff")
    pd.add_argument("a"); pd.add_argument("a_va", type=lambda x: int(x, 0))
    pd.add_argument("b"); pd.add_argument("b_va", type=lambda x: int(x, 0))
    pd.add_argument("--max", type=int, default=60)

    pf = sub.add_parser("find")
    pf.add_argument("a"); pf.add_argument("b")
    pf.add_argument("targets")
    pf.add_argument("--band", type=float, default=0.35)
    pf.add_argument("--top", type=int, default=8)

    pk = sub.add_parser("kdk")
    pk.add_argument("b"); pk.add_argument("b_va", type=lambda x: int(x, 0))
    pk.add_argument("binary"); pk.add_argument("syms")
    pk.add_argument("--pref", default="vm_fault,vm_object,vm_page,vm_map,memory_object")
    pk.add_argument("--top", type=int, default=6)

    args = ap.parse_args()
    if args.mode == "diff":
        return cmd_diff(args)
    if args.mode == "find":
        return cmd_find(args)
    if args.mode == "kdk":
        return cmd_kdk(args)


if __name__ == "__main__":
    sys.exit(main())
