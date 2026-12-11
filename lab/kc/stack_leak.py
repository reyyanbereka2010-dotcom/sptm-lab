#!/usr/bin/env python3
"""G14 decisive test -- uninitialised-stack `copyout` leak coverage.

Question: at a `copyout(stack_buf, user, len)` site, are all `len` bytes of the
kernel *stack* source written before the copy?  A byte that is never written (on
any path) and is not covered by a call taking a stack pointer is a stack
info-leak -- a real kernel-memory-disclosure primitive.

Method (sound-by-over-approximation, reports must be hand-verified):
  1. Restrict to `copyout` sites whose kernel source `x0` is a constant stack
     address (`mov x0, sp` -> off 0, or `add x0, sp, #k` -> off k), and whose
     length `x2` constant-propagates to an integer `L`.  Symbolic lengths are
     left undecided (the honest limit).
  2. Collect the *whole-function union* of bytes written by direct stores whose
     destination resolves to a constant `sp+offset` (str/stp/stur/... incl. FP
     regs, plus writes through a register known to hold `sp+const`).  The union
     is path-independent: a byte absent from it is unwritten on *every* path.
  3. Conservative call-coverage: any call that receives a register holding a
     constant `sp+const` pointer marks `[c, +inf)` as "possibly written", so a
     helper that fills the buffer suppresses the site (bias: no false leak).
  4. If some byte of `[off, off+L)` is neither written nor call-covered -> the
     site is a **candidate**.  Every candidate is re-checked in disassembly.

This is deliberately conservative: it can *miss* leaks (helper-filled buffers,
symbolic lengths) but must not *invent* them.  Per docs/GREY_AREAS.md a grey
claim never sits between OPEN and CLOSED, so candidates are verified by hand
before any statement is made.
"""
import argparse
import json
import sys

import capstone

sys.path.insert(0, "lab/kc")
import alloc_undersize as A  # noqa: E402

if __name__ == "__main__":
    pass  # import guard for tooling that imports this module


KERNEL = A.KERNEL
COPYOUT = A.COPYOUT
M64 = (1 << 64) - 1
MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = True
WA = capstone.CS_AC_WRITE

LOADW = {"ldr": 8, "ldrb": 1, "ldrh": 2, "ldrsb": 1, "ldrsh": 2, "ldrsw": 4,
         "ldur": 8, "ldurb": 1, "ldurh": 2, "ldursw": 4}
STOREW = {"str": 8, "strb": 1, "strh": 2, "stur": 8, "sturb": 1, "sturh": 2,
          "sturq": 16, "st1": 0}
PAIRW = {"stp": 16, "stnp": 16}


def canon(r):
    if r == "wsp":
        return "sp"
    if r == "wzr":
        return "xzr"
    if r == "fp":
        return "x29"
    if len(r) >= 2 and r[0] == "w" and r[1:].isdigit():
        return "x" + r[1:]
    return r


def reg_width(name, mnem):
    """Byte width of a store of `name` under store mnemonic `mnem`."""
    if mnem in PAIRW:
        return 8  # each reg of an stp; 2 regs -> 16
    if name.startswith("x") or name.startswith("d"):
        return 8
    if name.startswith("w") or name.startswith("s"):
        return 4
    if name.startswith("h"):
        return 2
    if name.startswith("b"):
        return 1
    if name.startswith("q"):
        return 16
    return 0


def analyze_function(data, regions, fstart, site):
    """Return (src_off, length, written_set, call_covered_from, notes,
    len_desc)."""
    fo = A.v2f(regions, fstart)
    if fo is None:
        return None
    buf = data[fo:fo + (site - fstart) + 4]
    C = {}        # reg -> constant int
    SP = {}       # reg -> constant offset from sp
    D = {}        # reg -> text of its last defining instruction (for triage)
    written = set()
    call_cover = []   # list of offsets c: [c, +inf) considered possibly written
    sp_changed_after_prologue = None
    sp_mods = 0          # explicit `sp <- sp +- imm` seen; the 1st is the prologue
    notes = []

    def setmem(off, width):
        for b in range(width):
            written.add(off + b)

    for ins in MD.disasm(buf, fstart):
        if ins.address >= site:
            break
        m = ins.mnemonic
        ops = ins.operands
        # ---- keep post-prologue sp constant ------------------------------
        if m in ("sub", "add") and ops and ops[0].type == capstone.arm64.ARM64_OP_REG \
                and ins.reg_name(ops[0].reg) == "sp" \
                and len(ops) >= 2 and ops[1].type == capstone.arm64.ARM64_OP_REG \
                and ins.reg_name(ops[1].reg) == "sp":
            sp_mods += 1
            if sp_mods >= 2 and sp_changed_after_prologue is None:
                sp_changed_after_prologue = ins.address
            continue

        # ---- calls ------------------------------------------------------
        if m in ("bl", "blr", "b", "br") and not (
                m == "b" and ops and ops[0].type == capstone.arm64.ARM64_OP_IMM
                and 0 < ops[0].imm < (1 << 63)):
            pass
        if m == "bl" or m == "blr":
            for i in range(8):
                r = "x%d" % i
                if r in SP:
                    call_cover.append(SP[r])
            for i in range(19):
                C.pop("x%d" % i, None)
                SP.pop("x%d" % i, None)
            continue

        # ---- direct store ----------------------------------------------
        if m in STOREW or m in PAIRW:
            # operand 0 = data reg(s), operand 1 = memory
            memop = None
            dataregs = []
            for op in ops:
                if op.type == capstone.arm64.ARM64_OP_MEM:
                    memop = op
                elif op.type == capstone.arm64.ARM64_OP_REG:
                    dataregs.append(ins.reg_name(op.reg))
            if memop is not None:
                base = ins.reg_name(memop.mem.base) if memop.mem.base else None
                boff = 0
                if base == "sp":
                    boff = 0
                elif base and canon(base) in SP:
                    boff = SP[canon(base)]
                else:
                    boff = None
                if boff is not None:
                    disp = memop.mem.disp or 0
                    doff = boff + disp
                    if m in PAIRW:
                        w = reg_width(dataregs[0] if dataregs else "x0", "str")
                        setmem(doff, w)
                        setmem(doff + w, w)
                    else:
                        w = reg_width(dataregs[0] if dataregs else "x0", m)
                        setmem(doff, w)
            # a store also clobbers nothing of interest; fall through to defs
        # ---- register definitions (const / sp-offset tracking) ----------
        R = None
        for op in ops:
            if op.type == capstone.arm64.ARM64_OP_REG and (op.access & WA):
                R = canon(ins.reg_name(op.reg))
                break
        if R is None:
            continue
        # default: drop knowledge
        C.pop(R, None)
        SP.pop(R, None)
        D[R] = "%s %s" % (m, ins.op_str)
        if R == "sp":
            continue
        if m in ("mov", "movz") and len(ops) >= 2 and ops[1].type == capstone.arm64.ARM64_OP_IMM:
            if m == "movz" and len(ops) >= 4 and ops[2].type == capstone.arm64.ARM64_OP_IMM:
                sh = ops[2].imm & 0x3f
                C[R] = (ops[1].imm << sh) & M64
            else:
                C[R] = ops[1].imm & M64
        elif m == "movk" and len(ops) >= 2 and ops[1].type == capstone.arm64.ARM64_OP_IMM and len(ops) >= 4:
            sh = ops[2].imm & 0x3f
            C[R] = ((C.get(R, 0) & ~(0xFFFF << sh)) | ((ops[1].imm & 0xFFFF) << sh)) & M64
        elif m == "mov" and len(ops) >= 2 and ops[1].type == capstone.arm64.ARM64_OP_REG:
            s = canon(ins.reg_name(ops[1].reg))
            if s in C:
                C[R] = C[s]
            if s in SP:
                SP[R] = SP[s]
        elif m == "add" and len(ops) >= 3:
            a, b = ops[1], ops[2]
            if a.type == capstone.arm64.ARM64_OP_REG and ins.reg_name(a.reg) == "sp" \
                    and b.type == capstone.arm64.ARM64_OP_IMM:
                SP[R] = b.imm
            elif a.type == capstone.arm64.ARM64_OP_REG and b.type == capstone.arm64.ARM64_OP_IMM:
                s = canon(ins.reg_name(a.reg))
                if s in C:
                    C[R] = (C[s] + b.imm) & M64
                elif s in SP:
                    SP[R] = SP[s] + b.imm
                elif s == "sp":
                    SP[R] = b.imm
        elif m == "sub" and len(ops) >= 3 and ops[1].type == capstone.arm64.ARM64_OP_REG \
                and ops[2].type == capstone.arm64.ARM64_OP_IMM:
            s = canon(ins.reg_name(ops[1].reg))
            if s in C:
                C[R] = (C[s] - ops[2].imm) & M64
            elif s in SP:
                SP[R] = SP[s] - ops[2].imm
        elif m == "lsl" and len(ops) >= 3 and ops[2].type == capstone.arm64.ARM64_OP_IMM:
            s = canon(ins.reg_name(ops[1].reg))
            if s in C:
                C[R] = (C[s] << ops[2].imm) & M64
        elif m == "ubfiz" and len(ops) >= 4 and ops[2].type == capstone.arm64.ARM64_OP_IMM \
                and ops[3].type == capstone.arm64.ARM64_OP_IMM:
            s = canon(ins.reg_name(ops[1].reg))
            if s in C:
                masked = C[s] & ((1 << ops[3].imm) - 1)
                C[R] = (masked << ops[2].imm) & M64
        elif m == "and" and len(ops) >= 3 and ops[2].type == capstone.arm64.ARM64_OP_IMM:
            s = canon(ins.reg_name(ops[1].reg))
            if s in C:
                C[R] = C[s] & ops[2].imm
        # ldr/others: unknown -> already dropped

    src_off = SP.get("x0")
    length = C.get("x2")
    if length is not None:
        len_desc = "const:%#x" % length
    else:
        len_desc = D.get("x2") or "entry/undefined"
    return (src_off, length, written, call_cover, sp_changed_after_prologue,
            notes, len_desc)


def kext_of(regions, va):
    for f0, f1, va0, kn, sn in regions:
        if va0 <= va < va0 + (f1 - f0):
            return kn
    return "?"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kernel", default=KERNEL)
    ap.add_argument("--json", default=None)
    a = ap.parse_args()

    data = open(a.kernel, "rb").read()
    regions = A.kext_regions(data)
    idx = A.build_index(data, regions)
    sites = sorted(idx.get(COPYOUT, []))
    print(f"kernel         : {a.kernel}")
    print(f"copyout        : {COPYOUT:#x}")
    print(f"copyout sites  : {len(sites)}")

    stack_sites = 0
    const_len_sites = 0
    undecided = 0
    skipped_sp = 0
    clean = 0
    clean_direct = 0
    clean_via_call = 0
    sites_with_calls_on_stack = 0
    candidates = []
    rows = []
    for cva in sites:
        fs = A.func_start(data, regions, cva)
        if fs is None:
            continue
        r = analyze_function(data, regions, fs, cva)
        if not r:
            continue
        src_off, length, written, call_cover, sp_moved, _n, len_desc = r
        if src_off is None:
            continue
        stack_sites += 1
        row = {"site": hex(cva), "func": hex(fs),
               "kext": kext_of(regions, cva), "len_desc": len_desc,
               "src_off": src_off}
        if length is None or length <= 0 or length > 0x4000:
            undecided += 1
            row["verdict"] = "undecided-length"
            rows.append(row)
            continue
        row["length"] = length
        const_len_sites += 1
        if sp_moved is not None:
            skipped_sp += 1
            row["verdict"] = "sp-moved"
            rows.append(row)
            continue
        lo, hi = src_off, src_off + length
        missing = [b for b in range(lo, hi) if b not in written]
        if call_cover:
            sites_with_calls_on_stack += 1
        if not missing:
            clean += 1
            clean_direct += 1
            row["verdict"] = "clean-direct"
            rows.append(row)
            continue
        # call-coverage: any helper taking a stack pointer at/below the hole
        uncovered = [b for b in missing if not any(c <= b for c in call_cover)]
        if not uncovered:
            clean += 1
            clean_via_call += 1
            row["verdict"] = "clean-via-call"
            rows.append(row)
            continue
        row["verdict"] = "candidate"
        row["missing"] = [hex(b) for b in uncovered]
        rows.append(row)
        candidates.append({
            "copyout": hex(cva), "func": hex(fs),
            "src_off": src_off, "length": length,
            "missing": [hex(b) for b in uncovered],
        })

    print(f"\nstack-source sites                      : {stack_sites}")
    print(f"  of those, constant length (decidable) : {const_len_sites}")
    print(f"  of those, length not constant         : {undecided}")
    print(f"  skipped (sp moved mid-function)       : {skipped_sp}")
    print(f"  fully written by direct stores        : {clean_direct}")
    print(f"  clean only via call-coverage          : {clean_via_call}")
    print(f"  (sites where a call received a stack pointer: {sites_with_calls_on_stack})")
    print(f"  CANDIDATE leaks (unwritten bytes)     : {len(candidates)}")
    for c in candidates:
        print(f"    {c['copyout']}  func {c['func']}  src=sp+{c['src_off']:#x} "
              f"len={c['length']:#x}  missing={c['missing']}")

    if a.json:
        json.dump({"copyout": hex(COPYOUT), "sites": len(sites),
                   "stack_sites": stack_sites,
                   "const_len_sites": const_len_sites,
                   "undecided_len": undecided, "skipped_sp": skipped_sp,
                   "clean": clean, "clean_direct": clean_direct,
                   "clean_via_call": clean_via_call,
                   "sites_with_calls_on_stack": sites_with_calls_on_stack,
                   "candidates": candidates,
                   "rows": rows},
                  open(a.json, "w"), indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
