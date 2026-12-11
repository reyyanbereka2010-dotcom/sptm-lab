#!/usr/bin/env python3
"""Show a 24A446 function and its 24B119 twin side by side, aligned, so the
newly-added bound guard and the memory access it protects are visible.

Given a kext name and either an A-side VA or a B-side VA (from
kext_delta_scan.json), locate the containing function on both sides, canonicalise
instruction streams (absolute VAs folded to section+offset), and print a unified
diff with the A and B addresses annotated.

Usage:
  kext_pair_view.py --kext NAME --a 0x...        # A VA known
  kext_pair_view.py --kext NAME --b 0x...        # B VA known
  kext_pair_view.py --kext NAME --a 0x... --b 0x...   # both
"""
import argparse
import bisect
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import capstone  # noqa: E402
import kcfileset as KF  # noqa: E402
import funcstarts  # noqa: E402
from arm64_sweep import disasm_all  # noqa: E402

A_PATH = "lab/kc/kernel-24A446.decompressed"
B_PATH = "lab/kc/kernel-24B119.decompressed"

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
MD.detail = True


try:  # device-identity guard: prints the image id, refuses $KC_EXPECT
    import kcimage
except ImportError:  # a bare copy still runs, without the guard
    kcimage = None

def kext(data, name):
    for fo, vm, nm in KF.fileset_entries(data):
        if nm == name:
            return KF.Kext(data, fo, vm, nm)
    return None


def section_of(K, va):
    for seg, sect, a, s, fo in K.sections:
        if a <= va < a + s:
            return (seg, sect, a, s, fo)
    return None


def read(K, va, n):
    sec = section_of(K, va)
    if not sec:
        return None
    seg, sect, a, s, fo = sec
    o = fo + (va - a)
    end = min(o + n, fo + s)
    return K.data[o:end]


def func_bounds(K, va):
    """Function start (nearest LC_FUNCTION_STARTS <= va) and its end."""
    _, _, starts = funcstarts.decode(K.data, K.name)
    starts = sorted(set(starts))
    i = bisect.bisect_right(starts, va) - 1
    if i < 0:
        return None, None
    st = starts[i]
    en = starts[i + 1] if i + 1 < len(starts) else None
    return st, en


def fold(K, va):
    sec = section_of(K, va)
    if not sec:
        return None
    seg, sect, a, s, fo = sec
    return f"{sect}+{va - a:#x}"


def dis(K, va, end):
    st, _ = func_bounds(K, va)
    if st is None or st != va:
        # caller gave an interior VA; snap to its function start
        st, _ = func_bounds(K, va)
    if end is None:
        end = va + 0x4000
    # extend end to next function start after va
    _, _, starts = funcstarts.decode(K.data, K.name)
    starts = sorted(set(starts))
    j = bisect.bisect_right(starts, va)
    end = starts[j] if j < len(starts) else end
    body = read(K, st, end - st) or b""
    out = []
    for ins in disasm_all(MD, body, st):
        folded = []
        for o in ins.operands:
            if o.type == capstone.arm64.ARM64_OP_IMM:
                f = fold(K, o.imm)
                folded.append(f if f else f"{o.imm:#x}")
            else:
                folded.append(None)
        # reconstruct textual operands with folded imms where possible
        out.append(ins)
    return st, out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--kext", required=True)
    ap.add_argument("--a", default=None)
    ap.add_argument("--b", default=None)
    ap.add_argument("--ctx", type=int, default=6,
                    help="extra instructions of context around each diff hunk")
    args = ap.parse_args(argv)
    if kcimage is not None:
        kcimage.guard_pair(args.a or A_PATH, args.b or B_PATH)

    da = open(A_PATH, "rb").read()
    db = open(B_PATH, "rb").read()
    Ka = kext(da, args.kext)
    Kb = kext(db, args.kext)
    if Ka is None or Kb is None:
        print("kext not found"); return 1

    a_va = int(args.a, 16) if args.a else None
    b_va = int(args.b, 16) if args.b else None

    # snap each to its function start
    if a_va is not None:
        a_st, _ = func_bounds(Ka, a_va)
    else:
        a_st = None
    if b_va is not None:
        b_st, _ = func_bounds(Kb, b_va)
    else:
        b_st = None

    if a_st is None and b_st is None:
        print("no VA given"); return 1

    a_st2, insA = (dis(Ka, a_st, None) if a_st else (None, []))
    b_st2, insB = (dis(Kb, b_st, None) if b_st else (None, []))

    print(f"### {args.kext}")
    print(f"A fn {a_st2 and hex(a_st2)} ({len(insA)} insns)")
    print(f"B fn {b_st2 and hex(b_st2)} ({len(insB)} insns)")
    print()

    # canonical strings for diff
    def canon(K, ins):
        s = []
        for i in ins:
            ops = []
            for o in i.operands:
                if o.type == capstone.arm64.ARM64_OP_IMM:
                    f = fold(K, o.imm)
                    ops.append(f if f else f"{o.imm:#x}")
                elif o.type == capstone.arm64.ARM64_OP_REG:
                    ops.append(i.reg_name(o.reg))
                elif o.type == capstone.arm64.ARM64_OP_MEM:
                    b = i.reg_name(o.mem.base)
                    t = f"[{b}"
                    if o.mem.index:
                        t += f"+{i.reg_name(o.mem.index)}*{o.mem.scale}"
                    if o.mem.disp:
                        t += f"+{o.mem.disp:#x}"
                    ops.append(t + "]")
                else:
                    ops.append("?")
            s.append((f"{i.mnemonic} " + ", ".join(ops)).strip())
        return s

    cA = canon(Ka, insA)
    cB = canon(Kb, insB)

    import difflib
    sm = difflib.SequenceMatcher(None, cA, cB, autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            if i2 - i1 > 2 * args.ctx:
                # show head+tail of long equal run
                for k in range(i1, i1 + args.ctx):
                    print(f"  {insA[k].address:#018x}  {cA[k]}")
                print(f"        ... ({i2 - i1 - 2 * args.ctx} unchanged) ...")
                for k in range(i2 - args.ctx, i2):
                    print(f"  {insA[k].address:#018x}  {cA[k]}")
            else:
                for k in range(i1, i2):
                    print(f"  {insA[k].address:#018x}  {cA[k]}")
            continue
        lo = max(0, i1 - args.ctx)
        for k in range(lo, i1):
            print(f"  {insA[k].address:#018x}  {cA[k]}")
        for k in range(i1, i2):
            print(f"- {insA[k].address:#018x}  {cA[k]}")
        for k in range(j1, j2):
            print(f"+ {insB[k].address:#018x}  {cB[k]}")
        hi = min(len(cA), i2 + args.ctx)
        for k in range(i2, hi):
            print(f"  {insA[k].address:#018x}  {cA[k]}")
        print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
