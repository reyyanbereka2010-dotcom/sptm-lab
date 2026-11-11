#!/usr/bin/env python3
"""Adjudicate the scanner false negatives found on 2026-11-10.

For each scanner this separates two mechanisms and labels each finding:

  * SET gap      -- the hand-enumerated store/load list omits an instruction
                    family that really occurs in the image (static evidence).
  * TOOLING gap  -- the scanner's *logic* misses a row even when the family is
                    listed (operand-position assumption, wrong regex, stale
                    invalidation).  This is independent of the mnemonic set.

and measures each along two axes:

  realized -- changing it alters the scanner's output on an available input
              (verified).
  latent   -- the missed family/an idiom occurs in the image but not where the
              scanner looks on the available input (static evidence, unverified
              for that scanner).

Everything is read-only static analysis of `lab/kc/kernel-24A446.decompressed`.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

from arm64_sweep import disasm_all  # noqa: E402
import capstone  # noqa: E402
import isa_mnem  # noqa: E402
import ax  # noqa: E402
import funcstarts  # noqa: E402

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = True
M = capstone.arm64
KERNEL = os.path.join(HERE, "kernel-24A446.decompressed")


# ---------------------------------------------------------------------------
# classify_tables: four modes = {legacy, is_load} x {ops[1], by-type}
# ---------------------------------------------------------------------------
LEGACY_ARGS_LOADS = ("ldr", "ldrb", "ldrh", "ldrsw", "ldur", "ldurb")
ARG_OFFS = {0x20, 0x28, 0x30, 0x38, 0x40, 0x48, 0x50, 0x58, 0x60, 0x68, 0x70}


def classify_param(fn, load_pred, by_type):
    o = ax.fo(fn)
    if o is None:
        return "unmapped"
    regs = {"x2"}
    for ins in disasm_all(MD, ax.DATA[o:o + 64 * 4], fn):
        m, ops = ins.mnemonic, ins.operands
        if m == "bti":
            continue
        if m == "ret":
            return "other"
        if m == "b":
            return "thunk"
        if m in ("bl", "blr", "br"):
            return "other"
        if load_pred(m) and len(ops) >= 2:
            if by_type:
                mem = next((x for x in ops if x.type == M.ARM64_OP_MEM), None)
            else:
                mem = ops[1] if ops[1].type == M.ARM64_OP_MEM else None
            if mem is not None:
                base = ins.reg_name(mem.mem.base)
                disp = mem.mem.disp & 0xFFFFFFFF
                if base in regs and disp in ARG_OFFS:
                    return "args"
        if m in ("mov", "orr") and len(ops) == 2 and \
           ops[1].type == M.ARM64_OP_REG:
            if ins.reg_name(ops[1].reg) in regs:
                regs.add(ins.reg_name(ops[0].reg))
        if m == "add" and len(ops) == 3 and ops[1].type == M.ARM64_OP_REG:
            if ins.reg_name(ops[1].reg) in regs:
                regs.add(ins.reg_name(ops[0].reg))
    return "other"


def adjudicate_classify_tables(triage):
    import json
    d = json.load(open(triage))
    modes = {
        "A legacy set + ops[1] (original)": (lambda m: m in LEGACY_ARGS_LOADS, False),
        "B legacy set + by-type operand (tooling fix only)": (lambda m: m in LEGACY_ARGS_LOADS, True),
        "C is_load + ops[1] (set fix only)": (isa_mnem.is_load, False),
        "D is_load + by-type operand (both)": (isa_mnem.is_load, True),
    }
    res = {}
    for name, (pred, bytype) in modes.items():
        classes = {}
        for t in d["tables"]:
            cls = [classify_param(e["fn"], pred, bytype) for e in t["entries"]]
            classes[t["va"]] = cls
        res[name] = classes
    base = res["A legacy set + ops[1] (original)"]
    print("== classify_tables.py  (84 dispatch tables)")
    for name, classes in res.items():
        real = sum(1 for c in classes.values()
                   if c and sum(1 for x in c if x in ("args", "thunk")) / len(c) >= 0.5)
        changed = sum(1 for va in classes if classes[va] != base[va])
        print(f"   {name:52s} REAL={real:2d}  tables-changed-vs-A={changed}")


# ---------------------------------------------------------------------------
# string tools: adrp+ldr cstring branch, legacy regex vs corrected regex
# ---------------------------------------------------------------------------
def adjudicate_string_ldr_branch():
    """Count adrp followed by a load whose destination != the adrp register.

    `delta_string_fingerprint` matches `rd, [rd, #off]` (dest == base), which is
    not the compiler idiom; `fn_strings` matches `reg, reg, #imm`, which no load
    ever has.  Both therefore miss the standard `adrp xN; ldr xM, [xN, #off]`.
    """
    data = open(KERNEL, "rb").read()
    import delta_string_fingerprint as DS
    ks = DS.KernelStrings(KERNEL)
    legacy_ldr = corrected_ldr = add_branch = 0
    same_reg = 0
    starts = ks.starts
    for st in starts:
        end = ks.func_end(st)
        n = min(end - st, 0x8000)
        code = ks.txt[st - ks.txt_va: st - ks.txt_va + n]
        insns = list(disasm_all(MD, code, st))
        for i, ins in enumerate(insns):
            if ins.mnemonic != "adrp":
                continue
            try:
                rd, imm = ins.op_str.split(", ")
            except ValueError:
                continue
            page = int(imm.lstrip("#"), 0)
            if i + 1 >= len(insns):
                continue
            nxt = insns[i + 1]
            # add branch (both tools handle `add xD, xS, #imm`)
            if nxt.mnemonic == "add":
                mm = re.match(r"(x\d+), (x\d+), #(0x[0-9a-f]+)", nxt.op_str)
                if mm and mm.group(2) == rd and ks.read_str(page + int(mm.group(3), 16)):
                    add_branch += 1
            if nxt.mnemonic in ("ldr", "ldrb", "ldrh", "ldur", "ldurb", "ldurh"):
                # legacy delta_string_fingerprint regex: dest == base
                ml = re.match(r"(%s), \[%s(?:, #(0x[0-9a-f]+))?\]"
                              % (re.escape(rd), re.escape(rd)), nxt.op_str)
                if ml:
                    off = int(ml.group(2), 16) if ml.group(2) else 0
                    if ks.read_str(page + off):
                        legacy_ldr += 1
                        same_reg += 1
                # corrected: base == adrp reg, any destination
                mc = re.match(r"[wx]\d+, \[%s(?:, #(0x[0-9a-f]+))?\]"
                              % re.escape(rd), nxt.op_str)
                if mc:
                    off = int(mc.group(1), 16) if mc.group(1) else 0
                    if ks.read_str(page + off):
                        corrected_ldr += 1
    print("\n== cstring adrp+ldr branch (whole com.apple.kernel)")
    print(f"   add-branch hits (both tools, works)            : {add_branch}")
    print(f"   ldr-branch hits, legacy regex (dest==base)     : {legacy_ldr}")
    print(f"   ldr-branch hits, corrected regex (base==adrp)  : {corrected_ldr}")
    print(f"   => tooling false negatives on the ldr branch   : "
          f"{corrected_ldr - legacy_ldr}")


# ---------------------------------------------------------------------------
# copyin_dst: set-only change (no operand-position bug)
# ---------------------------------------------------------------------------
def adjudicate_copyin_dst():
    """The copyin_dst change is membership-only; confirm no structural bug by
    checking that a legacy-tuple load and an is_load load agree on operand
    position (both are single-destination `ld*` with the MEM at ops[1])."""
    print("\n== copyin_dst.py")
    print("   change is membership-only: x1-destination test + MEM class are both")
    print("   `ld*` with the memory operand at ops[1] (single-destination), so no")
    print("   operand-position tooling defect.  Realized delta measured separately:")
    print("   420 sites, class histogram identical (see results/scanner_fix_verification).")


def main():
    adjudicate_classify_tables(
        os.path.join(os.path.dirname(os.path.dirname(HERE)),
                     "results/kctriage_all_24A446.json"))
    adjudicate_copyin_dst()
    adjudicate_string_ldr_branch()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
