#!/usr/bin/env python3
"""Full analysis of the proc_info (syscall 336) dispatch in both kernels.

For each kernel: resolve handler, disassemble it, find the callnum jump table
(adr/ldrsw/add/br form), decode all case targets, then disassemble each case
(each case usually remaps args and tail-branches to a worker function).
Writes full text to /tmp/proc_info_<tag>.txt and prints summary lines.
"""
import json
import struct
import sys

sys.path.insert(0, "lab")
sys.path.insert(0, "lab/kc")
import capstone
from arm64_sweep import disasm_all

BASE = 0xfffffff007004000
KERNELS = [
    ("A_24A446", "lab/kc/kernel-24A446.decompressed", 0xc212d0),
    ("B_24B156", ".analysis/27.2.1_24B156/kernel-24B156.decompressed", 0xc2d3c8),
]
CASE_N = 0x14  # callnums 1..20

import importlib.util
spec = importlib.util.spec_from_file_location("disva", "lab/kc/dis_va.py")
disva = importlib.util.module_from_spec(spec)
spec.loader.exec_module(disva)

import funcstarts as FS

md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
md.detail = True

def dis(d, segl, va, count):
    fo, kname, sname = disva.va2fo(segl, va)
    if fo is None:
        return [("<bad va %#x>" % va, "", "")]
    out = []
    for ins in disasm_all(md, d[fo: fo + count * 4], va, count=count):
        out.append((ins.address, ins.mnemonic, ins.op_str))
    return out

summary = {}
for tag, path, tfo in KERNELS:
    d = open(path, "rb").read()
    segl = disva.build_segments(d)
    _, _, starts = FS.decode(d, "com.apple.kernel")
    starts = sorted(starts)
    sset = set(starts)
    fo, kname, sname = disva.va2fo(segl, tfo + BASE)
    q, mg, pk = struct.unpack_from("<QQQ", d, tfo + 336 * 24)
    handler = BASE + (q & 0xffffffff)

    lines = []
    def P(s=""):
        lines.append(s)

    P("kernel: %s" % path)
    P("table VA %#x  idx336 handler VA %#x  pk=%#x (argb=%d narg=%d)"
      % (tfo + BASE, handler, pk, (pk >> 48) & 0xffff, (pk >> 32) & 0xffff))

    # function end from funcstarts
    import bisect
    i = bisect.bisect_left(starts, handler)
    fend = starts[i + 1] if i + 1 < len(starts) else handler + 0x800
    P("handler fn start %#x end %#x (size %#x)" % (handler, fend, fend - handler))

    hd = dis(d, segl, handler, 0x100)
    P("\n--- handler prologue/dispatch ---")
    for a, m, o in hd[:0x2c]:
        P("%#018x:  %-8s %s" % (a, m, o))

    # find jump table: look for ldrsw ..., lsl #2 preceded by add xN, xM, #imm (adrp target)
    tab_va = None
    adr_va = None
    jt_insns = []
    for a, m, o in hd[:0x50]:
        jt_insns.append((a, m, o))
    for j, (a, m, o) in enumerate(jt_insns):
        if m == "ldrsw" and "lsl #2" in o:
            # scan backwards for adrp/add pair
            base_va = None
            for k in range(j - 1, -1, -1):
                aa, mm, oo = jt_insns[k]
                if mm == "add" and oo.startswith("x17, x17,"):
                    imm = int(oo.split("#")[-1], 0)
                    # find adrp for x17
                    for kk in range(k - 1, -1, -1):
                        ab, mb, ob = jt_insns[kk]
                        if mb == "adrp" and ob.startswith("x17,"):
                            pgt = int(ob.split("#")[-1], 16)
                            base_va = pgt + imm
                            break
                    break
            # adr self
            adr_self = None
            for k in range(j + 1, len(jt_insns)):
                aa, mm, oo = jt_insns[k]
                if mm == "adr" and ("#" in oo) and oo.startswith("x17,"):
                    t = int(oo.split("#")[-1], 16)
                    if t == aa:
                        adr_self = aa
                    break
            tab_va = base_va
            adr_va = adr_self
            break
    P("\njump table VA %s   adr base %s" % (hex(tab_va) if tab_va else None, hex(adr_va) if adr_va else None))

    cases = {}
    if tab_va and adr_va:
        tfo2, _, _ = disva.va2fo(segl, tab_va)
        P("jump table (rel32 from %#x):" % adr_va)
        for ci in range(CASE_N):
            off = struct.unpack_from("<i", d, tfo2 + 4 * ci)[0]
            cva = adr_va + off
            cases[ci + 1] = cva
            P("  callnum %2d -> %#x%s" % (ci + 1, cva, "  (fn start)" if cva in sset else "  (mid-fn)"))

    P("\n--- per-case disassembly (first 24 insns each) ---")
    for cn in sorted(cases):
        cva = cases[cn]
        P("== callnum %d at %#x" % (cn, cva))
        for a, m, o in dis(d, segl, cva, 24):
            P("%#018x:  %-8s %s" % (a, m, o))
        P()

    open("/tmp/proc_info_%s.txt" % tag, "w").write("\n".join(lines))
    summary[tag] = dict(handler=handler, tab_va=tab_va, adr_va=adr_va,
                        cases=cases, fend=fend)
    print("[%s] handler=%#x table=%s cases9=%s" % (tag, handler,
          hex(tab_va) if tab_va else None, hex(cases.get(9, 0))))

json.dump({k: {kk: (hex(vv) if isinstance(vv, int) else
             ({str(a): hex(b) for a, b in vv.items()} if isinstance(vv, dict) else vv))
               for kk, vv in v.items()} for k, v in summary.items()},
          open("/tmp/proc_info_summary.json", "w"), indent=1)
print("written /tmp/proc_info_*.txt")
