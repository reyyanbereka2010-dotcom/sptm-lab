#!/usr/bin/env python3
"""wave1_symdiff.py — diff one named kernel function across two raw kernelcaches.

Both target kernelcaches are flat Mach-O images whose file offset equals
(VA - 0xfffffff007004000). Function boundaries come from the LC_FUNCTION_STARTS
dump (`funcs_<side>.json`); names come from the KDK name chain
(`names_<side>.json`). Registers x0..x30 are folded per-function (first-seen
order) so a pure register-allocation change does not read as a delta, and the
absolute immediates are kept so an added `cmp #imm` / `cbz` is visible.

Usage:
  wave1_symdiff.py <sideA> <sideB> <symbol> [<symbol> ...]
"""
import difflib
import json
import os
import sys

sys.path.insert(0, "/private/var/folders/pk/svbtr4r914q3cry634c3p_v80000gn/T/opencode")
import capstone  # noqa: E402

KB = 0xfffffff007004000
MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
MD.detail = True
NC = "/private/var/folders/pk/svbtr4r914q3cry634c3p_v80000gn/T/opencode/namechain/"

SIDES = {
    "23E254": ("lab/kc/23E254/23E254__iPhone17,5/kernelcache.release.iPhone17,5",
               "names_chain.json", "funcs_23E254.json"),
    "23F77": ("lab/kc/26.5/23F77__iPhone17,5/kernelcache.release.iPhone17,5",
              "names_23F77.json", "funcs_23F77.json"),
    "24A446": ("lab/kc/27.0.1/24A446__iPhone17,5/kernelcache.release.iPhone17,5",
               "names_a446_full.json", "funcs_a446.json"),
}


try:  # device-identity guard: prints the image id, refuses $KC_EXPECT
    import kcimage
except ImportError:  # a bare copy still runs, without the guard
    kcimage = None

class Side:
    def __init__(self, key):
        path, nf, ff = SIDES[key]
        self.key = key
        self.d = open(path, "rb").read()
        self.nm = {int(k): v for k, v in json.load(open(NC + nf)).items()}
        fs = json.load(open(NC + ff))
        self.ends = {f["start"]: f["end"] for f in fs}
        self.byname = {}
        for a, n in self.nm.items():
            self.byname.setdefault(n, a)

    def find(self, name):
        return self.byname.get(name)

    def body(self, va):
        end = self.ends.get(va)
        if end is None:
            # fall back: next function start
            cands = [s for s in self.ends if s > va]
            end = min(cands) if cands else va + 0x800
        return self.d[va - KB:end - KB]

    def canon(self, va):
        insns = list(MD.disasm(self.body(va), va))
        # fold registers to rN by first-seen order
        rmap = {}
        out = []
        for ins in insns:
            parts = []
            for o in ins.operands:
                if o.type == capstone.arm64.ARM64_OP_REG:
                    rn = ins.reg_name(o.reg)
                    if rn not in rmap:
                        rmap[rn] = "r%d" % len(rmap)
                    parts.append(rmap[rn])
                elif o.type == capstone.arm64.ARM64_OP_IMM:
                    parts.append("#%d" % o.imm)
                elif o.type == capstone.arm64.ARM64_OP_MEM:
                    b = rmap.get(ins.reg_name(o.mem.base), "?")
                    s = "[%s" % b
                    if o.mem.disp:
                        s += "+%d" % o.mem.disp
                    s += "]"
                    parts.append(s)
                else:
                    parts.append("?")
            out.append(ins.mnemonic + " " + ",".join(parts))
        return out, len(insns)


def diff(a, b, name):
    va = a.find(name)
    vb = b.find(name)
    print("\n==== %s ====" % name)
    if va is None or vb is None:
        print("  A(%s)=%s  B(%s)=%s  -- MISSING on one side" %
              (a.key, va and hex(va), b.key, vb and hex(vb)))
        return
    ca, na = a.canon(va)
    cb, nb = b.canon(vb)
    print("  A %s 0x%x (%d insns)   B %s 0x%x (%d insns)" %
          (a.key, va, na, b.key, vb, nb))
    if ca == cb:
        print("  IDENTICAL (register-folded)")
        return
    d = difflib.unified_diff(ca, cb, lineterm="", n=1,
                             fromfile="A", tofile="B")
    n = 0
    for line in d:
        if line.startswith(("+", "-")) and not line.startswith(("+++", "---")):
            n += 1
        print("  " + line)
        if n > 400:
            print("  ... (truncated)")
            break


if __name__ == "__main__":
    if kcimage is not None:
        for _k in (sys.argv[1], sys.argv[2]):
            kcimage.guard(SIDES[_k][0])
    sa = Side(sys.argv[1])
    sb = Side(sys.argv[2])
    for name in sys.argv[3:]:
        diff(sa, sb, name)
