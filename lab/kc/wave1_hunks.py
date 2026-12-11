#!/usr/bin/env python3
"""Dump every inserted B-side hunk (with instruction text) for the wave1
changed pairs, so the delta can be read/grepped as text.

Output: /tmp/wave1_hunks.txt
"""
import difflib
import json
import os
import re
import sys

import capstone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
T = "/private/var/folders/pk/svbtr4r914q3cry634c3p_v80000gn/T/opencode/namechain"
KB = 0xfffffff007004000
A_PATH = os.path.join(HERE, "23E254/23E254__iPhone17,5/kernelcache.release.iPhone17,5")
B_PATH = os.path.join(HERE, "26.5/23F77__iPhone17,5/kernelcache.release.iPhone17,5")
MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = True
MD.skipdata = True
NUM = re.compile(r"#-?(0x[0-9a-fA-F]+|\d+)")


try:  # device-identity guard: prints the image id, refuses $KC_EXPECT
    import kcimage
except ImportError:  # a bare copy still runs, without the guard
    kcimage = None

def norm(i):
    return (i.mnemonic + " " + NUM.sub("#I", i.op_str)).strip()


def main():
    ch = json.load(open("/tmp/wave1_changed.json"))
    fa = {f["start"]: f["end"] for f in json.load(open(os.path.join(T, "funcs_23E254.json")))}
    fb = {f["start"]: f["end"] for f in json.load(open(os.path.join(T, "funcs_23F77.json")))}
    if kcimage is not None:
        kcimage.guard_pair(A_PATH, B_PATH)
    A = open(A_PATH, "rb").read()
    B = open(B_PATH, "rb").read()
    out = []
    for c in ch:
        av, bv = c["a"], c["b"]
        la = fa.get(av, av + 0x2000) - av
        lb = fb.get(bv, bv + 0x2000) - bv
        ia = list(MD.disasm(A[av - KB:av - KB + la], av))
        ib = list(MD.disasm(B[bv - KB:bv - KB + lb], bv))
        sa = [norm(x) for x in ia]
        sb = [norm(x) for x in ib]
        sm = difflib.SequenceMatcher(None, sa, sb, autojunk=False)
        hunks = []
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag in ("insert", "replace") and j2 > j1:
                hunks.append(("+", [ib[k] for k in range(j1, j2)]))
            if tag in ("delete", "replace") and i2 > i1:
                hunks.append(("-", [ia[k] for k in range(i1, i2)]))
        nm = c["na"] or c["nb"] or "?"
        out.append("### %#x %s  n=%d->%d r=%.2f shared=%s"
                   % (av, nm, c["nA"], c["nB"], c["r"], c["shared"]))
        for sign, ins in hunks:
            out.append("  [%s]" % sign)
            for x in ins:
                out.append("    %#x %-14s %s" % (x.address, x.mnemonic, x.op_str))
        out.append("")
    open("/tmp/wave1_hunks.txt", "w").write("\n".join(out))
    print("wrote /tmp/wave1_hunks.txt", len(out), "lines")


if __name__ == "__main__":
    main()
