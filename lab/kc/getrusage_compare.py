#!/usr/bin/env python3
"""Dump proc_get_rusage (callnum 9 leaf worker) in both kernels and compare.

A: called from proc_pid_rusage at 0xfffffff00a7566a4
B: called from proc_pid_rusage at 0xfffffff00a799cf4
"""
import json
import struct
import sys
import bisect

sys.path.insert(0, "lab")
sys.path.insert(0, "lab/kc")
import capstone
from arm64_sweep import disasm_all

KERNELS = [
    ("A_24A446", "lab/kc/kernel-24A446.decompressed", 0xfffffff00a7566a4),
    ("B_24B156", ".analysis/27.2.1_24B156/kernel-24B156.decompressed", 0xfffffff00a799cf4),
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
    symA = {int(k): v for k, v in json.load(open("lab/kc/kernel-24A446.decompressed.symbols.json")).items()}
except Exception:
    pass

def symname(va):
    if va in symA:
        return " <%s>" % symA[va]
    ks = [k for k in symA if k <= va and va - k < 0x20000]
    if ks:
        k = max(ks)
        return " <%s+%#x>" % (symA[k], va - k)
    return ""

res = {}
for tag, path, ent in KERNELS:
    d = open(path, "rb").read()
    segl = disva.build_segments(d)
    _, _, starts = FS.decode(d, "com.apple.kernel")
    starts = sorted(starts)
    i = bisect.bisect_right(starts, ent) - 1
    fn = starts[i]
    fend = starts[i + 1] if i + 1 < len(starts) else fn + 0x2000
    fo, kname, sname = disva.va2fo(segl, fn)
    insns = list(disasm_all(md, d[fo: fo + (fend - fn)], fn))
    print("[%s] entry called=%#x -> fn start %#x end %#x size %#x  (%s/%s)"
          % (tag, ent, fn, fend, fend - fn, kname, sname))
    lines = ["fn %#x (called from %#x)  %s" % (fn, ent, path)]
    for ins in insns:
        note = ""
        if ins.mnemonic in ("bl", "b") and ins.operands:
            op = ins.operands[0]
            if op.type == capstone.arm64.ARM64_OP_IMM:
                note = symname(op.imm & ((1 << 64) - 1))
        lines.append("%#018x:  %-8s %s%s" % (ins.address, ins.mnemonic, ins.op_str, note))
    open("/tmp/getrusage_%s.txt" % tag, "w").write("\n".join(lines))
    res[tag] = (fn, [(ins.address, ins.mnemonic, ins.op_str) for ins in insns])
    print("  %d instructions -> /tmp/getrusage_%s.txt" % (len(lines) - 1, tag))

# normalized diff
def norm(seq, base, tagb):
    out = []
    for a, m, o in seq:
        o2 = o
        # normalize hex numbers
        import re
        def repl(mo):
            v = int(mo.group(0), 16)
            return "@"
        o2 = re.sub(r"0x[0-9a-f]+", "@", o)
        out.append((m, o2))
    return out

for tag in ("A_24A446", "B_24B156"):
    fn, seq = res[tag]
    print("\n=== %s flavor/copyout-relevant lines (fn %#x) ===" % (tag, fn))
    for a, m, o in seq:
        if m in ("cmp", "cmn", "ccmp", "tbnz", "tbz", "cbz", "cbnz", "b.hi", "b.ls", "b.eq", "b.ne", "b.lt", "b.gt", "b.le", "b.ge", "ccmp", "csel", "csinc") \
           or (m in ("mov", "movz") and ("#0x90" in o or "#0x128" in o or "#0x1d0" in o)) \
           or (m in ("bl",) and "0x" in o):
            note = ""
            if "0x" in o and m == "bl":
                try:
                    note = symname(int(o.split("#")[-1], 16))
                except Exception:
                    pass
            print("  %#018x:  %-8s %s%s" % (a, m, o, note))
