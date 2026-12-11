#!/usr/bin/env python3
"""Dump the callnum==9 worker (proc_pid_rusage) in both kernels and compare.

A worker: 0xfffffff00a7ec664   B worker: 0xfffffff00a83023c
Dumps full function by funcstarts boundary; writes /tmp/worker_<tag>.txt
Also prints: call targets with A-symbol names, all compare/constant ops,
and a normalized diff of the two functions.
"""
import json
import struct
import sys
import bisect

sys.path.insert(0, "lab")
sys.path.insert(0, "lab/kc")
import capstone
from arm64_sweep import disasm_all

BASE = 0xfffffff007004000
KERNELS = [
    ("A_24A446", "lab/kc/kernel-24A446.decompressed", 0xfffffff00a7ec664),
    ("B_24B156", ".analysis/27.2.1_24B156/kernel-24B156.decompressed", 0xfffffff00a83023c),
]

import importlib.util
spec = importlib.util.spec_from_file_location("disva", "lab/kc/dis_va.py")
disva = importlib.util.module_from_spec(spec)
spec.loader.exec_module(disva)
import funcstarts as FS

md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
md.detail = True

symA = {}
try:
    symA = json.load(open("lab/kc/kernel-24A446.decompressed.symbols.json"))
    symA = {int(k): v for k, v in symA.items()}
except Exception:
    pass

def symname(va):
    if va in symA:
        return " <%s>" % symA[va]
    # nearest preceding
    ks = [k for k in symA if k <= va and va - k < 0x10000]
    if ks:
        k = max(ks)
        return " <%s+%#x>" % (symA[k], va - k)
    return ""

all_dis = {}
for tag, path, worker in KERNELS:
    d = open(path, "rb").read()
    segl = disva.build_segments(d)
    _, _, starts = FS.decode(d, "com.apple.kernel")
    starts = sorted(starts)
    i = bisect.bisect_left(starts, worker)
    fend = starts[i + 1] if i + 1 < len(starts) else worker + 0x1000
    print("[%s] worker %#x end %#x size %#x" % (tag, worker, fend, fend - worker))
    fo, kname, sname = disva.va2fo(segl, worker)
    code = d[fo: fo + (fend - worker)]
    insns = list(disasm_all(md, code, worker))
    lines = ["worker %#x  (%s)" % (worker, path)]
    n = 0
    for ins in insns:
        note = ""
        if ins.mnemonic in ("bl", "b", "blr", "braa", "blraa") and ins.operands:
            op = ins.operands[0]
            if op.type == capstone.arm64.ARM64_OP_IMM:
                t = op.imm & ((1 << 64) - 1)
                note = symname(t)
        lines.append("%#018x:  %-8s %s%s" % (ins.address, ins.mnemonic, ins.op_str, note))
        n += 1
        if n > 900:
            break
    open("/tmp/worker_%s.txt" % tag, "w").write("\n".join(lines))
    all_dis[tag] = [(ins.address, ins.mnemonic, ins.op_str) for ins in insns[:n]]
    print("  dumped %d instructions -> /tmp/worker_%s.txt" % (n, tag))

# print A worker interesting lines: compares and immediates of interest
print("\n=== A worker: all cmp/csel/sub/adds and callouts ===")
for a, m, o in all_dis["A_24A446"]:
    if m in ("cmp", "cmn", "subs", "adds", "csel", "csinc", "ccmp") or (m in ("bl", "b") and "0x" in o):
        note = ""
        if "0x" in o:
            try:
                t = int(o.split("#")[-1], 16)
                note = symname(t)
            except Exception:
                pass
        print("%#018x:  %-8s %s%s" % (a, m, o, note))

print("\n=== B worker: all cmp/csel/sub/adds and callouts ===")
for a, m, o in all_dis["B_24B156"]:
    if m in ("cmp", "cmn", "subs", "adds", "csel", "csinc", "ccmp") or (m in ("bl", "b") and "0x" in o):
        note = ""
        if "0x" in o:
            try:
                t = int(o.split("#")[-1], 16)
                note = symname(t)
            except Exception:
                pass
        print("%#018x:  %-8s %s%s" % (a, m, o, note))
