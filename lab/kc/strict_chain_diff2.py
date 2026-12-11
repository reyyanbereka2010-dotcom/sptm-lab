#!/usr/bin/env python3
"""Strict diff (PCREL-masked) for case-9 stub, worker, leaf; diff->case mapping for dispatcher."""
import json
import re
import sys
import bisect

sys.path.insert(0, "lab")
sys.path.insert(0, "lab/kc")
import capstone
from arm64_sweep import disasm_all

dA = open("lab/kc/kernel-24A446.decompressed", "rb").read()
dB = open(".analysis/27.2.1_24B156/kernel-24B156.decompressed", "rb").read()

import importlib.util
spec = importlib.util.spec_from_file_location("disva", "lab/kc/dis_va.py")
disva = importlib.util.module_from_spec(spec)
spec.loader.exec_module(disva)
import funcstarts as FS

md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
md.detail = True

def dis_range(d, va, end):
    segl = disva.build_segments(d)
    fo, _, _ = disva.va2fo(segl, va)
    return list(disasm_all(md, d[fo: fo + (end - va)], va))

PCREL = {"b", "bl", "adr", "adrp", "cbz", "cbnz", "tbz", "tbnz"}
def norm_line(ins):
    m, o = ins.mnemonic, ins.op_str
    if m in PCREL or m.startswith("b."):
        o = re.sub(r"0x[0-9a-f]+", "T", o)
    return "%s %s" % (m, o)

# explicit ranges
CASES = [
    ("case-9 stub", 0xfffffff00a7ea720, 0xfffffff00a7ea748, 0xfffffff00a82e2f8, 0xfffffff00a82e320),
    ("proc_pid_rusage (worker)", 0xfffffff00a7ec664, 0xfffffff00a7ec714, 0xfffffff00a83023c, 0xfffffff00a8302ec),
    ("proc_get_rusage (leaf)", 0xfffffff00a7566a4, 0xfffffff00a756784, 0xfffffff00a799cf4, 0xfffffff00a799dd4),
]
for label, a0, a1, b0, b1 in CASES:
    ia = dis_range(dA, a0, a1)
    ib = dis_range(dB, b0, b1)
    na = [norm_line(x) for x in ia]
    nb = [norm_line(x) for x in ib]
    print("== %s == strict-identical: %s  (%d/%d insns)" % (label, na == nb, len(ia), len(ib)))
    if na != nb:
        for i in range(max(len(na), len(nb))):
            xa = na[i] if i < len(na) else "<none>"
            xb = nb[i] if i < len(nb) else "<none>"
            if xa != xb:
                aa = ia[i].address if i < len(ia) else 0
                bb = ib[i].address if i < len(ib) else 0
                print("   DIFF[%d] A %#x: %-44s | B %#x: %s" % (i, aa, xa, bb, xb))

# dispatcher diff -> which callnum case contains each diff address
print("\n== dispatcher strict-diff addresses vs case stubs (A) ==")
A_cases = {1: 0xfffffff00a7ea368, 2: 0xfffffff00a7ea4e8, 3: 0xfffffff00a7ea5ac, 4: 0xfffffff00a7ea584, 5: 0xfffffff00a7ea484, 6: 0xfffffff00a7ea524, 7: 0xfffffff00a7ea5e0, 8: 0xfffffff00a7ea604, 9: 0xfffffff00a7ea720, 10: 0xfffffff00a7ea6f0, 11: 0xfffffff00a7ea454, 12: 0xfffffff00a7ea558, 13: 0xfffffff00a7ea4b4, 14: 0xfffffff00a7ea7f8, 15: 0xfffffff00a7ea428, 16: 0xfffffff00a7ea630, 17: 0xfffffff00a7ea6a4, 18: 0xfffffff00a7ea7ac, 19: 0xfffffff00a7ea748, 20: 0xfffffff00a7ea398}
# build sorted case starts to attribute addresses (approx: nearest stub start <= addr)
stubs = sorted(A_cases.items(), key=lambda kv: kv[1])
def case_of(addr):
    best = None
    for cn, va in stubs:
        if va <= addr:
            best = cn
    return best

diffs_A = [(15, 0xfffffff00a7ea354, "add x17, x17, #0x848"),
           (41, 0xfffffff00a7ea3bc, "ldr x8, [x8, #0xf10]"),
           (47, 0xfffffff00a7ea3d4, "ldr x8, [x8, #0xcf0]"),
           (50, 0xfffffff00a7ea3e0, "add x1, x1, #0x9b0"),
           (208, 0xfffffff00a7ea658, "add x16, x16, #0xcc"),
           (213, 0xfffffff00a7ea66c, "add x16, x16, #0xbc"),
           (278, 0xfffffff00a7ea770, "ldr x8, [x8, #0xf10]"),
           (284, 0xfffffff00a7ea788, "ldr x8, [x8, #0xcf0]"),
           (287, 0xfffffff00a7ea794, "add x1, x1, #0x9b0")]
for i, va, txt in diffs_A:
    print("   DIFF[%d] @ %#x  in case-%s region: %s" % (i, va, case_of(va), txt))

print("\ncase-9 stub range: %#x-%#x ; any dispatcher diffs inside? %s"
      % (0xfffffff00a7ea720, 0xfffffff00a7ea748,
         any(0xfffffff00a7ea720 <= va < 0xfffffff00a7ea748 for _, va, _ in diffs_A)))

# check x7 usage inside dispatcher between dispatch and case stubs (A): which insns reference x7/w7
print("\n== A dispatcher: all instructions referencing x7/w7 ==")
ia = dis_range(dA, 0xfffffff00a7ea318, 0xfffffff00a7ea818)
for ins in ia:
    if re.search(r"\b[wx]7\b", ins.op_str):
        print("   %#x: %-8s %s   (case region %s)" % (ins.address, ins.mnemonic, ins.op_str, case_of(ins.address)))
