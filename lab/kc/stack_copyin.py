#!/usr/bin/env python3
"""G15 decisive test -- `copyin` into a kernel *stack* buffer (write direction).

Question: at a `copyin(user_src, kernel_dst, len)` site whose kernel destination
`x1` is a stack address, can `len` exceed the space the function actually owns
there -- i.e. can the kernel write past its own frame into saved registers or the
return area?

This is the mirror image of `stack_leak.py` (G14): G14 asked whether `copyout`
*reads* uninitialised stack bytes; here the kernel *writes* `len` copies of
attacker-controlled bytes into a fixed stack slot.

Method (sound-by-over-approximation; every candidate is hand-verified):

  1. Enumerate `copyin` call sites and resolve `x1` (kernel destination) with
     CFG-aware *reaching definitions*, not a linear scan: a `mov xD, x0` after a
     call must resolve to the call return, never into an unrelated earlier
     definition of `x0`.

  2. All stack offsets are reported in **entry-sp coordinates**: every `sp`
     adjustment (`stp .., [sp, #-N]!`, `sub sp, sp, #N`, `add sp, sp, #N`) is
     folded into a per-program-point displacement, so `x29`-relative
     destinations (`sub x1, x29, #0x44`) land at the right place even when the
     frame pointer was taken before a later `sub sp`.

  3. The frame is split at the callee-saved region: `safe_top` is the entry-sp
     coordinate of the lowest callee-saved (x19-x28/x29/x30/d8-d15) store.
     A copy into `dst` must satisfy `dst + len <= safe_top`, otherwise it
     overwrites saved state or the return area.

  4. Symbolically evaluate `len` (`x2`) from its reaching definitions:
     constants, `csel` of constants, `add`/`sub` of constants.  Anything else is
     "symbolic" and left UNDECIDED -- never SAFE.

Deliberate bias: unknown lengths are reported UNDECIDED, never SAFE, and each
candidate is verified in disassembly before any claim is made
(docs/GREY_AREAS.md: no claim sits between OPEN and CLOSED).
"""
import argparse
import json
import sys
from collections import Counter

import capstone

sys.path.insert(0, "lab/kc")
import alloc_undersize as A  # noqa: E402

KERNEL = A.KERNEL
COPYIN = A.COPYIN
M64 = (1 << 64) - 1
MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = True
WA = capstone.CS_AC_WRITE
REG = capstone.arm64.ARM64_OP_REG
IMM = capstone.arm64.ARM64_OP_IMM
MEM = capstone.arm64.ARM64_OP_MEM

# capstone reports the read operand of these with the WRITE access flag
CMPLIKE = {"cmp", "cmn", "tst", "ccmp", "ccmn", "fcmp", "fcmpe"}
CALLS = {"bl", "blr", "blraa", "blraaz", "blrab", "blrabz"}
RETS = {"ret", "retab", "retaa", "retab"}
INDIRECT = {"br", "braa", "braaz", "brab", "brabz"}
CALLER_SAVED = {"x%d" % i for i in range(19)}
SAVED_REGS = {"x%d" % i for i in range(19, 29)} | {"x29", "x30"} | \
             {"d%d" % i for i in range(8, 16)} | {"v%d" % i for i in range(8, 16)}
STORES = {"str", "strb", "strh", "stur", "sturb", "sturh", "sturq", "stp",
          "stnp", "st1", "st2", "st3", "st4"}


def canon(r):
    if r == "wsp":
        return "sp"
    if r == "wzr":
        return "xzr"
    if r == "fp":
        return "x29"
    if r == "lr":
        return "x30"
    if len(r) >= 2 and r[0] == "w" and r[1:].isdigit():
        return "x" + r[1:]
    return r


def writes_reg(ins, reg):
    """True if `ins` defines `reg` (canonical name)."""
    if ins.mnemonic in CALLS and reg in CALLER_SAVED:
        return True
    if ins.mnemonic in CMPLIKE:
        return False
    for op in ins.operands:
        if op.type == REG and (op.access & WA) and canon(ins.reg_name(op.reg)) == reg:
            return True
    return False


def mem_op(ins):
    for op in ins.operands:
        if op.type == MEM:
            return op.mem
    return None


def branch_target(ins):
    """Immediate target of a direct branch, else None."""
    m = ins.mnemonic
    if m == "b" or m.startswith("b."):
        if ins.operands and ins.operands[0].type == IMM:
            return ins.operands[0].imm & M64
    elif m in ("cbz", "cbnz"):
        if len(ins.operands) > 1 and ins.operands[1].type == IMM:
            return ins.operands[1].imm & M64
    elif m in ("tbz", "tbnz"):
        if len(ins.operands) > 2 and ins.operands[2].type == IMM:
            return ins.operands[2].imm & M64
    return None


def is_prologue(ins_list, k):
    """True if ins_list[k] begins a function (bti c / pacibsp + frame setup)."""
    i = ins_list[k]
    if i.mnemonic == "bti":
        if i.op_str.strip() not in ("c", ""):
            return False
        return any(x.mnemonic in ("pacibsp", "sub", "stp", "mov", "str")
                   for x in ins_list[k + 1:k + 4])
    return i.mnemonic == "pacibsp"


class Func:
    """CFG, per-register reaching definitions and sp displacement."""

    def __init__(self, data, regions, fstart, limit=0x8000):
        self.fstart = fstart
        fo = A.v2f(regions, fstart)
        if fo is None:
            raise ValueError("unmapped function start")
        raw = list(MD.disasm(data[fo:fo + limit], fstart))
        seen_ret = False
        cut = len(raw)
        for k, i in enumerate(raw):
            if i.mnemonic in RETS or i.mnemonic in INDIRECT:
                seen_ret = True
                continue
            if seen_ret and is_prologue(raw, k):
                cut = k
                break
        self.ins = raw[:cut]
        if not self.ins:
            raise ValueError("empty function")
        self.end = self.ins[-1].address + self.ins[-1].size
        self.by_addr = {i.address: i for i in self.ins}
        self._build_blocks()
        self._sp_delta()
        self._rd = {}

    # ---- CFG ---------------------------------------------------------
    def _build_blocks(self):
        starts = {self.fstart}
        for i in self.ins:
            if i.mnemonic in RETS or i.mnemonic in INDIRECT:
                starts.add(i.address + i.size)
                continue
            t = branch_target(i)
            if t is not None:
                if self.fstart <= t < self.end:
                    starts.add(t)
                starts.add(i.address + i.size)
        self.blocks = []
        for i in self.ins:
            if i.address in starts or not self.blocks:
                self.blocks.append([])
            self.blocks[-1].append(i.address)
        self.block_of = {}
        for bi, b in enumerate(self.blocks):
            for a in b:
                self.block_of[a] = bi
        self.preds = [[] for _ in self.blocks]
        for bi in range(len(self.blocks)):
            for sb in self.succ(bi):
                self.preds[sb].append(bi)

    def succ(self, bi):
        b = self.blocks[bi]
        last = self.by_addr[b[-1]]
        m = last.mnemonic
        if m in RETS or m in INDIRECT:
            return []
        t = branch_target(last)
        out = []
        if t is not None and t in self.block_of:
            out.append(self.block_of[t])
        if m != "b":
            fall = b[-1] + last.size
            if fall in self.block_of:
                out.append(self.block_of[fall])
        return out

    # ---- sp displacement (entry-sp coordinates) ----------------------
    def _sp_delta(self):
        """Constant sp displacement per instruction, in entry-sp coordinates."""
        n = len(self.blocks)
        self.spd = {}
        IN = [None] * n
        OUT = [None] * n
        IN[0] = 0
        work = [0]
        queued = {0}
        guard = 0
        while work and guard < 20000:
            guard += 1
            bi = work.pop()
            queued.discard(bi)
            cur = 0 if bi == 0 else None
            if bi != 0:
                vals = {OUT[p] for p in self.preds[bi]}
                if len(vals) != 1:
                    continue
                cur = vals.pop()
                if cur is None:
                    continue
            d = cur
            for a in self.blocks[bi]:
                self.spd[a] = d
                d = self._sp_step(self.by_addr[a], d)
            if IN[bi] != cur or OUT[bi] != d:
                IN[bi] = cur
                OUT[bi] = d
                for sb in self.succ(bi):
                    if sb not in queued:
                        work.append(sb)
                        queued.add(sb)
        for i in self.ins:
            self.spd.setdefault(i.address, None)

    @staticmethod
    def _sp_step(ins, d):
        if d is None:
            return None
        m = ins.mnemonic
        ops = ins.operands
        if m in ("sub", "add") and len(ops) >= 3 and ops[0].type == REG \
                and ops[1].type == REG and ops[2].type == IMM \
                and canon(ins.reg_name(ops[0].reg)) == "sp" \
                and canon(ins.reg_name(ops[1].reg)) == "sp":
            k = ops[2].imm
            # the compiler emits large frames as `sub sp, sp, #1, lsl #12`
            # (capstone: imm=1 + a shift operand); fold the shift in, and refuse
            # (unknown) rather than guess for any non-LSL shift
            sh = getattr(ops[2], "shift", None)
            if sh and sh.type != 0:
                if sh.type != capstone.arm64.ARM64_SFT_LSL:
                    return None
                k = k << sh.value
            return d - k if m == "sub" else d + k
        mo = mem_op(ins)
        if mo is not None and mo.base and canon(ins.reg_name(mo.base)) == "sp" \
                and m in STORES and ins.op_str.endswith("!"):
            return d + mo.disp
        # any other write to sp (aligned/dynamic frame, `mov sp, xN`, ...) makes
        # the displacement unknown -- never silently keep the old value
        if m not in ("sub", "add"):
            for op in ops:
                if op.type == REG and (op.access & WA) \
                        and canon(ins.reg_name(op.reg)) == "sp":
                    return None
        return d

    def sp_at(self, addr):
        return self.spd.get(addr)

    # ---- reaching definitions ----------------------------------------
    def rd_at(self, addr, reg):
        if reg not in self._rd:
            self._solve(reg)
        IN, _ = self._rd[reg]
        bi = self.block_of[addr]
        cur = set(IN[bi])
        for a in self.blocks[bi]:
            if a >= addr:
                break
            if writes_reg(self.by_addr[a], reg):
                cur = {a}
        return cur

    def _solve(self, reg):
        n = len(self.blocks)
        entry = {("entry", reg)} if reg != "sp" else set()
        trans = []
        for bi in range(n):
            last = None
            for a in self.blocks[bi]:
                if writes_reg(self.by_addr[a], reg):
                    last = a
            trans.append(last)
        IN = [set() for _ in range(n)]
        OUT = [set() for _ in range(n)]
        work = list(range(n))
        queued = set(work)
        guard = 0
        while work and guard < 20000:
            guard += 1
            bi = work.pop()
            queued.discard(bi)
            if bi == 0:
                newin = set(entry)
            else:
                newin = set()
                for pb in self.preds[bi]:
                    newin |= OUT[pb]
            newout = {trans[bi]} if trans[bi] is not None else set(newin)
            if newin != IN[bi] or newout != OUT[bi]:
                IN[bi] = newin
                OUT[bi] = newout
                for sb in self.succ(bi):
                    if sb not in queued:
                        work.append(sb)
                        queued.add(sb)
        self._rd[reg] = (IN, OUT)

    # ---- symbolic evaluation ------------------------------------------
    def eval_reg(self, addr, reg, depth=0, seen=None):
        """(set[int] | None, description). None values => symbolic."""
        if seen is None:
            seen = set()
        if depth > 12:
            return None, "depth"
        if reg == "sp":
            d = self.sp_at(addr)
            return ({d} if d is not None else None), "sp"
        defs = self.rd_at(addr, reg)
        if not defs:
            return None, "undef"
        # `defs` may mix real instruction addresses with the ("entry", reg)
        # tag; sorting them together raises, and the entry tag means the value
        # is unknown on that path -- so bail out before any sort.
        if any(isinstance(d, tuple) for d in defs):
            return None, "entry"
        vals = set()
        descs = set()
        for d in sorted(defs):
            if d in seen:
                return None, "cycle"
            v, why = self.eval_def(d, reg, depth, seen | {d})
            descs.add(why)
            if v is None:
                return None, why
            vals |= v
        return vals, "/".join(sorted(descs))

    def eval_def(self, addr, dst, depth, seen):
        ins = self.by_addr[addr]
        m = ins.mnemonic
        ops = ins.operands
        if m in CALLS:
            return None, "callret"
        if m in ("mov", "movz", "movn", "movk") and len(ops) >= 2:
            if ops[1].type == IMM:
                return {ops[1].imm & M64}, m
            if ops[1].type == REG:
                return self.eval_reg(addr, canon(self.reg_name(ops[1].reg)),
                                     depth + 1, seen)
        if m in ("add", "sub") and len(ops) == 3:
            if ops[1].type == REG:
                bv, _ = self.eval_reg(addr, canon(self.reg_name(ops[1].reg)),
                                      depth + 1, seen)
            elif ops[1].type == IMM:
                bv = {ops[1].imm & M64}
            else:
                return None, "add-base"
            if ops[2].type == IMM:
                k = ops[2].imm & M64
                if bv is None:
                    return None, "sym"
                if m == "add":
                    return {(v + k) & M64 for v in bv}, "add"
                return {(v - k) & M64 for v in bv}, "sub"
            return None, "add-reg"
        if m == "csel" and len(ops) == 4:
            out = set()
            for o in (ops[1], ops[2]):
                if o.type == IMM:
                    out.add(o.imm & M64)
                elif o.type == REG:
                    v, _ = self.eval_reg(addr, canon(self.reg_name(o.reg)),
                                         depth + 1, seen)
                    if v is None:
                        return None, "csel-sym"
                    out |= v
                else:
                    return None, "csel-op"
            return out, "csel"
        # bit-manipulation chains that produce a bounded length: folding these
        # turns `lsl`/`ubfiz`/`and`-masked counts from "symbolic" into decidable
        # constant sets.
        if m in ("lsl", "lsr", "asr") and len(ops) == 3 and ops[1].type == REG \
                and ops[2].type == IMM:
            bv, _ = self.eval_reg(addr, canon(self.reg_name(ops[1].reg)),
                                  depth + 1, seen)
            if bv is None:
                return None, m
            k = ops[2].imm
            if m == "lsl":
                return {(v << k) & M64 for v in bv}, "lsl"
            return {v >> k for v in bv}, m
        if m == "and" and len(ops) == 3 and ops[1].type == REG and ops[2].type == IMM:
            bv, _ = self.eval_reg(addr, canon(self.reg_name(ops[1].reg)),
                                  depth + 1, seen)
            if bv is None:
                return None, "and"
            mask = ops[2].imm & M64
            return {v & mask for v in bv}, "and"
        if m in ("uxtb", "uxth") and len(ops) == 2 and ops[1].type == REG:
            bv, _ = self.eval_reg(addr, canon(self.reg_name(ops[1].reg)),
                                  depth + 1, seen)
            if bv is None:
                return None, m
            mask = 0xff if m == "uxtb" else 0xffff
            return {v & mask for v in bv}, m
        if m in ("ubfx", "sbfx") and len(ops) == 4 and ops[1].type == REG \
                and ops[2].type == IMM and ops[3].type == IMM:
            bv, _ = self.eval_reg(addr, canon(self.reg_name(ops[1].reg)),
                                  depth + 1, seen)
            if bv is None:
                return None, m
            lsb, width = ops[2].imm, ops[3].imm
            mask = (1 << width) - 1
            return {(v >> lsb) & mask for v in bv}, m
        if m in ("ubfiz", "sbfiz") and len(ops) == 4 and ops[1].type == REG \
                and ops[2].type == IMM and ops[3].type == IMM:
            bv, _ = self.eval_reg(addr, canon(self.reg_name(ops[1].reg)),
                                  depth + 1, seen)
            if bv is None:
                return None, m
            lsb, width = ops[2].imm, ops[3].imm
            mask = (1 << width) - 1
            return {((v & mask) << lsb) & M64 for v in bv}, m
        return None, m

    def reg_name(self, reg):
        return self._cs_regname(reg) if False else self._name(reg)

    def _name(self, reg):
        # capstone register id -> name, using the instruction that owns it
        for i in self.ins:
            break
        return MD.reg_name(reg)

    @staticmethod
    def _cs_regname(reg):
        return MD.reg_name(reg)


def frame_map(fn):
    """(safe_top, frame_top, style) in entry-sp coordinates.

    `safe_top` is the lowest address occupied by callee-saved state; a copy must
    end at or below it.  `frame_top` is the lowest address of the local area.
    """
    push = None
    sub = None
    saved = []
    for ins in fn.ins[:24]:
        m = ins.mnemonic
        if m not in ("pacibsp", "bti", "stp", "str", "stur", "sub", "add", "mov"):
            break
        mo = mem_op(ins)
        if m in ("stp", "str", "stur") and mo is not None and mo.base \
                and canon(fn._name(mo.base)) == "sp" and m in STORES:
            regs = {canon(fn._name(o.reg)) for o in ins.operands if o.type == REG}
            if m == "stp" and len(ins.operands) >= 2 and ins.operands[0].type == REG \
                    and ins.operands[1].type == REG:
                regs = {canon(fn._name(ins.operands[0].reg)),
                        canon(fn._name(ins.operands[1].reg))}
            d = fn.sp_at(ins.address)
            if regs & SAVED_REGS and d is not None:
                off = d + mo.disp
                if ins.op_str.endswith("!"):
                    push = max(push or 0, -(d + mo.disp))
                else:
                    saved.append(off)
        if m == "sub" and len(ins.operands) == 3 and ins.operands[0].type == REG \
                and ins.operands[1].type == REG and ins.operands[2].type == IMM \
                and canon(fn._name(ins.operands[0].reg)) == "sp" \
                and canon(fn._name(ins.operands[1].reg)) == "sp":
            k = ins.operands[2].imm
            sh = getattr(ins.operands[2], "shift", None)
            if sh and sh.type == capstone.arm64.ARM64_SFT_LSL:
                k = (k << sh.value) & M64
            elif sh and sh.type != 0:
                k = None
            if k is not None:
                sub = max(sub or 0, k)
    if push is not None:
        top = -push
        return top, top - (sub or 0), "push"
    if sub is not None:
        if saved:
            # saved registers sit at the *top* of the frame: the boundary a
            # copy must not cross is the lowest of their addresses
            return min(saved), -sub, "sub"
        return -sub, -sub, "sub"
    return None, None, None


def signed(v):
    v &= M64
    return v - (1 << 64) if v >= (1 << 63) else v


def classify(data, regions, starts, site, cache=None):
    fs = A.func_start(data, regions, site)
    if fs is None:
        return None
    if cache is not None and fs in cache:
        fn = cache[fs]
    else:
        fn = Func(data, regions, fs)
        if cache is not None:
            cache[fs] = fn
    if site not in fn.by_addr:
        return None
    dst, dst_desc = fn.eval_reg(site, "x1")
    ln, ln_desc = fn.eval_reg(site, "x2")
    safe_top, frame_top, style = frame_map(fn)
    res = {"site": site, "func": fs, "dst_desc": dst_desc, "len_desc": ln_desc,
           "style": style, "safe_top": safe_top, "frame_top": frame_top,
           "dst": sorted(dst) if dst is not None else None,
           "len": sorted(ln) if ln is not None else None}
    if dst is None:
        res["kind"] = "dst-symbolic"
        return res
    res["kind"] = "dst-const"
    if safe_top is None or len(dst) != 1:
        res["extent"] = None
        return res
    off = signed(dst.pop())
    res["extent"] = safe_top - off
    res["dst_off"] = off
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", type=lambda s: int(s, 0), action="append")
    ap.add_argument("--json")
    args = ap.parse_args()

    data = open(KERNEL, "rb").read()
    regions = A.kext_regions(data)
    idx = A.build_index(data, regions)

    sites = args.site or sorted(idx.get(COPYIN, []))
    cache = {}
    rows = []
    for s in sites:
        try:
            r = classify(data, regions, None, s, cache)
        except Exception as e:  # keep going; report the failure honestly
            r = {"site": s, "kind": "error", "why": repr(e)}
        if r is None:
            r = {"site": s, "kind": "undecidable"}
        rows.append(r)
        if args.site:
            print(json.dumps(r, default=str))
    if args.json:
        json.dump(rows, open(args.json, "w"), indent=1, default=str)
    if not args.site:
        print(Counter(r["kind"] for r in rows))
        stack = [r for r in rows if r.get("kind") == "dst-const"]
        withlen = [r for r in stack if r.get("len")]
        viol = [r for r in withlen if r.get("extent") is not None
                and max(r["len"]) > r["extent"]]
        print(f"dst-const {len(stack)}  concrete-len {len(withlen)}  "
              f"symbolic-len {len(stack) - len(withlen)}  violations {len(viol)}")
        for r in viol:
            print("  VIOL", hex(r["site"]), hex(r["func"]), r["dst_off"],
                  [hex(x) for x in r["len"]], r["extent"], r["style"])


if __name__ == "__main__":
    main()
