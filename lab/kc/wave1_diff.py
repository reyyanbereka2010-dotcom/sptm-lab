#!/usr/bin/env python3
"""Show the instruction-level diff of one paired core-kernel function.

Usage: wave1_diff.py <A_VA> [<B_VA>]
If B_VA omitted, look it up in /tmp/wave1_changed.json.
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


def load():
    fa = {f["start"]: f["end"] for f in json.load(open(os.path.join(T, "funcs_23E254.json")))}
    fb = {f["start"]: f["end"] for f in json.load(open(os.path.join(T, "funcs_23F77.json")))}
    return fa, fb


def main():
    av = int(sys.argv[1], 0)
    bv = int(sys.argv[2], 0) if len(sys.argv) > 2 else None
    fa, fb = load()
    if bv is None:
        for c in json.load(open("/tmp/wave1_changed.json")):
            if c["a"] == av:
                bv = c["b"]
                break
    if kcimage is not None:
        kcimage.guard_pair(A_PATH, B_PATH)
    A = open(A_PATH, "rb").read()
    B = open(B_PATH, "rb").read()
    la = fa.get(av, av + 0x2000) - av
    lb = fb.get(bv, bv + 0x2000) - bv
    ia = list(MD.disasm(A[av - KB:av - KB + la], av))
    ib = list(MD.disasm(B[bv - KB:bv - KB + lb], bv))
    sa = [norm(x) for x in ia]
    sb = [norm(x) for x in ib]
    print("A %#x n=%d -> B %#x n=%d ratio=%.3f"
          % (av, len(ia), bv, len(ib),
             difflib.SequenceMatcher(None, sa, sb, autojunk=False).ratio()))
    sm = difflib.SequenceMatcher(None, sa, sb, autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        print("  [%s] A[%d:%d] B[%d:%d]" % (tag, i1, i2, j1, j2))
        for k in range(i1, i2):
            print("    -A %#x  %s" % (ia[k].address, "%-40s %s" % (ia[k].mnemonic, ia[k].op_str)))
        for k in range(j1, j2):
            print("    +B %#x  %s" % (ib[k].address, "%-40s %s" % (ib[k].mnemonic, ib[k].op_str)))


if __name__ == "__main__":
    main()
