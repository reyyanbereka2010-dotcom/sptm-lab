#!/usr/bin/env python3
"""Classify the DESTINATION (x1) of every `bl copyin` in the 24A446 kernelcache.

Why.  STATUS 101 classified all 416 `bl copyin` destinations but only audited
the 25 that had a *stack* destination with a non-constant length.  The ~126
non-stack destinations -- "mem" (a pointer fetched from memory) and "reg" (a
register carried in) -- were asserted to be "heap/pool destinations reached
through a pointer, not raw user length into a fixed object" and never
inspected.  That is exactly where a `copyin(<user src>, <kernel dst>, len)`
with a user-influenced `dst` -- a kernel *write* primitive -- would hide.

This tool walks the basic block(s) before each call site inside the enclosing
function, tracks the value in x1 with a small symbolic tag, and reports

    STACK   x1 = sp/fp +/- imm                      (always safe)
    ALLOC   x1 = return of a `bl` just before       (fresh buffer)
    GLOBAL  x1 = adrp+add of a data section         (fixed kernel object)
    MEM     x1 = ldr/ldp from memory                (src of the write is a
                                                     pointer read from memory
                                                     -> the interesting class)
    ARG      x1 = an argument register (x0..x7) never redefined
    LIT     x1 = movz/movk/mov immediate
    UNKNOWN

Usage:
  copyin_dst.py [--kext NAME] [--class MEM,ARG] [--ctx N] [--all]
"""
_REPO = __import__("os").path.dirname(__import__("os").path.dirname(__import__("os").path.dirname(__import__("os").path.abspath(__file__))))
__import__('sys').path.append(__import__('os').path.dirname(__import__('os').path.dirname(__import__('os').path.abspath(__file__))))
from arm64_sweep import disasm_all  # noqa: E402
import argparse
import struct
import sys

from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN
from capstone.arm64 import ARM64_OP_MEM

sys.path.insert(0, _REPO + "/lab")
sys.path.insert(0, _REPO + "/lab/kc")

from kext_callers import kext_regions, va_of  # noqa: E402
import isa_mnem  # noqa: E402

KERNEL = _REPO + "/lab/kc/kernel-24A446.decompressed"
COPYIN = 0xFFFF_FFF0_0A3A_CEC0
BTI_C = 0xD503245F

# Non-memory instructions whose first operand is the destination register.
# Memory destinations are taken from isa_mnem so the pair/ordered forms the old
# tuple omitted (ldp, ldurh, ldxr, ldap...) are no longer mis-tagged as REGDEF.
_REG_WRITERS = ("mov", "movz", "movk", "movn", "adr", "adrp", "sub", "add",
                "orr", "and", "lsl", "lsr", "asr", "mvn")


def load():
    data = open(KERNEL, "rb").read()
    regions = kext_regions(data)
    return data, regions


def voff(regions, va):
    for f0, f1, va0, kn, sn in regions:
        if va0 <= va < va0 + (f1 - f0):
            return f0 + (va - va0), kn, sn
    return None, None, None


def text_regions(regions, kext=None):
    out = []
    for f0, f1, va, kn, sn in regions:
        if not sn.endswith("__text"):
            continue
        if kext and kext not in kn:
            continue
        out.append((f0, f1, va, kn, sn))
    return out


_BL_INDEX_CACHE = {}


def _bl_index(data, regions):
    """target_va -> [caller_va] for direct `bl`/`b`, via the shared index.

    Delegates to `lab/kc/bl_callers.py` (the single implementation, also used by
    `ipc_port_callers.py`, `ipc_port_plus0xc_trace.py` and `verify_ghidra_leads.py`)
    so the map cannot drift between tools.  A `bl` (`0x94000000 | imm26`) and an
    unconditional `b` (`0x14000000 | imm26`) are fixed 4-byte opcodes, so the scan
    is pure arithmetic over the text bytes -- no disassembly, no cached resource.
    Conditional branches (b.cond / cbz / tbz) are not calls and are excluded.
    """
    key = id(data)
    if key not in _BL_INDEX_CACHE:
        from bl_callers import index as bl_index  # noqa: E402
        _BL_INDEX_CACHE[key] = bl_index(data, regions)
    return _BL_INDEX_CACHE[key]


def build_callers(data, regions, target, kext=None):
    """[(caller_va, kext)] for direct `bl`/`b` to target, inside __text."""
    idx = _bl_index(data, regions)
    out = []
    for cva in idx.get(target, []):
        _fo, kn, sn = voff(regions, cva)
        if kn is None or not (sn or "").endswith("__text"):
            continue
        if kext and kext not in kn:
            continue
        out.append((cva, kn))
    return out


_STARTS_CACHE = {}


def _starts_for(data, kext):
    """Authoritative function starts for `kext` from LC_FUNCTION_STARTS.

    The old implementation scanned backwards for the ARM64e `bti c` prologue.
    That heuristic is wrong twice over: (a) `bti c` also appears as an in-body
    branch-target landing pad, and (b) many arm64e functions begin with
    `pacibsp` and no `bti c` at all, so a call inside such a function gets
    attributed to the *previous* function and the classification window then
    contains another function's instructions.  Caught while verifying item
    137's MEM sites: the copyin at `0xa7377ac` was blamed on function
    `0xa735778` when it actually belongs to `0xa73718c` (a `pacibsp`-only
    start).  LC_FUNCTION_STARTS is exact.
    """
    if kext in _STARTS_CACHE:
        return _STARTS_CACHE[kext]
    try:
        from funcstarts import decode
        _nm, _base, starts = decode(data, kext)
        s = sorted(starts)
    except Exception:
        s = None
    _STARTS_CACHE[kext] = s
    return s


def func_start(data, regions, va, limit=0x20000):
    fo, kn, sn = voff(regions, va)
    if fo is None:
        return None
    starts = _starts_for(data, kn)
    if starts:
        import bisect
        i = bisect.bisect_right(starts, va) - 1
        if i >= 0:
            cand = starts[i]
            if va - cand < limit:
                v, _k, csn = va_of(regions, cand)
                if v is not None and csn == sn:
                    return v
    # Fallback: nearest preceding `bti c` (also accept `pacibsp`).
    PACIBSP = 0xD503237F
    for f in range(fo & ~3, max(0, fo - limit) - 1, -4):
        w = struct.unpack_from("<I", data, f)[0]
        if w in (BTI_C, PACIBSP):
            v, _k, csn = va_of(regions, f)
            if v is not None and csn.endswith("__text"):
                return v
    return None


def region_bytes(data, regions, va, n):
    fo, kn, sn = voff(regions, va)
    if fo is None:
        return b"", None, None
    return data[fo:fo + n], kn, sn


def _mem_base(ins):
    """Base register name of the (first) memory operand of `ins`."""
    for op in ins.operands:
        if op.type == ARM64_OP_MEM and op.mem.base:
            return ins.reg_name(op.mem.base)
    return None


def classify_call(data, regions, cs, call_va):
    """Disassemble the window before call_va and tag x1."""
    fs = func_start(data, regions, call_va)
    if fs is None:
        return "UNKNOWN", [], fs
    n = call_va - fs
    buf, kn, sn = region_bytes(data, regions, fs, n)
    if not buf:
        return "UNKNOWN", [], fs
    insns = list(disasm_all(cs, buf, fs))
    # keep only the last ~40 instructions before the call
    insns = insns[-48:]
    tag = "UNKNOWN"
    ctx = []
    for ins in insns:
        m, ops = ins.mnemonic, ins.op_str
        # writes to x1?
        first = ops.split(",")[0].strip() if ops else ""
        dst1 = first == "x1" and (isa_mnem.is_load(m) or m in _REG_WRITERS
                                  or m.startswith("csel"))
        if m == "bl":
            # return value in x0; if x1 follows from x0 we can't see it here
            tag = "UNKNOWN"
            ctx.append((ins.address, m, ops, None))
        elif dst1:
            r = ops.split(",")
            mb = None
            if isa_mnem.is_load(m):
                # A load into x1: the base decides whether the destination is
                # an object pointer (non-stack base, the real candidate class)
                # or just a stack slot holding a value.  `ldr x1,[sp,#imm]` is
                # NOT a user-influenced-destination signal; it used to be
                # lumped into MEM and inflated the candidate class.
                mb = _mem_base(ins)
                tag = "MEM-STACK" if mb in ("sp", "wsp", "x29", "w29", "fp") \
                    else "MEM-OBJ"
            elif m in ("adrp", "adr"):
                tag = "GLOBAL?"
            elif ops.startswith("x1, sp") or ", sp" in ops.split(",", 1)[1][:6]:
                tag = "STACK"
            elif ops.startswith("x1, x") and m in ("mov", "orr"):
                src = r[1].strip()
                # copy of a register; if it's an arg reg, tag ARG
                tag = "REG:" + src
            else:
                tag = "REGDEF"
            ctx.append((ins.address, m, ops, mb))
        else:
            ctx.append((ins.address, m, ops, None))
    return tag, ctx, fs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kext", default=None)
    ap.add_argument("--class", dest="cls", default=None,
                    help="filter comma list, e.g. MEM-OBJ,MEM-STACK,REG:*,ARG")
    ap.add_argument("--ctx", type=int, default=0)
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--json", default=None)
    a = ap.parse_args()

    data, regions = load()
    cs = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)
    cs.detail = True
    callers = build_callers(data, regions, COPYIN, a.kext)
    callers.sort()
    print(f"copyin call sites: {len(callers)}"
          + (f" in kexts matching {a.kext!r}" if a.kext else ""))
    from collections import Counter
    cnt = Counter()
    rows = []
    for i, (cva, kn) in enumerate(callers):
        tag, ctx, fs = classify_call(data, regions, cs, cva)
        rows.append((tag, cva, kn, fs, ctx))
        key = tag.split(":")[0] if tag.startswith("REG:") else tag
        cnt[key] += 1
    print("classes:", dict(cnt))
    print(f"MEM split: MEM-OBJ={cnt['MEM-OBJ']}  MEM-STACK={cnt['MEM-STACK']}"
          f"  (total MEM-shaped loads={cnt['MEM-OBJ'] + cnt['MEM-STACK']})")
    want = None
    if a.cls:
        want = set(x.strip() for x in a.cls.split(","))
    ver = 0
    out = []
    for tag, cva, kn, fs, ctx in rows:
        key = tag.split(":")[0] if tag.startswith("REG:") else tag
        if want and not (key in want or tag in want
                         or (key in ("MEM-OBJ", "MEM-STACK") and "MEM" in want)):
            continue
        ver += 1
        out.append({"tag": tag, "call_va": cva, "kext": kn,
                    "func": fs, "ctx": [(x[0], x[1], x[2], x[3]) for x in ctx]})
        print(f"\n[{tag}] {cva:#x}  {kn}  func {hex(fs) if fs else '?'}")
        if a.ctx:
            for addr, m, ops, mb in ctx[-a.ctx:]:
                b = f"   base={mb}" if mb else ""
                print(f"    {addr:#x}: {m} {ops}{b}")
        if a.limit and ver >= a.limit:
            break
    if a.json:
        import json
        json.dump(out, open(a.json, "w"), indent=1)
        print(f"\nwrote {a.json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
