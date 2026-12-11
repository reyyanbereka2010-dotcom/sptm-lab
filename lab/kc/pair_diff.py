#!/usr/bin/env python3
"""Diff one matched function pair between two kernel builds, normalised.

Aim: given a VA in build A and its matched VA in build B (from cow_name_pairs.py),
disassemble both, normalise away PC-relative targets and immediates (which differ
for relink reasons and are not code changes), align the sequences, and print the
hunks where they genuinely differ -- so an ADDED CHECK shows up as an insert of a
cmp/tbz/tbnz/b.<cond> sequence rather than being buried in churn.

Usage: pair_diff.py <A.decompressed> <A_va> <B.decompressed> <B_va> [count]
"""
import difflib
import re
import struct
import sys

import capstone

KBASE = 0xfffffff007004000


def fo(va):
    return va - KBASE


def dis(data, va, count):
    md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
    md.detail = False
    code = data[fo(va): fo(va) + count * 4]
    return [(i.address, i.mnemonic, i.op_str) for i in md.disasm(code, va)]


def norm(mn, ops):
    """Mask immediates and comment out nothing; keep register structure."""
    o = ops
    o = re.sub(r"0x[0-9a-f]+", "#", o)
    o = re.sub(r"#-?\d+", "#", o)
    o = re.sub(r"\bnumeric_immediate\b", "#", o)
    return f"{mn} {o}".strip()


def main():
    pa, va_a, pb, va_b = sys.argv[1], int(sys.argv[2], 0), sys.argv[3], int(sys.argv[4], 0)
    count = int(sys.argv[5]) if len(sys.argv) > 5 else 2000
    da, db = open(pa, "rb").read(), open(pb, "rb").read()
    A = dis(da, va_a, count)
    B = dis(db, va_b, count)
    ka = [norm(m, o) for _, m, o in A]
    kb = [norm(m, o) for _, m, o in B]
    print(f"A {pa}@{va_a:#x}: {len(A)} insns disassembled")
    print(f"B {pb}@{va_b:#x}: {len(B)} insns disassembled\n")

    sm = difflib.SequenceMatcher(None, ka, kb, autojunk=False)
    print(f"similarity on normalised mnemonics: {sm.ratio():.4f}\n")
    hunks = 0
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        hunks += 1
        print(f"── {tag}  A[{i1}:{i2}]  B[{j1}:{j2}] ──")
        for k in range(i1, min(i2, i1 + 40)):
            print(f"   A {A[k][0]:#018x}: {A[k][1]:8s} {A[k][2]}")
        for k in range(j1, min(j2, j1 + 40)):
            print(f"   B {B[k][0]:#018x}: {B[k][1]:8s} {B[k][2]}")
        if hunks >= 12:
            print("   ... (more hunks truncated)")
            break
    if hunks == 0:
        print("no differences in the disassembled window")


if __name__ == "__main__":
    main()
