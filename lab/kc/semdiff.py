#!/usr/bin/env python3
"""Semantic function diff of a kext: report functions whose CODE changed.

Why the existing diff is not enough. `kext_func_diff.canon_insns` folds absolute
addresses to (section, offset). That is right for *printing* a diff, but wrong
for *detecting* change: when a callee moves, every caller's `bl #target` string
changes, so functions that are byte-identical in behaviour register as changed.
Measured cost of that: com.apple.iokit.IOSurface scores 954 "changed" functions
for a patch that is 3 inserts and 1 delete.

This tool normalises away exactly that noise and nothing else:

  * branch-immediate operands are replaced with a placeholder -- targets move
    between builds and are not part of the code's behaviour;
  * `adrp` immediates are placeholders, and the following `add`/`ldr` that
    consumes one has its address operand placeholdered;
  * every OTHER immediate is KEPT, because that is where the signal is. A bounds
    check tightened from 256 to 16 is a real fix and shows up as an immediate
    change in a `cmp`.

So a function is reported changed when its opcode/register/immediate structure
differs -- i.e. when the author actually changed the logic.

Usage:
  semdiff.py <old.decompressed> <new.decompressed> <kext> [--max 60]
             [--show N]      print the instruction-level diff for N functions
"""
import argparse
import hashlib
import os
import sys

import capstone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kext_func_diff import get_section, kext_sections, split_functions  # noqa: E402
from arm64_sweep import disasm_all  # noqa: E402

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = True          # required for operand access; without it capstone
                          # raises CS_ERR_DETAIL on ins.operands

BRANCHES = {
    "b", "bl", "br", "blr", "braa", "blraa", "cbz", "cbnz", "tbz", "tbnz",
    "braaz", "blraaz", "brab", "blrab", "brabz", "blrabz", "ret",
}


try:  # device-identity guard: prints the image id, refuses $KC_EXPECT
    import kcimage
except ImportError:  # a bare copy still runs, without the guard
    kcimage = None

def shape(body, base):
    """(hash, [normalised instruction strings]).

    Rule: blank operands that are ADDRESS-DERIVED, keep operands that are DATA.
    Branch targets move between builds; a bound check's constant does not, and a
    constant is what a security fix usually changes. Blanking every immediate
    (the first version of this function) destroys the signal.
    """
    out = []
    adrp_regs = set()
    for ins in disasm_all(MD, body, base):
        m = ins.mnemonic
        if m in BRANCHES or m.startswith("b."):
            out.append(m)                       # target is noise
            continue
        if m == "adrp":
            try:
                adrp_regs.add(ins.reg_name(ins.operands[0].reg))
            except Exception:
                pass
            out.append("adrp PAGE")
            continue
        if m == "adr":
            # `adr xN, #imm` is PC-relative: it materialises the address of a
            # nearby data object (usually a switch/jump table) that the next
            # `add xM,xN,xM ; br xM` sequence indexes. The table's position moves
            # between builds exactly like an `adrp` page, so the immediate is
            # address-derived and must be blanked. Keeping it (the old behaviour)
            # flagged every jump-table dispatcher in the image as "changed":
            # measured cost on com.apple.driver.AppleJPEGDriver was 10/1793
            # spurious, all of them a bare `adr` delta with identical logic.
            out.append("adr ADDR")
            continue
        parts = []
        src = None
        for o in ins.operands:
            if o.type == capstone.arm64.ARM64_OP_REG:
                rn = ins.reg_name(o.reg)
                parts.append(rn)
                if src is None:
                    src = rn
            elif o.type == capstone.arm64.ARM64_OP_IMM:
                if src in adrp_regs:            # add xN, xAdrp, #off
                    parts.append("ADDR")
                    adrp_regs.discard(src)
                else:
                    parts.append(f"{o.imm:#x}")  # data: KEEP
            elif o.type == capstone.arm64.ARM64_OP_MEM:
                b = ins.reg_name(o.mem.base)
                if b in adrp_regs:
                    parts.append(f"[{b}+ADDR]")
                    adrp_regs.discard(b)
                else:
                    # Displacement deliberately DROPPED. A struct field offset
                    # changes whenever the build relayouts data, and a stack
                    # frame that grows by one local shifts every frame-relative
                    # access -- both cascade into "the whole function changed"
                    # while the logic is untouched. A real bounds fix is an
                    # immediate on a cmp/mov/and, which is kept below.
                    parts.append(f"[{b}]")
            else:
                parts.append("?")
        # a register written by this instruction is no longer an adrp page
        if ins.operands and ins.operands[0].type == capstone.arm64.ARM64_OP_REG:
            dst = ins.reg_name(ins.operands[0].reg)
            if dst in adrp_regs and m != "add":
                adrp_regs.discard(dst)
        out.append(f"{m} " + ", ".join(parts))
    h = hashlib.sha1("\n".join(out).encode()).hexdigest()
    return h, out


def load(path, kext):
    data = open(path, "rb").read()
    _n, sections, _r = kext_sections(data, kext)
    taddr, text = get_section(data, sections, "__TEXT_EXEC", "__text")
    if not text:
        taddr, text = get_section(data, sections, "__TEXT", "__text")
    funcs = []
    for off, body in split_functions(text):
        h, ins = shape(body, taddr + off)
        funcs.append((taddr + off, off, h, ins))
    return funcs, len(text), sections


def main(argv=None):
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("old")
    ap.add_argument("new")
    ap.add_argument("kext")
    ap.add_argument("--max", type=int, default=60)
    ap.add_argument("--show", type=int, default=0)
    args = ap.parse_args(argv)
    if kcimage is not None:
        kcimage.guard_pair(args.old, args.new)

    fo, lo, so = load(args.old, args.kext)
    fn, ln, sn = load(args.new, args.kext)
    print(f"kext     : {args.kext}")
    print(f"__text   : old {lo:#x}  new {ln:#x}  (delta {ln - lo:+#x})")
    print(f"functions: old {len(fo)}  new {len(fn)}")

    changed = []
    for i in range(min(len(fo), len(fn))):
        if fo[i][2] != fn[i][2]:
            # where did it first diverge?
            a, b = fo[i][3], fn[i][3]
            k = next((j for j in range(min(len(a), len(b))) if a[j] != b[j]),
                     min(len(a), len(b)))
            changed.append((i, fo[i][0], fn[i][0], len(a), len(b), k,
                            fo[i][1] + k * 4, fn[i][1] + k * 4))
    print(f"\nsemantically changed functions: {len(changed)} "
          f"(was {abs(len(fo) - len(fn))} count difference)")
    print(f"{'#':>5} {'old VA':>18} {'new VA':>18} {'ins':>9}  first diff")
    for i, ova, nva, la, lb, k, ooff, noff in changed[:args.max]:
        print(f"{i:5d} {ova:#18x} {nva:#18x} {la:4d}/{lb:<4d} at ins {k} "
              f"(old +{ooff:#x}, new +{noff:#x})")

    if args.show:
        for i, ova, nva, la, lb, k, _o, _n in changed[:args.show]:
            print(f"\n=== function #{i}  old {ova:#x}  new {nva:#x}")
            a, b = fo[i][3], fn[i][3]
            lo2, hi2 = max(0, k - 8), min(max(len(a), len(b)), k + 12)
            for j in range(lo2, hi2):
                x = a[j] if j < len(a) else "(none)"
                y = b[j] if j < len(b) else "(none)"
                mark = "  " if x == y else "!!"
                print(f" {mark} {j:4d}  old: {x:38s} new: {y}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
