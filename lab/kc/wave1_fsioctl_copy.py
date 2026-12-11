#!/usr/bin/env python3
"""wave1_fsioctl_copy.py — APFS/HFS/decmpfs copy-length provenance scan.

For every `bl` to _copyin/_copyout/_memcpy/_memmove inside the APFS, HFS and
AppleFSCompression kexts, walk backwards to the last write of the length
register (x2 for the copy* helpers) and of x0/x1, and print the enclosing
function start (bti c) plus whether a bound (`cmp x2,<reg>` / `cmp x2,#imm` /
`subs`) appears between the last write and the call.

The question the task asks is exactly this: does a length or index taken from a
user struct (an FS ioctl payload, a decmpfs header field) reach a copy with no
bound on 23E254?
"""
import sys
import os
import capstone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import uc_paths  # noqa: E402

KC = "lab/kc/23E254/23E254__iPhone17,5/kernelcache.release.iPhone17,5"
COPY = {
    0xfffffff00a832444: "copyin",
    0xfffffff00a832ef4: "copyout",
    0xfffffff00ada9c60: "memcpy?",
}
KEXTS = ("com.apple.filesystems.apfs",
         "com.apple.filesystems.hfs.kext",
         "com.apple.AppleFSCompression.AppleFSCompressionTypeZlib")

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
MD.detail = True
BTI_C = 0xD503245F


def last_writes(insns, idx, regs=("x0", "x1", "x2")):
    """Walk back from `idx` to the last write of each reg."""
    out = {}
    for r in regs:
        out[r] = None
    for j in range(idx - 1, max(-1, idx - 24), -1):
        ins = insns[j]
        try:
            _rd, _rw = ins.regs_access()
        except Exception:
            _rd = []
        names = {ins.reg_name(x) for x in _rd}
        for r in list(out):
            if out[r] is None and (r in names or ("w" + r[1:]) in names):
                out[r] = ins
        if all(v is not None for v in out.values()):
            break
    return out


def bounded_between(insns, lo, hi, reg):
    """Is there a cmp/subs/tst against x2/w2 between indices lo..hi?"""
    for j in range(lo, hi):
        ins = insns[j]
        if ins.mnemonic in ("cmp", "cmn", "subs", "tst", "ands", "cbz", "cbnz") \
                or ins.mnemonic.startswith(("b.", "tb", "cb")):
            if reg in ins.op_str or ("w" + reg[1:]) in ins.op_str:
                return (ins.mnemonic, ins.op_str)
    return None


def main():
    d = open(KC, "rb").read()
    for f0, f1, va, kn, sn in uc_paths.kext_regions(d):
        if kn not in KEXTS or sn not in ("__text", "__TEXT_EXEC"):
            continue
        insns = list(MD.disasm(d[f0:f1], va))
        # function starts
        starts = [i for i, x in enumerate(insns)
                  if int.from_bytes(d[f0 + (x.address - va):f0 + (x.address - va) + 4], "little") == BTI_C]
        print("\n=== %s  (0x%x..0x%x, %d insns, %d funcs)" %
              (kn, va, va + (f1 - f0), len(insns), len(starts)))
        for i, x in enumerate(insns):
            if x.mnemonic != "bl":
                continue
            tgt = None
            for o in x.operands:
                if o.type == capstone.arm64.ARM64_OP_IMM:
                    tgt = o.imm & ((1 << 64) - 1)
            if tgt not in COPY:
                continue
            lw = last_writes(insns, i)
            # function start
            fs = max([s for s in starts if s <= i], default=0)
            # look for a bound on x2 in the last 16 insns
            bnd = bounded_between(insns, max(fs, i - 16), i, "x2")
            print("  %-7s @0x%x  func=0x%x" % (COPY[tgt], x.address, insns[fs].address))
            print("       x0<-%s" % (lw["x0"].mnemonic + " " + lw["x0"].op_str if lw["x0"] else "?"))
            print("       x1<-%s" % (lw["x1"].mnemonic + " " + lw["x1"].op_str if lw["x1"] else "?"))
            print("       x2<-%s   bound=%s" % (
                (lw["x2"].mnemonic + " " + lw["x2"].op_str) if lw["x2"] else "?",
                bnd))


if __name__ == "__main__":
    raise SystemExit(main())
