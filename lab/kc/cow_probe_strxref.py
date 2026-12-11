#!/usr/bin/env python3
"""xref of a __cstring literal inside the A kernel + guard-pattern probe.
Text-parsing only (no capstone detail) so it works with MD.detail=False.
"""
import re
import sys
sys.path.insert(0, "lab/kc"); sys.path.insert(0, "lab")
from cow_region_align import load_window, fileset_entry, segments
from arm64_sweep import disasm_all
import capstone

A = "/path/to/sptm-resources/lab/kc/kernel-24A446.decompressed"
BASE = 0xFFFFFFF007004000
MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = False

data = open(A, "rb").read()
off = data.find(b"External objects are not implemented for CoW")
strva = BASE + off
print("string fileoff", hex(off), "VA", hex(strva))

koff = fileset_entry(data, "com.apple.kernel")
segl = segments(data, koff)
vm, vsz, fo, fsz = next(s[1:] for s in segl if s[0] == "__TEXT_EXEC")
code = data[fo:fo + fsz]

ADRP_RE = re.compile(r"^([xw]\d+), #(0x[0-9a-f]+)$")
ADD_RE = re.compile(r"^([xw]\d+), ([xw]\d+), #(0x[0-9a-f]+)$")

hits = []
window = []  # last up to 4 (addr, mnem, op_str)
for ins in disasm_all(MD, code, vm):
    window.append((ins.address, ins.mnemonic, ins.op_str))
    if len(window) > 4:
        window.pop(0)
    if ins.mnemonic == "add":
        m = ADD_RE.match(ins.op_str)
        if not m:
            continue
        dst, src, imm = m.group(1), m.group(2), int(m.group(3), 16)
        if dst != src:
            continue
        for (a2, mn2, ops2) in window[:-1]:
            if mn2 == "adrp":
                m2 = ADRP_RE.match(ops2)
                if m2 and m2.group(1) == src:
                    page = int(m2.group(2), 16)
                    if page + imm == strva:
                        hits.append(ins.address)
                    break

print("xref hits:", [hex(h) for h in hits])
for h in hits:
    print(f"\n=== context around {h:#x}:")
    f, _ = load_window(A, (h & ~0xFFF) - 0x3000, (h & ~0xFFF) + 0x1000)
    for fn in f:
        insns = fn["insns"]
        for k, i in enumerate(insns):
            if i.address == h:
                for j in range(max(0, k - 20), min(len(insns), k + 10)):
                    mark = ">>>" if j == k else "   "
                    print(f"  {mark} {insns[j].address:#x}: {insns[j].mnemonic:8s} {insns[j].op_str}")
                break

print("\n\n=== A vm_fault_enter: sites with 'ldrb ..., [xN, #0x29]':")
f, _ = load_window(A, 0xfffffff00a2f2c2c, 0xfffffff00a2f2c30)
insns = f[0]["insns"]
for k, i in enumerate(insns):
    if i.mnemonic == "ldrb" and "#0x29]" in i.op_str:
        print(f"\n  site {i.address:#x}:")
        for j in range(k, min(len(insns), k + 24)):
            print(f"     {insns[j].address:#x}: {insns[j].mnemonic:8s} {insns[j].op_str}")
