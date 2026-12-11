#!/usr/bin/env python3
"""Resolve syscall 336 (proc_info) handler in both kernels and disassemble it.

Kernel A = lab/kc/kernel-24A446.decompressed  (iOS 27.0.1 24A446, xnu-13432.2.10~2)
Kernel B = .analysis/27.2.1_24B156/kernel-24B156.decompressed (iOS 27.2.1 24B156, xnu-13432.42.3~28)

Fixup (corrected): handler_VA = 0xfffffff007004000 + (qword & 0xffffffff)
"""
import json
import struct
import sys

sys.path.insert(0, "lab")
sys.path.insert(0, "lab/kc")
import capstone
from arm64_sweep import disasm_all

BASE = 0xfffffff007004000
IDX = int(sys.argv[1]) if len(sys.argv) > 1 else 336
COUNT = int(sys.argv[2]) if len(sys.argv) > 2 else 120

KERNELS = [
    ("A", "It 24A446", "lab/kc/kernel-24A446.decompressed", 0xc212d0),
    ("B", "62 24B156", ".analysis/27.2.1_24B156/kernel-24B156.decompressed", 0xc2d3c8),
]
# table fileoffs: A fixed at 0xc212d0 (VA 0xfffffff007c252d0), B located by pk-column match

import importlib.util
spec = importlib.util.spec_from_file_location("disva", "lab/kc/dis_va.py")
disva = importlib.util.module_from_spec(spec)
spec.loader.exec_module(disva)

# 24A446 symbol names (if present) for naming
symA = {}
try:
    symA = json.load(open("lab/kc/kernel-24A446.decompressed.symbols.json"))
    symA = {int(k): v for k, v in symA.items()}
except Exception as e:
    print("(no A symbols: %s)" % e)

md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
md.detail = True

import funcstarts as FS
for tag, label, path, tfo in KERNELS:
    d = open(path, "rb").read()
    segl = disva.build_segments(d)
    _, _, starts = FS.decode(d, "com.apple.kernel")
    sset = set(starts)
    tva = tfo + BASE
    print("=" * 100)
    print("[%s] %s" % (tag, label))
    print("  table fileoff %#x -> table VA %#x" % (tfo, tva))
    fo = tfo + IDX * 24
    q, mg, pk = struct.unpack_from("<QQQ", d, fo)
    low = q & 0xffffffff
    handler = BASE + low
    print("  idx %d: q=%#018x low32=%#x -> handler VA = %#x" % (IDX, q, low, handler))
    print("  munge=%#018x packed=%#018x (argb=%d narg=%d flags=%#x)"
          % (mg, pk, (pk >> 48) & 0xffff, (pk >> 32) & 0xffff, pk & 0xffffffff))
    print("  handler is function start: %s" % (handler in sset))
    if handler in symA:
        print("  A-symbols name: %s" % symA[handler])
    # segment info
    fo2, kname, sname = disva.va2fo(segl, handler)
    print("  handler in %s/%s (fileoff %#x)" % (kname, sname, fo2))
    # bytes/prologue
    print("  first 8 words: %s" % " ".join("%08x" % struct.unpack_from("<I", d, fo2 + 4 * i)[0] for i in range(8)))
    # disassemble
    print("  --- disassembly (%d instr) ---" % COUNT)
    code = d[fo2 - 4 * 8: fo2 + COUNT * 4]  # small lookback for context
    for ins in disasm_all(md, code[4 * 8:], handler, count=COUNT):
        mark = ""
        if ins.mnemonic in ("bl", "b") and "0x" in ins.op_str:
            try:
                t = int(ins.op_str.split("#")[-1], 16) if "#" in ins.op_str else int(ins.op_str.replace("x", "0x"), 0)
            except Exception:
                pass
        print("  %#018x:  %-8s %s" % (ins.address, ins.mnemonic, ins.op_str))
    print()
