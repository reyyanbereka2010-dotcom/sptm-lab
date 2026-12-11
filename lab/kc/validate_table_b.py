#!/usr/bin/env python3
"""Validate B table find, map to VA, resolve slot 336 in both kernels."""
import json
import struct
import sys
sys.path.insert(0, "lab/kc")
sys.path.insert(0, "lab")
from dart_kext_analyze import find_fileset_entries

A = json.load(open("lab/kc/_tmp_table_a.json"))
DA = open("lab/kc/kernel-24A446.decompressed", "rb").read()
DB = open(".analysis/27.2.1_24B156/kernel-24B156.decompressed", "rb").read()

tfoB = 0xc2d3c8
# full pk column match for all 627 A rows
mism = 0
for r in A:
    i, pk = r["i"], r["pk"]
    vb = struct.unpack_from("<Q", DB, tfoB + 24 * i + 16)[0]
    if vb != pk:
        mism += 1
        if mism <= 10:
            print("pk mismatch idx %d: A=%#x B=%#x" % (i, pk, vb))
print("full pk column: %d/%d match" % (len(A) - mism, len(A)))

# segment mapping for B: which fileset entry / segment does tfoB belong to?
for fo, vm, name in find_fileset_entries(DB):
    pass
print("\nfileset entries (kernel-ish):")
for fo, vm, name in find_fileset_entries(DB):
    if "kernel" in name.lower():
        print("  fo=%#x vm=%#x name=%s" % (fo, vm, name))

# reuse dis_va segment builder
import importlib.util
spec = importlib.util.spec_from_file_location("disva", "lab/kc/dis_va.py")
disva = importlib.util.module_from_spec(spec)
spec.loader.exec_module(disva)

for tag, data, tfo in (("A", DA, 0xc212d0), ("B", DB, tfoB)):
    segl = disva.build_segments(data)
    # which segment contains fileoff tfo
    hit = None
    for sva, eva, sfo, kname, sname in segl:
        if sfo <= tfo < sfo + (eva - sva):
            hit = (sva + (tfo - sfo), kname, sname)
            break
    print("\n[%s] table fileoff %#x -> VA %s seg %s" % (tag, tfo, hex(hit[0]) if hit else None, hit[1:] if hit else None))

    # kernel entry segments (__TEXT, __TEXT_EXEC) for base check
    for fo, vm, name in find_fileset_entries(data):
        if name == "com.apple.kernel":
            print("  com.apple.kernel: fileoff %#x vmaddr %#x" % (fo, vm))
            for sname2, sva, sfo2, ssz in disva.segs(data, fo):
                if sname2 in ("__TEXT", "__TEXT_EXEC", "__DATA_CONST", "__DATA", "__DATA_DIRTY", "__LINKEDIT"):
                    print("    %-14s vm=%#x fo=%#x sz=%#x" % (sname2, sva, sfo2, ssz))
