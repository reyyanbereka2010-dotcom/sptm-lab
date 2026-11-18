#!/usr/bin/env python3
"""Pair the 8 caps-table functions A446 <-> B119 by normalized-body similarity.

For each A site function, score every B site function with difflib on a
normalized mnemonic+operand stream (branch targets and absolute addresses
masked) and report the best match plus the similarity ratio. Establishes the
A/B correspondence independently of address order, so "patched vs not" can be
attributed to the same logical function.
"""
import sys, os, re, bisect, difflib
sys.path.insert(0, "/path/to/sptm-lab/lab/kc")
sys.path.insert(0, "/path/to/sptm-lab/lab")
import capstone
from kcfileset import load_kernel
from funcstarts import decode
from arm64_sweep import disasm_all

KEXT = "com.apple.iokit.IOHIDFamily"

A_SITES = [0x9a07178, 0x9a07504, 0x9a078ec, 0x9a07b50,
           0x9a0cc28, 0x9a0cd14, 0x9a14aa0, 0x9a14e98]
B_SITES = [0x9a43fe8, 0x9a44374, 0x9a4475c, 0x9a449d8,
           0x9a49ac8, 0x9a49bcc, 0x9a51970, 0x9a51d68]
BASE = 0xFFFFFFF000000000


def load(path):
    data, ks = load_kernel(path)
    for seg, sn, addr, sz, fo in ks[KEXT].sections:
        if seg == "__TEXT_EXEC" and sn == "__text":
            return addr, data[fo:fo + sz], decode(data, KEXT)[2]
    raise SystemExit("no text")


def body(path, va, limit=0x400):
    text_va, code, starts = load(path)
    md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
    off = va - text_va
    out = []
    for i in disasm_all(md, code[off:off + limit], va):
        s = f"{i.mnemonic} {i.op_str}"
        s = re.sub(r"0x[0-9a-f]{6,}", "ADDR", s)      # branch targets / abs
        s = re.sub(r"#0x[0-9a-f]+", "#IMM", s)
        s = re.sub(r"\[x(\d+), #IMM\]", r"[x\1, #IMM]", s)
        out.append(s)
    return out


a_body = {va: body("lab/kc/kernel-24A446.decompressed", BASE | va) for va in A_SITES}
b_body = {va: body("lab/kc/kernel-24B119.decompressed", BASE | va) for va in B_SITES}

print(f"{'A fn':>12} {'B fn':>12} {'ratio':>6}  {'A ins':>6} {'B ins':>6}")
for a in A_SITES:
    score = []
    for b in B_SITES:
        r = difflib.SequenceMatcher(None, a_body[a], b_body[b]).ratio()
        score.append((r, b))
    score.sort(reverse=True)
    r, b = score[0]
    print(f"0x{a:08x} 0x{b:08x} {r:6.3f}  {len(a_body[a]):6d} {len(b_body[b]):6d}"
          f"   (2nd {score[1][1]:#x} {score[1][0]:.3f})")
