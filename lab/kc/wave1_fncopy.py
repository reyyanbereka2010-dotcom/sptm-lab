#!/usr/bin/env python3
"""wave1_fncopy.py — per-function copy-call argument analysis (host-only).

For each `bl` in a named kernel function, name the callee and print the last
writes to x0/x1/x2 before the call, so a caller-controlled length (a load from
[sopt+0x20], a file header field, an ioctl struct field) can be shown reaching a
copy. Reads names/boundaries from the 23E254/23F77/24A446 name chains.

Usage:
  wave1_fncopy.py <side> <name-or-hex> [<name> ...]
"""
import sys
import os

sys.path.insert(0, "/private/var/folders/pk/svbtr4r914q3cry634c3p_v80000gn/T/opencode")
from machlib import KB, MD, MASK, load  # noqa: E402

COPY = {
    "_copyin": "copyin", "_copyout": "copyout", "_sooptcopyin": "sooptcopyin",
    "_sooptcopyin_bindtodevice": "sooptcopyin_b2d", "_sooptcopyout": "sooptcopyout",
    "_soopt_mcopyin": "soopt_mcopyin", "_soopt_mcopyout": "soopt_mcopyout",
    "_soopt_getm": "soopt_getm", "_sopt_mcopyin": "sopt_mcopyin",
    "_memcpy": "memcpy", "_memmove": "memmove", "_bcopy": "bcopy",
    "_memset": "memset", "_bzero": "bzero",
}

SIDES = {
    "23E254": ("lab/kc/23E254/23E254__iPhone17,5/kernelcache.release.iPhone17,5",
               "names_chain.json", "funcs_23E254.json"),
    "23F77": ("lab/kc/26.5/23F77__iPhone17,5/kernelcache.release.iPhone17,5",
              "names_23F77.json", "funcs_23F77.json"),
}


def mk(side):
    import json
    import bisect
    import capstone
    path, nf, ff = SIDES[side]
    d = open(path, "rb").read()
    nm = {int(k): v for k, v in json.load(open("/private/var/folders/pk/svbtr4r914q3cry634c3p_v80000gn/T/opencode/namechain/" + nf)).items()}
    fs = json.load(open("/private/var/folders/pk/svbtr4r914q3cry634c3p_v80000gn/T/opencode/namechain/" + ff))
    ends = {f["start"]: f["end"] for f in fs}
    return d, nm, ends


def disasm(d, nm, ends, va):
    end = ends.get(va)
    if end is None:
        end = va + 0x1000
    code = d[va - KB:end - KB]
    return list(MD.disasm(code, va))


def analyze(d, nm, ends, va):
    insns = disasm(d, nm, ends, va)
    if not insns:
        return
    print("\n== 0x%x %s (%d insns)" % (va, nm.get(va, "?"), len(insns)))
    # track last write to x0..x7 as a textual expression
    lastw = {}
    for ins in insns:
        mn = ins.mnemonic
        ops = ins.operands
        # record destination register writes
        try:
            rd, _rw = ins.regs_access()
        except Exception:
            rd = []
        if mn == "bl":
            tgt = None
            for o in ops:
                if o.type == capstone_imm:
                    tgt = o.imm & MASK
            tname = nm.get(tgt, "")
            if tname in COPY:
                desc = []
                for r in ("x0", "x1", "x2", "x3"):
                    desc.append("%s=%s" % (r, lastw.get(r, "?")))
                # find preceding cmp/bound context
                print("   bl %-18s %s" % (COPY[tname], " ".join(desc)))
        # record writes (after the bl so we don't clobber args)
        if mn.startswith("bl"):
            for r in ("x0", "x1", "x2", "x3"):
                lastw.pop(r, None)
            continue
        regnames = {ins.reg_name(r): r for r in rd}
        txt = (mn + " " + ins.op_str).strip()
        for rname in ("x0", "x1", "x2", "x3", "w0", "w1", "w2", "w3"):
            if rname in regnames:
                canon = "x" + rname[1:]
                lastw[canon] = txt
                lastw[rname] = txt
    return


import capstone as _c  # noqa: E402
capstone_imm = _c.arm64.ARM64_OP_IMM


if __name__ == "__main__":
    side = sys.argv[1]
    d, nm, ends = mk(side)
    for arg in sys.argv[2:]:
        if arg.startswith("0x"):
            va = int(arg, 16)
        else:
            va = next((int(a) for a, n in nm.items() if n == arg), None)
        if va is None:
            print("not found:", arg)
            continue
        analyze(d, nm, ends, va)
