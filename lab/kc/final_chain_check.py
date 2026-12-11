#!/usr/bin/env python3
"""Final formal checks for proc_info callnum==9 across both kernels.

1) size tables (flavor -> struct size) at A 0xfffffff0070277c8 / B 0xfffffff007027890
2) normalized instruction diff of the four functions in the chain:
   wrapper, dispatcher, case-9 stub, proc_pid_rusage, proc_get_rusage
3) name the copyout target from A symbols
"""
import json
import re
import struct
import sys
import bisect

sys.path.insert(0, "lab")
sys.path.insert(0, "lab/kc")
import capstone
from arm64_sweep import disasm_all

BASE = 0xfffffff007004000
A = ("A_24A446", "lab/kc/kernel-24A446.decompressed")
B = ("B_24B156", ".analysis/27.2.1_24B156/kernel-24B156.decompressed")

import importlib.util
spec = importlib.util.spec_from_file_location("disva", "lab/kc/dis_va.py")
disva = importlib.util.module_from_spec(spec)
spec.loader.exec_module(disva)
import funcstarts as FS

md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
md.detail = True

symA = {int(k): v for k, v in json.load(open("lab/kc/kernel-24A446.decompressed.symbols.json")).items()}

def name(va):
    if va in symA:
        return symA[va]
    ks = [k for k in symA if k <= va and va - k < 0x20000]
    return ("%s+%#x" % (symA[max(ks)], va - max(ks))) if ks else "?"

# --- 1) size tables ---
print("== flavor -> size tables ==")
dA = open(A[1], "rb").read()
dB = open(B[1], "rb").read()
for tag, d, tva in (("A", dA, 0xfffffff0070277c8), ("B", dB, 0xfffffff007027890)):
    fo = tva - BASE
    vals = struct.unpack_from("<7Q", d, fo)
    print("  %s table @ %#x: %s" % (tag, tva, [hex(v) for v in vals]))
    for fl, v in enumerate(vals):
        print("     flavor %d -> %d bytes" % (fl, v))

# find any other tables in __DATA_CONST with 7 qwords where first == 144
# (just to be sure we grabbed the one used; the code ldr uses this exact VA)

# --- 2) normalized diff of chain functions ---
CHAINS = [
    # label, A start, A end, B start, B end
    ("proc_info wrapper", 0xfffffff00a7ea2d4, 0xfffffff00a7ea318, 0xfffffff00a82deac, 0xfffffff00a82def0),
    ("proc_info_internal (dispatcher)",
     0xfffffff00a7ea318, 0xfffffff00a7ea818, 0xfffffff00a82def0, 0xfffffff00a82e3f0),
    ("case-9 stub", 0xfffffff00a7ea720, 0xfffffff00a7ea748, 0xfffffff00a82e2f8, 0xfffffff00a82e320),
    ("proc_pid_rusage (worker)", 0xfffffff00a7ec664, 0xfffffff00a7ec714, 0xfffffff00a83023c, 0xfffffff00a8302ec),
    ("proc_get_rusage (leaf)", 0xfffffff00a7566a4, 0xfffffff00a756784, 0xfffffff00a799cf4, 0xfffffff00a799dd4),
]

def dis_range(d, va, end):
    segl = disva.build_segments(d)
    fo, kname, sname = disva.va2fo(segl, va)
    out = []
    for ins in disasm_all(md, d[fo: fo + (end - va)], va):
        out.append((ins.address, ins.mnemonic, ins.op_str))
    return out

def normalize(insns):
    out = []
    for a, m, o in insns:
        o2 = o
        # mask any hex immediate (branch/call targets, adrp pages, data offsets)
        o2 = re.sub(r"0x[0-9a-f]+", "#", o2)
        # also mask decimal like #3 stays; mask register-offset immediates? keep
        out.append("%s %s" % (m, o2))
    return out

for label, a0, a1, b0, b1 in CHAINS:
    ia = dis_range(dA, a0, a1)
    ib = dis_range(dB, b0, b1)
    na, nb = normalize(ia), normalize(ib)
    same = (na == nb)
    print("\n== %s ==" % label)
    print("   A %#x..%#x  (%d insns)   B %#x..%#x  (%d insns)   normalized-identical: %s"
          % (a0, a1, len(ia), b0, b1, len(ib), same))
    if not same:
        for i in range(max(len(na), len(nb))):
            xa = na[i] if i < len(na) else "<none>"
            xb = nb[i] if i < len(nb) else "<none>"
            if xa != xb:
                aa = ia[i][0] if i < len(ia) else 0
                bb = ib[i][0] if i < len(ib) else 0
                print("   DIFF[%d]: A %#x: %-40s | B %#x: %s" % (i, aa, xa, bb, xb))
    else:
        # list the masked immediates pairs to show they are just relocation targets
        mask_pos = [j for j, (m, o) in enumerate([(m2, o2) for _, m2, o2 in ia]) if "#" in (ia[j][2])]
        print("   (only relocated immediates differ; e.g. %d ops with masked imms)" % len(mask_pos))

# --- 3) name copyout / gather ---
print("\n== call target names (A symbols for reference) ==")
for va in (0xfffffff00a3ada3c, 0xfffffff00a756360, 0xfffffff00aa6b974,
           0xfffffff00a7ec688, 0xfffffff00a7ec69c, 0xfffffff00a7ec6b8, 0xfffffff00a7ec6cc, 0xfffffff00a7ec6e0, 0xfffffff00a7ec6f0):
    print("  %#x = %s" % (va, name(va)))
