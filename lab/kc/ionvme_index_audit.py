#!/usr/bin/env python3
"""Two questions for the IONVMe table-index candidate:
  (1) what do the table's string pointers say (read them)?
  (2) who STORES to the object field +0xc1c (the unbounded index)?
"""
import struct
import sys

sys.path.insert(0, ".")
sys.path.insert(0, "lab")
from lab.kext_callers import kext_regions
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN
from capstone.arm64 import ARM64_OP_MEM

KC = "lab/kc/kernel-24A446.decompressed"
BASE = 0xFFFFFFF007004000
d = open(KC, "rb").read()


def cstr(va, maxlen=64):
    fo = va - BASE
    if not (0 <= fo < len(d)):
        return None
    end = d.find(b"\x00", fo, fo + maxlen)
    return d[fo:end].decode("utf-8", "replace") if end > fo else None


# ---- (1) read the string table ----
print("=== table contents (VA 0xfffffff00803aad8) ===")
fo = 0xFFFFFFF00803AAD8 - BASE
for i in range(12):
    q = struct.unpack_from("<Q", d, fo + i * 8)[0]
    meta = q >> 32
    tgt = BASE + (q % (1 << 32)) if meta else None
    s = cstr(tgt) if tgt else None
    print(f"  [{i:>2}] -> {(hex(tgt) if tgt else '-'):<20} {repr(s) if s else ''}")

# ---- (2) stores to +0xc1c inside IONVMeFamily ----
print("\n=== stores to object+0xc1c in IONVMeFamily ===")
md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)
md.detail = True
for fo0, fo1, va, name, sec in kext_regions(d):
    if "IONVMe" not in name or sec != "__text":
        continue
    insns = md.disasm(d[fo0:fo1], va)
    for ins in insns:
        if not ins.mnemonic.startswith(("str", "stur", "stp")):
            continue
        for op in ins.operands:
            if op.type == ARM64_OP_MEM and op.mem.disp in (0xC1C, 0xC18):
                print(f"  {ins.address:#x}: {ins.mnemonic:<6}{ins.op_str}")
