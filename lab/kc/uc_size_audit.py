#!/usr/bin/env python3
"""Exhaustive size-conformance audit of a 2022-style (0x28-byte) app user-client
dispatch table.

Motivation.  Items 130/131 audited *sampled* handlers of
IOSurfaceRootUserClient and left the fixed-size majority unaudited.  The
dispatcher guarantees, per entry, that the caller-provided sizes equal the
declared `structureInputSize` / `structureOutputSize` (or that the entry is
`kIOUCVariableStructureSize == 0xffffffff`, in which case the handler must bound
itself).  So the only way a handler can write out of bounds is:

  A. it writes a constant offset >= the declared structure size, or
  B. it writes through a *user-derived* offset/index (scalarInput value or a
     size), i.e. an address-tainted store.

This tool decodes every entry of the table, takes the handler's exact extent
from LC_FUNCTION_STARTS, disassembles it, and reports exactly those two shapes.
import os
_HERE = os.path.dirname(os.path.abspath(__file__))
_REPO = os.path.dirname(os.path.dirname(_HERE))
Everything else (stores to `self+off`, to the stack, to a freshly allocated
buffer) is out of scope by construction and not flagged.

Usage:
  uc_size_audit.py <kext-name> <table-va> [--count 60] [--stride 0x28]
                   [--min-sel 0] [--max-sel 59] [--table B]
"""
import argparse
import bisect
import os
import struct
import sys

import capstone

_HERE = os.path.dirname(os.path.abspath(__file__))
_REPO = os.path.dirname(os.path.dirname(_HERE))
sys.path.insert(0, os.path.join(_REPO, 'lab'))
sys.path.insert(0, _HERE)

import uc_paths                                     # noqa: E402
import funcstarts                                   # noqa: E402
import isa_mnem                                     # noqa: E402
from dart_kext_analyze import find_fileset_entries  # noqa: E402
from arm64_sweep import disasm_all  # noqa: E402

DATA = os.path.join(_HERE, 'kernel-24A446.decompressed')
CHAIN_BASE = 0xfffffff007004000
VARIABLE = 0xffffffff
DBG = False

# IOExternalMethodArguments field -> source tag
ARG_SRC = {
    0x20: "SCIN",     # scalarInput (user u64 array)
    0x28: "SCINC",    # scalarInputCount
    0x30: "SIN",      # structureInput  (kernel copy of user bytes)
    0x38: "SINSZ",    # structureInputSize
    0x40: "SINDESC",  # structureInputDescriptor
    0x48: "SCOUT",    # scalarOutput
    0x50: "SCOUTC",   # scalarOutputCount
    0x58: "SOUT",     # structureOutput
    0x60: "SOUTSZ",   # structureOutputSize
    0x68: "SOUTDESC", # structureOutputDescriptor
}
USER_TAGS = set(ARG_SRC.values())

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = True

STORE = {"str", "strb", "strh", "stur", "sturb", "sturh", "stp", "stnp"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("kext")
    ap.add_argument("table", type=lambda s: int(s, 0))
    ap.add_argument("--count", type=int, default=60)
    ap.add_argument("--stride", type=lambda s: int(s, 0), default=0x28)
    ap.add_argument("--min-sel", type=int, default=0)
    ap.add_argument("--max-sel", type=int, default=59)
    ap.add_argument("--show-clean", action="store_true")
    ap.add_argument("--debug", action="store_true")
    args = ap.parse_args()
    global DBG
    DBG = args.debug

    data = open(DATA, "rb").read()
    regions = list(uc_paths.kext_regions(data))

    def fo(va):
        for f0, f1, v, kn, sn in regions:
            if v <= va < v + (f1 - f0):
                return f0 + (va - v)
        return None

    starts = []
    for _o, _vm, name in find_fileset_entries(data):
        if name == args.kext:
            try:
                _n, _b, s = funcstarts.decode(data, name)
            except SystemExit:
                s = []
            starts = sorted(s)
            break
    if not starts:
        sys.exit(f"no LC_FUNCTION_STARTS for {args.kext}")

    def extent(fn):
        i = bisect.bisect_right(starts, fn) - 1
        if i < 0:
            return None
        lo = starts[i]
        hi = starts[i + 1] if i + 1 < len(starts) else lo + 0x400
        return lo, hi

    taboff = fo(args.table)
    if taboff is None:
        sys.exit("table VA not in a kext region")

    rows = []
    for sel in range(args.count):
        e = data[taboff + sel * args.stride: taboff + sel * args.stride + args.stride]
        fn, siC, stS, soC, stO = struct.unpack_from("<QIIII", e, 0)
        fnva = (fn & 0xFFFFFFFF) + CHAIN_BASE
        rows.append((sel, fnva, siC, stS, soC, stO))

    total_flagged = 0
    seen = {}
    for sel, fnva, siC, stS, soC, stO in rows:
        if not (args.min_sel <= sel <= args.max_sel):
            continue
        key = (fnva, stS, stO)
        if key in seen:
            tag = f"  (same handler as sel {seen[key]})"
            if not args.show_clean:
                print(f"sel {sel:2d} fn={fnva:#x} siC={siC} stS={stS:#x} soC={soC} stO={stO:#x}{tag}")
            continue
        seen[key] = sel
        flagged = audit(fnva, extent, fo, data, stS, stO, siC, soC)
        total_flagged += len(flagged)
        head = f"sel {sel:2d} fn={fnva:#x} siC={siC} stS={stS:#x} soC={soC} stO={stO:#x}"
        if flagged:
            print(f"\n{head}   <<< {len(flagged)} candidate(s)")
            for ln in flagged:
                print("    " + ln)
        elif args.show_clean:
            print(f"{head}   clean")

    print(f"\n== total candidates: {total_flagged}")


def audit(fnva, extent, fo, data, stS, stO, siC, soC):
    ex = extent(fnva)
    if not ex:
        return ["NO EXTENT (LC_FUNCTION_STARTS miss)"]
    lo, hi = ex
    n = min(hi - lo, 0x800)
    o = fo(lo)
    insns = list(disasm_all(MD, data[o:o + n], lo))

    # reg -> (tag, const_offset or None)
    st = {}

    def get(r):
        return st.get(r, (None, 0))

    def set_src(r, tag):
        st[r] = (tag, 0)

    def clear(r):
        st[r] = (None, 0)

    # handler ABI: (x0=self, x1=reference, x2=IOExternalMethodArguments*)
    out = []
    args_reg = "x2"
    for ins in insns:
        m, ops = ins.mnemonic, ins.operands

        # ---- loads from the arguments struct ----
        if m in ("ldr", "ldur", "ldrb", "ldrh", "ldrsw", "ldp") and ops and ops[0].type == capstone.arm64.ARM64_OP_REG:
            mem = ops[-1]
            if mem.type == capstone.arm64.ARM64_OP_MEM and mem.mem.base != 0:
                base = ins.reg_name(mem.mem.base)
                off = mem.mem.disp
                if base == args_reg and off in ARG_SRC:
                    dst = ins.reg_name(ops[0].reg)
                    set_src(dst, ARG_SRC[off])
                    if m == "ldp":
                        set_src(ins.reg_name(ops[1].reg), ARG_SRC[off] + "+8")
                    continue
                if base == args_reg:
                    clear(ins.reg_name(ops[0].reg))
                    continue
                # load through a user pointer -> result no longer user-derived
                if get(base)[0] in USER_TAGS:
                    clear(ins.reg_name(ops[0].reg))
                    continue

        # ---- address arithmetic on tainted regs ----
        if m in ("mov", "movz", "movk") and ops:
            if m == "mov" and len(ops) == 2 and ops[1].type == capstone.arm64.ARM64_OP_REG:
                src = ins.reg_name(ops[1].reg)
                st[ins.reg_name(ops[0].reg)] = get(src)
                continue
            if ops[0].type == capstone.arm64.ARM64_OP_REG:
                clear(ins.reg_name(ops[0].reg))
                continue
        if m in ("add", "sub", "adds", "subs") and len(ops) == 3 and ops[0].type == capstone.arm64.ARM64_OP_REG:
            dst = ins.reg_name(ops[0].reg)
            if ops[1].type == capstone.arm64.ARM64_OP_REG:
                tag, o0 = get(ins.reg_name(ops[1].reg))
                if ops[2].type == capstone.arm64.ARM64_OP_IMM:
                    imm = ops[2].imm * (-1 if m.startswith("sub") else 1)
                    st[dst] = (tag, (o0 + imm) if (tag and o0 is not None) else None)
                else:
                    st[dst] = (tag, None)
                continue
        if m in ("lsl", "lsr", "asr", "and", "orr", "eor", "mul", "madd", "umull", "sxtw", "uxtw", "ubfx", "sbfx") and ops:
            if ops[0].type == capstone.arm64.ARM64_OP_REG:
                dst = ins.reg_name(ops[0].reg)
                tags = set()
                for op in ops[1:]:
                    if op.type == capstone.arm64.ARM64_OP_REG:
                        t = get(ins.reg_name(op.reg))[0]
                        if t:
                            tags.add(t)
                st[dst] = (min(tags) if tags else None, None)
                continue

        # ---- stores ----
        if isa_mnem.is_store(m) and ops:
            mem = next((op for op in ops
                        if op.type == capstone.arm64.ARM64_OP_MEM), None)
            if mem is None:
                continue
            base = ins.reg_name(mem.mem.base) if mem.mem.base else None
            idx = ins.reg_name(mem.mem.index) if mem.mem.index else None
            btag, boff = get(base) if base else (None, None)
            bsize = stS if btag == "SIN" else stO if btag == "SOUT" else None
            declared = bsize
            disp = mem.mem.disp
            # bytes touched by this store
            def _rsz(op):
                nm = ins.reg_name(op.reg) if op.type == capstone.arm64.ARM64_OP_REG else ""
                if nm.startswith("w") or nm.startswith("s"):
                    return 4
                if nm.startswith("b"):
                    return 1
                if nm.startswith("h"):
                    return 2
                if nm.startswith("q"):
                    return 16
                if nm.startswith("d"):
                    return 8
                return 8
            if m.endswith("b") or m in ("sturb",):
                asz = 1
            elif m.endswith("h") or m in ("sturh",):
                asz = 2
            elif m in ("stp", "stnp", "stxp", "stlxp"):
                regs = [op for op in ops
                        if op.type == capstone.arm64.ARM64_OP_REG]
                asz = sum(_rsz(r) for r in regs[:2]) or 16
            else:
                asz = _rsz(ops[0]) if ops[0].type == capstone.arm64.ARM64_OP_REG else 8
            why = None
            if btag in ("SIN", "SOUT"):
                if btag in USER_TAGS and declared != VARIABLE and declared is not None:
                    if boff is not None and boff + disp + asz > declared:
                        why = f"write ends at {boff+disp+asz:#x} > declared {declared:#x}"
                    elif boff is None:
                        why = "unknown-const offset into args buffer"
            if idx:
                itag, _ = get(idx)
                if itag:
                    why = f"user-derived index {idx} from {itag}"
            else:
                for op in ops[:-1]:
                    if op.type == capstone.arm64.ARM64_OP_REG:
                        r = ins.reg_name(op.reg)
                        t, o0 = get(r)
                        if t in ("SCIN", "SCINC", "SINSZ", "SOUTSZ", "SCIN+8", "SINSZ+8", "SOUTSZ+8"):
                            if btag in ("SIN", "SOUT"):
                                why = f"value stored ({r} from {t}) into {btag}"
            if DBG:
                out.append(f"STORE {ins.address:#x} {m} {ins.op_str} base={base}:{btag} off={boff} disp={disp:#x} idx={idx} decl={declared} -> {why}")
            elif why:
                out.append(f"{ins.address:#x}  {m} {ins.op_str}   [{why}]")
    return out


if __name__ == "__main__":
    main()
