#!/usr/bin/env python3
"""Compare entry-336 mungers and copyout targets across builds; name symbols."""
import json
import re
import sys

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

md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
md.detail = True

# name lookup in A symbols
syms = {int(k): v for k, v in json.load(open("lab/kc/kernel-24A446.decompressed.symbols.json")).items()}
inv = {}
for va, nm in syms.items():
    inv.setdefault(nm, []).append(va)

for want in ("copyout", "copyoutstr", "__stack_chk_fail", "copyin", "proc_pid_rusage", "proc_get_rusage", "proc_info"):
    print("%-18s -> %s" % (want, [hex(v) for v in inv.get(want, [])]))

def norm(ins):
    m, o = ins.mnemonic, ins.op_str
    if m in ("b", "bl", "adr", "adrp", "cbz", "cbnz", "tbz", "tbnz") or m.startswith("b."):
        o = re.sub(r"0x[0-9a-f]+", "T", o)
    return "%s %s" % (m, o)

def dump(tag, d, va, n=14):
    segl = disva.build_segments(d)
    fo, _, _ = disva.va2fo(segl, va)
    out = []
    for ins in disasm_all(md, d[fo: fo + n * 4], va, count=n):
        out.append("%#018x:  %-8s %s" % (ins.address, ins.mnemonic, ins.op_str))
    print("[%s @ %#x]" % (tag, va))
    for l in out:
        print("   " + l)
    return out

print("\n=== entry-336 munger A vs B ===")
dump("A munger", dA, 0xfffffff00a3dde9c, 14)
print()
dump("B munger", dB, 0xfffffff00a41ecb0, 14)

print("\n=== munger normalized compare ===")
seglA = disva.build_segments(dA)
foA, _, _ = disva.va2fo(seglA, 0xfffffff00a3dde9c)
seglB = disva.build_segments(dB)
foB, _, _ = disva.va2fo(seglB, 0xfffffff00a41ecb0)
na = [norm(i) for i in disasm_all(md, dA[foA: foA + 0x100], 0xfffffff00a3dde9c)]
nb = [norm(i) for i in disasm_all(md, dB[foB: foB + 0x100], 0xfffffff00a41ecb0)]
print("first 64 insns identical:", na[:64] == nb[:64])

print("\n=== copyout target A 0xfffffff00a3ada3c vs B 0xfffffff00a3ee690 (first 24 insns) ===")
dump("A copyout?", dA, 0xfffffff00a3ada3c, 24)
print()
dump("B copyout?", dB, 0xfffffff00a3ee690, 24)
