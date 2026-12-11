#!/usr/bin/env python3
"""Corpus-wide no-diff scan: unvalidated byte-load used as an array index.

Validated against the known APFS purgeable OOB (0xfffffff009ff314c/315c),
which it rediscovers from instruction shape alone -- no binary diff involved.

Scans every executable section of the kernelcache. Writes hits incrementally
so a long run is resumable and partial results survive.

capstone 5.x traps this encodes, learned the hard way:
  * regs_access() returns (READ, WRITTEN). Taking element 0 as "written"
    silently inverts the whole analysis.
  * w8 and x8 are distinct register ids; normalize before comparing.
  * a zero/bit test (cbz/tbz/tbnz) is NOT a bounds check -- the bug we hunt is
    guarded by exactly `cbz w8`. Do not treat those as validation.
"""
import json, sys, time
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN
from capstone.arm64 import ARM64_OP_MEM, ARM64_OP_REG

sys.path.insert(0, ".")
sys.path.insert(0, "lab")
from lab.kext_callers import kext_regions          # noqa: E402

KC = "lab/kc/kernel-24A446.decompressed"
BASE = 0xFFFFFFF007004000
WINDOW = 10
OUT = "results/byteidx_corpus_scan_2026-11-27.jsonl"

d = open(KC, "rb").read()
md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)
md.detail = True

CONSTRAIN = ("cmp", "cmn", "subs", "ands", "and", "tst", "bic", "ubfx", "ubfm", "csel")


def norm(r):
    n = md.reg_name(r) or ""
    if n.startswith("w") and n[1:].isdigit():
        return "x" + n[1:]
    return n


regions = [(fo0, fo1, va, name, sec) for fo0, fo1, va, name, sec in kext_regions(d)
           if sec in ("__text", "__TEXT_EXEC") and fo1 - fo0 > 0x1000]
print(f"executable regions: {len(regions)}", flush=True)

out = open(OUT, "a")
total_hits = 0
t0 = time.time()

for fo0, fo1, va, name, sec in regions:
    blob = d[fo0:fo1]
    try:
        insns = list(md.disasm(blob, va, count=0))
    except Exception as e:
        print(f"  {name} {sec}: disasm failed: {e}", flush=True)
        continue
    writes = {}
    for i, ins in enumerate(insns):
        m = ins.mnemonic
        if m in CONSTRAIN:
            for op in ins.operands:
                if op.type == ARM64_OP_REG:
                    writes.pop(norm(op.reg), None)
        if m.startswith(("ldr", "ldur", "str", "stur")):
            for op in ins.operands:
                if op.type == ARM64_OP_MEM and op.mem.index:
                    w = writes.get(norm(op.mem.index))
                    if w and w[1] == "byte" and (i - w[0]) <= WINDOW:
                        rec = {"kext": name, "section": sec,
                               "use": hex(ins.address), "use_mnem": m,
                               "src": hex(insns[w[0]].address),
                               "src_mnem": insns[w[0]].mnemonic,
                               "index_reg": norm(op.mem.index)}
                        out.write(json.dumps(rec) + "\n")
                        total_hits += 1
            if m.startswith(("ldr", "ldur")):
                _, wr = ins.regs_access()
                for r in wr:
                    writes[norm(r)] = (i, "byte" if m in ("ldrb", "ldurb") else "ptr")
            continue
        _, wr = ins.regs_access()
        for r in wr:
            writes[norm(r)] = (i, "byte" if m in ("ldrb", "ldurb") else "other")
    if total_hits and total_hits % 50 < 5:
        out.flush()
    print(f"  {name:44} {sec:12} insns={len(insns):>8} hits={total_hits:>5} "
          f"({time.time()-t0:.0f}s)", flush=True)

out.close()
print(f"\nDONE: {total_hits} hits -> {OUT}", flush=True)
