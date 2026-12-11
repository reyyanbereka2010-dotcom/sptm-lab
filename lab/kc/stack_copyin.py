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
     constants, `csel`/`csinc`/`csneg`/`csinv` and `cset`/`csetm` of constants,
     `add`/`sub` of constants, `movz`/`movk` chains (shift folded), plus two
     bound-recovering idioms that keep the tool from calling a *bounded* length
     "symbolic":
       - `cmp R, #K` + `csel D, R, xK, lo|ls` (and the mirrored
         `csel D, xK, R, hi|hs`): a min-clamp, `D <= K`, folded to the bound K;
       - forced single-predecessor chains headed by `cmp`/`cmn` + `b.cond`
         (e.g. `cmp x2,#0x10; b.ne` on the site's only path, `cmp R,#K; b.hi`
         fall-through, taken `b.ls`/`b.lo`), whose constraint (==K, <=K, <=K-1)
         is transferred to `x2` through `mov`/`lsl`/`lsr`/`and`/`uxtb`/`uxtw`/
         `ubfiz`/`ubfx`/`add`-of-a-doubled-register chains.  A guard is only
         accepted when every path to the site is forced through it (single
         predecessor per chain step, no rewrite of the guarded register between
         the branch and the point of use, no `bti` landing-pad entry).
     Anything else is "symbolic" and left UNDECIDED -- never SAFE.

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

# capstone condition-code values (arm64), as reported in ins.cc
CC_EQ, CC_NE, CC_HS, CC_CS, CC_LO, CC_CC, CC_HI, CC_LS = 1, 2, 3, 3, 4, 4, 9, 10
# mnemonics that write the condition flags (a cmp+b.cond guard is only valid
# when the governing flag writer is the cmp we parse)
FLAGWRITERS = {"cmp", "cmn", "subs", "adds", "ands", "tst", "ccmp", "ccmn",
               "fcmp", "fcmpe", "negs", "ngcs", "bics", "sbcs", "adcs"}
WIDTH32 = 1 << 32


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
                # capstone 5.x attaches the movz/movk shift to operand 1
                # (there is no separate shift operand); dropping it silently
                # under-counted e.g. `movk w27, #0xe000, lsl #16` as 0xe000.
                sh = 0
                sh_op = getattr(ops[1], "shift", None)
                if sh_op and sh_op.type != 0:
                    if sh_op.type != capstone.arm64.ARM64_SFT_LSL:
                        return None, m
                    sh = sh_op.value
                w32 = self.reg_name(ops[0].reg).startswith("w")
                mask = (WIDTH32 - 1) if w32 else M64
                if m == "movk":
                    # partial write: needs the value before the movk
                    pv, _ = self.eval_reg(addr, canon(self.reg_name(ops[0].reg)),
                                          depth + 1, seen)
                    if pv is None:
                        return None, "movk-prior"
                    keep = ~((0xFFFF << sh) & M64) & mask
                    return {(v & keep) | ((ops[1].imm & 0xFFFF) << sh)
                            for v in pv}, "movk"
                if ops[1].imm < 0 and sh:
                    # movn alias with a shift: the printed negative immediate
                    # does not follow the plain `imm << sh` rule -- refuse
                    return None, "movn-shift"
                return {(ops[1].imm << sh) & mask}, m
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
        # capstone 5.x decodes csel/csinc/csneg/csinv with THREE operands
        # (dst, true-arm, false-arm); the condition lives in `ins.cc`, not in an
        # operand.  The old `len(ops) == 4` test never matched, so csel of two
        # constants was always reported symbolic.
        if m in ("csel", "csinc", "csneg", "csinv") and len(ops) >= 3:
            v1 = self._arm_val(addr, ops[1], depth, seen)
            v2 = self._arm_val(addr, ops[2], depth, seen)
            if v1 is not None and v2 is not None:
                if m == "csel":
                    return v1 | v2, "csel"
                if m == "csinc":
                    return v1 | {(v + 1) & M64 for v in v2}, m
                if m == "csneg":
                    return v1 | {(-v) & M64 for v in v2}, m
                return v1 | {(~v) & M64 for v in v2}, m
            if m == "csel":
                cb = self._csel_clamp(addr, ops)
                if cb is not None:
                    return {cb}, "csel-min"
            return None, m
        if m == "cset" and len(ops) == 1:
            return {0, 1}, "cset"
        if m == "csetm" and len(ops) == 1:
            return {0, M64}, "csetm"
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

    # ---- clamp / guard bound recovery ---------------------------------
    def _arm_val(self, addr, o, depth, seen):
        """Constant set of a csel-family arm, or None when symbolic."""
        if o.type == IMM:
            return {o.imm & M64}
        if o.type == REG:
            v, _ = self.eval_reg(addr, canon(self.reg_name(o.reg)),
                                 depth + 1, seen)
            return v
        return None

    def _rd_single(self, addr, reg):
        defs = self.rd_at(addr, reg)
        if len(defs) != 1:
            return None
        d = next(iter(defs))
        if isinstance(d, tuple):
            return None
        return d

    def _gov_cmp(self, addr, limit=10):
        """The flag writer governing `addr`: nearest one before it in the same
        block, if that is a plain `cmp`.  Returns (raw_reg, K, cmp_addr)."""
        bi = self.block_of.get(addr)
        if bi is None:
            return None
        addrs = self.blocks[bi]
        i = addrs.index(addr)
        back = 0
        for a in reversed(addrs[:i]):
            ins = self.by_addr[a]
            if ins.mnemonic in FLAGWRITERS:
                if ins.mnemonic != "cmp" or len(ins.operands) < 2:
                    return None
                op0, op1 = ins.operands[0], ins.operands[1]
                if op0.type != REG:
                    return None
                rx = self.reg_name(op0.reg)
                if op1.type == IMM:
                    # capstone attaches `cmp xN, #imm, lsl #k`'s shift to the
                    # immediate operand; dropping it under-counted the bound
                    # (e.g. `cmp x21, #4, lsl #12` read as 4, not 0x4000)
                    k = op1.imm
                    sh = getattr(op1, "shift", None)
                    if sh and sh.type != 0:
                        if sh.type != capstone.arm64.ARM64_SFT_LSL:
                            return None
                        k = (k << sh.value) & M64
                    return rx, k, a
                if op1.type == REG:
                    v, _ = self.eval_reg(a, canon(self.reg_name(op1.reg)),
                                         1, set())
                    if v is not None and len(v) == 1:
                        return rx, next(iter(v)), a
                return None
            back += 1
            if back > limit:
                return None
        return None

    def _writes_any(self, addrs, raws):
        names = {canon(r) for r in raws}
        for a in addrs:
            ins = self.by_addr.get(a)
            if ins is None:
                continue
            for n in names:
                if writes_reg(ins, n):
                    return True
        return False

    def _csel_clamp(self, addr, ops):
        """`cmp R,#K` + `csel D, R, xK, lo|ls` (and the mirrored arm order with
        `hi|hs`) computes min(R, K) <= K.  Returns the bound K or None.

        Only the unsigned forms are accepted; the compared register must not be
        rewritten between the cmp and the csel, and the constant arm must be a
        proven {K} at the csel itself.
        """
        g = self._gov_cmp(addr)
        if g is None:
            return None
        rx, K, ca = g
        cc = self.by_addr[addr].cc
        baddrs = self.blocks[self.block_of[addr]]
        window = [a for a in baddrs if ca < a < addr]
        if self._writes_any(window, [rx]):
            return None
        a1, a2 = ops[1], ops[2]
        r1 = self.reg_name(a1.reg) if a1.type == REG else None
        r2 = self.reg_name(a2.reg) if a2.type == REG else None
        if cc in (CC_LO, CC_CC, CC_LS) and r1 == rx:
            if self._arm_val(addr, a2, 0, set()) == {K}:
                return K
        if cc in (CC_HI, CC_HS, CC_CS) and r2 == rx:
            if self._arm_val(addr, a1, 0, set()) == {K}:
                return K
        return None

    def _compose_step(self, ins):
        """One step of a value derivation chain (destination <- source).
        Returns ((transform, args...), raw_source_reg) or None."""
        m = ins.mnemonic
        ops = ins.operands
        if m == "mov" and len(ops) >= 2 and ops[1].type == REG:
            return ("mov",), self.reg_name(ops[1].reg)
        if m in ("lsl", "lsr") and len(ops) >= 3 and ops[1].type == REG \
                and ops[2].type == IMM:
            return (m, ops[2].imm), self.reg_name(ops[1].reg)
        if m == "and" and len(ops) >= 3 and ops[1].type == REG \
                and ops[2].type == IMM:
            return ("and", ops[2].imm & M64), self.reg_name(ops[1].reg)
        if m in ("uxtb", "uxth") and len(ops) == 2 and ops[1].type == REG:
            return ("uxt", 0xFF if m == "uxtb" else 0xFFFF), \
                self.reg_name(ops[1].reg)
        if m in ("ubfiz", "ubfx") and len(ops) == 4 and ops[1].type == REG \
                and ops[2].type == IMM and ops[3].type == IMM:
            return (m, (ops[2].imm, ops[3].imm)), self.reg_name(ops[1].reg)
        if m == "add" and len(ops) >= 3 and ops[1].type == REG:
            a2 = ops[2]
            sh = getattr(a2, "shift", None)
            sht = sh.type if sh else 0
            shv = sh.value if sh else 0
            if a2.type == IMM:
                if sht == 0:
                    return ("add", a2.imm), self.reg_name(ops[1].reg)
                if sht == capstone.arm64.ARM64_SFT_LSL and shv <= 24:
                    return ("add", a2.imm << shv), self.reg_name(ops[1].reg)
                return None
            if a2.type == REG:
                n1 = self.reg_name(ops[1].reg)
                n2 = self.reg_name(a2.reg)
                if n1 == n2 and sht in (0, capstone.arm64.ARM64_SFT_LSL):
                    # `add w8, w23, w23, lsl #1` == R + (R << s)
                    return ("addsame", shv), n1
                return None
        return None

    def _apply_ops(self, steps, K):
        """Apply the derivation steps (inside-out) to bound K.  None on any
        wrap, because a wrapped value could under-count without proof."""
        v = K
        for tr, d in reversed(steps):
            ins = self.by_addr[d]
            dstraw = self.reg_name(ins.operands[0].reg) \
                if ins.operands and ins.operands[0].type == REG else "x0"
            limit = WIDTH32 if dstraw.startswith("w") else M64
            kind = tr[0]
            if kind == "mov":
                continue
            if kind == "lsl":
                v2 = v << tr[1]
                if v2 >= limit:
                    return None
                v = v2
            elif kind == "lsr":
                v = v >> tr[1]
            elif kind in ("and", "uxt"):
                v = min(v, tr[1])
            elif kind == "ubfiz":
                lsb, width = tr[1]
                v2 = (v & ((1 << width) - 1)) << lsb
                if v2 >= limit:
                    return None
                v = v2
            elif kind == "ubfx":
                lsb, width = tr[1]
                v = (v >> lsb) & ((1 << width) - 1)
            elif kind == "add":
                v2 = v + tr[1]
                if v2 >= limit:
                    return None
                v = v2
            elif kind == "addsame":
                v2 = v + (v << tr[1])
                if v2 >= limit:
                    return None
                v = v2
            else:
                return None
        return v

    def _derive(self, addr, reg, greg, region):
        """Walk the reaching-def chain from `reg` at `addr` until the guarded
        register `greg` is consumed.  Returns ([(transform, def_addr)...],
        consumption_addr, read_width) or None."""
        g = canon(greg)
        cur = reg
        a0 = addr
        steps = []
        f_use = "x"                    # the site reads the 64-bit length arg
        for _ in range(8):
            if canon(cur) == g:
                return steps, a0, f_use
            defs = self.rd_at(a0, canon(cur))
            if len(defs) != 1:
                return None
            d = next(iter(defs))
            if isinstance(d, tuple):
                return None
            ins = self.by_addr.get(d)
            if ins is None:
                return None
            st = self._compose_step(ins)
            if st is None:
                return None
            tr, src_raw = st
            steps.append((tr, d))
            a0 = d
            f_use = "w" if src_raw.startswith("w") else "x"
            cur = src_raw
        return None

    def guard_bound(self, addr, reg):
        """Sound upper bound for `reg` at `addr` from cmp + b.cond guards on
        forced single-predecessor chains.

        A guard edge is accepted only when it is the ONLY route into its child
        block (single predecessor, not a `bti` landing pad), the guarded
        register is not rewritten between the branch and its point of use, and
        the constraint is transferred to `reg` through exact value-derivation
        steps.  Returns (bound, exact, desc) or None.
        """
        B0 = self.block_of.get(addr)
        if B0 is None:
            return None
        if self.by_addr[self.blocks[B0][0]].mnemonic == "bti":
            return None                # possibly entered via an unknown edge
        steps = []
        region = list(self.blocks[B0])
        cbi = B0
        for _ in range(40):
            ps = self.preds[cbi]
            if len(ps) != 1:
                break
            pbi = ps[0]
            paddrs = self.blocks[pbi]
            if self.by_addr[paddrs[0]].mnemonic == "bti":
                break
            last = self.by_addr[paddrs[-1]]
            cstart = self.blocks[cbi][0]
            ft = paddrs[-1] + last.size == cstart
            tgt = branch_target(last)
            tk = tgt is not None and self.block_of.get(tgt) == cbi
            if not ft and not tk:
                break
            steps.append((paddrs, "ft" if ft else "taken", list(region)))
            region.extend(paddrs)
            cbi = pbi
        best = None
        for paddrs, kind, reg_i in steps:
            last = self.by_addr[paddrs[-1]]
            m = last.mnemonic
            cc = last.cc
            greg = K = caddr = None
            exact = False
            if m in ("cbz", "cbnz") and last.operands \
                    and last.operands[0].type == REG:
                # cbz zero-equality holds on the TAKEN edge, cbnz on the
                # fall-through edge
                if (m == "cbz") == (kind == "taken"):
                    greg = self.reg_name(last.operands[0].reg)
                    K, exact, caddr = 0, True, paddrs[-1]
            elif m in ("b.eq", "b.ne", "b.hi", "b.hs", "b.ls", "b.lo",
                       "b.cc", "b.cs"):
                if kind == "ft":
                    if cc not in (CC_NE, CC_HI, CC_HS, CC_CS):
                        continue
                    exact = cc == CC_NE
                else:
                    if cc not in (CC_EQ, CC_LS, CC_LO, CC_CC):
                        continue
                    exact = cc == CC_EQ
                g = self._gov_cmp(paddrs[-1])
                if g is None:
                    continue
                greg, K, caddr = g
                if not exact and (cc in (CC_HS, CC_CS, CC_LO, CC_CC)):
                    if K == 0:
                        continue
                    K -= 1
            else:
                continue
            if greg is None:
                continue
            d = self._derive(addr, reg, greg, reg_i)
            if d is None:
                continue
            dsteps, consumption, f_use = d
            if consumption not in reg_i:
                continue               # guard not forced at the use point
            if self._writes_any([a for a in reg_i if a < consumption],
                                [greg]) or \
                    self._writes_any([a for a in paddrs if a > caddr],
                                     [greg]):
                continue
            if greg.startswith("w") and f_use == "x":
                # w-form compare feeding a 64-bit read: only sound if the
                # compared value was produced by a w-form write (zero-extended)
                dp = self._rd_single(caddr, canon(greg))
                if dp is None:
                    continue
                dins = self.by_addr[dp]
                if not (dins.operands and dins.operands[0].type == REG
                        and self.reg_name(dins.operands[0].reg).startswith("w")):
                    continue
            v = self._apply_ops(dsteps, K)
            if v is None:
                continue
            if best is None or v < best[0] or \
                    (v == best[0] and exact and not best[1]):
                best = (v, exact)
        if best is None:
            return None
        v, exact = best
        return v, exact, ("guard==%#x" % v if exact else "guard<=%#x" % v)

    def eval_len(self, addr, reg):
        """Length evaluation for a copy length register: exact constant
        folding first, else a sound guard bound.  (set|None, desc, kind)."""
        v, why = self.eval_reg(addr, reg)
        if v is not None:
            return v, why, ("clamp" if why == "csel-min" else "const")
        try:
            gb = self.guard_bound(addr, reg)
        except Exception:
            gb = None
        if gb is not None:
            b, _exact, gd = gb
            return {b}, gd, "guard"
        return None, why, None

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
    ln, ln_desc, ln_kind = fn.eval_len(site, "x2")
    safe_top, frame_top, style = frame_map(fn)
    res = {"site": site, "func": fs, "dst_desc": dst_desc, "len_desc": ln_desc,
           "len_kind": ln_kind, "style": style,
           "safe_top": safe_top, "frame_top": frame_top,
           "dst": sorted(dst) if dst is not None else None,
           "len": sorted(ln) if ln is not None else None,
           "len_bound": max(ln) if ln else None}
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
        print("  decided by: %s" % dict(Counter(
            r.get("len_kind") for r in withlen)))
        for r in viol:
            print("  VIOL", hex(r["site"]), hex(r["func"]), r["dst_off"],
                  [hex(x) for x in r["len"]], r["extent"], r["style"])


if __name__ == "__main__":
    main()
