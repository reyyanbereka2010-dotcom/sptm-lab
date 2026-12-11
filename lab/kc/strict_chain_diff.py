#!/usr/bin/env python3
"""Strict final diff: mask ONLY PC-relative-immediate operands; verify function bounds."""
import json
import re
import sys
import bisect

sys.path.insert(0, "lab")
sys.path.insert(0, "lab/kc")
import capstone
from arm64_sweep import disasm_all

A_PATH = "lab/kc/kernel-24A446.decompressed"
B_PATH = ".analysis/27.2.1_24B156/kernel-24B156.decompressed"
dA = open(A_PATH, "rb").read()
dB = open(B_PATH, "rb").read()

import importlib.util
spec = importlib.util.spec_from_file_location("disva", "lab/kc/dis_va.py")
disva = importlib.util.module_from_spec(spec)
spec.loader.exec_module(disva)
import funcstarts as FS

md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
md.detail = True

def func_bounds(d, va):
    _, _, starts = FS.decode(d, "com.apple.kernel")
    starts = sorted(starts)
    assert va in set(starts), "not a function start: %#x" % va
    i = bisect.bisect_left(starts, va)
    return starts[i + 1]

def dis_fn(d, va):
    end = func_bounds(d, va)
    segl = disva.build_segments(d)
    fo, _, _ = disva.va2fo(segl, va)
    insns = list(disasm_all(md, d[fo: fo + (end - va)], va))
    return end, insns

PCREL = {"b", "bl", "adr", "adrp", "cbz", "cbnz", "tbz", "tbnz"}

def norm_line(ins):
    m, o = ins.mnemonic, ins.op_str
    if m in PCREL or (m.startswith("b.") and "." in m):
        o = re.sub(r"0x[0-9a-f]+", "T", o)
    return "%s %s" % (m, o)

CHAINS = [
    ("proc_info wrapper", 0xfffffff00a7ea2d4, 0xfffffff00a82deac),
    ("proc_info_internal (dispatcher + all case stubs)",
     0xfffffff00a7ea318, 0xfffffff00a82def0),
    ("case-9 stub", 0xfffffff00a7ea720, 0xfffffff00a82e2f8),
    ("proc_pid_rusage (worker)", 0xfffffff00a7ec664, 0xfffffff00a83023c),
    ("proc_get_rusage (leaf)", 0xfffffff00a7566a4, 0xfffffff00a799cf4),
]

for label, vaA, vaB in CHAINS:
    endA, ia = dis_fn(dA, vaA)
    endB, ib = dis_fn(dB, vaB)
    na = [norm_line(x) for x in ia]
    nb = [norm_line(x) for x in ib]
    print("== %s ==" % label)
    print("   A %#x..%#x (%d insns)  B %#x..%#x (%d insns)" % (vaA, endA, len(ia), vaB, endB, len(ib)))
    print("   strict-normalized identical: %s" % (na == nb))
    if na != nb:
        n = max(len(na), len(nb))
        diffs = 0
        for i in range(n):
            xa = na[i] if i < len(na) else "<none>"
            xb = nb[i] if i < len(nb) else "<none>"
            if xa != xb:
                diffs += 1
                if diffs <= 30:
                    aa = ia[i].address if i < len(ia) else 0
                    bb = ib[i].address if i < len(ib) else 0
                    print("   DIFF[%d] A %#x: %-42s | B %#x: %s" % (i, aa, xa, bb, xb))
        print("   total diff lines: %d" % diffs)
    print()
