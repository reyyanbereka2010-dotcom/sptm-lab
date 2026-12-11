#!/usr/bin/env python3
"""Static ioctl-handler store audit (absolute, not a delta).

The per-fd ioctl sweep already ruled out copy-length (user-buffer overrun)
bugs.  This tool answers the *other* question: does any ioctl handler
reachable from the open fd set contain a register-indexed kernel store whose
index is sourced from the ioctl data buffer -- a kernel copy of
IOCPARM_LEN(com) attacker bytes (see bsd/kern/sys_generic.c ioctl())?

Pipeline:
  1. Scan the image for every `struct fileops` table (fo_type 1..11) and every
     `struct cdevsw`-shaped table; take each table's concrete `fo_ioctl` /
     `d_ioctl`.
  2. Build the direct-call graph (bl / unconditional b) over LC_FUNCTION_STARTS,
     with a depth cap, plus a bounded resolver for `blr/blraa` sites whose
     target register is a pointer loaded from an adrp-resolved table slot.
  3. BFS the transitive reachable set from those ioctl roots.
  4. Disassemble each reachable function and register a *taint* pass seeded
     from the ioctl command (x1) and the ioctl data pointer (x2), propagated
     through the function's CFG (join = union, plus a small sp/fp slot model
     for spilled pointers) and across direct calls (argument masks flow into
     the callee's parameter registers; x0 is treated as tainted after a call
     whose arguments were tainted).
  5. Report every register-indexed store (`str/stur/stp Xt,[Xn,Xm{,LSL #k}]`)
     tagged by taint: index (index register tainted), both (index and stored
     value tainted), neither.  The tainted subset is the ranked candidate list.

Before the taint pass this tool's 766 stores were a noise set: every indexed
store in every reachable function, with no statement about where the index
came from.  The taint tag is what turns the list into candidates, and the
depth cap / indirect resolution is what keeps reachability from being a silent
lower bound.

Usage:
  ioctl_audit.py [--image PATH] [--json OUT] [--max-depth N]
                 [--show-roots] [--show-stores] [--show-tainted]
                 [--no-indirect] [--max-indirect N]
"""
import argparse
import bisect
import collections
import json
import struct
import sys

import os
_HERE = os.path.dirname(os.path.abspath(__file__))
_REPO = os.path.dirname(os.path.dirname(_HERE))
sys.path.insert(0, _HERE)
import capstone
import funcstarts
import kernel_func_match as KFM
import arm64_cfg as CFG
import isa_mnem
from arm64_sweep import disasm_all  # noqa: E402

HERE = _HERE
IMAGE = HERE + "/kernel-24A446.decompressed"
IMAGE_BASE = 0xfffffff007004000

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = True

EXEC = ("__TEXT_EXEC", "__TEXT", "__TEXT_BOOT_EXEC")
DATA = ("__DATA_CONST", "__DATA", "__DATA_SPTM", "__KLDDATA", "__BOOTDATA")

DEPTH_CAP = 24          # default cap on direct-bl following from the roots
MAX_INDIRECT = 20000    # default budget for resolved indirect edges

# ---- taint model -----------------------------------------------------------
# One bit per x-register.  x1 (ioctl command) and x2 (ioctl data pointer) are
# the seeds; sp is not represented.
SEED = (1 << 1) | (1 << 2)
ARG_MASK = 0xFF                       # x0..x7 are the argument registers
CLOBBER = (1 << 19) - 1               # x0..x18 caller-saved (killed by a call)
RETAIN = ((1 << 31) - 1) & ~CLOBBER   # x19..x30 survive a call (AAPCS)

_REGMAP = {}
for _i in range(29):
    _REGMAP[getattr(capstone.arm64, "ARM64_REG_X%d" % _i)] = _i
    _REGMAP[getattr(capstone.arm64, "ARM64_REG_W%d" % _i)] = _i
_REGMAP[capstone.arm64.ARM64_REG_X29] = 29
_REGMAP[capstone.arm64.ARM64_REG_W29] = 29
_REGMAP[capstone.arm64.ARM64_REG_FP] = 29
_REGMAP[capstone.arm64.ARM64_REG_X30] = 30
_REGMAP[capstone.arm64.ARM64_REG_W30] = 30
_REGMAP[capstone.arm64.ARM64_REG_LR] = 30
_SP_REG = capstone.arm64.ARM64_REG_SP

_CMPISH = frozenset(("cmp", "cmn", "subs", "adds", "tst", "ccmp", "ccmn"))


def regnum(ins, regid):
    """capstone register id -> x-register number (None for sp/xzr/others)."""
    if not regid:
        return None
    if regid == _SP_REG:
        return -1
    return _REGMAP.get(regid)


def writes(ins):
    out = []
    for op in ins.operands:
        if op.type == capstone.arm64.ARM64_OP_REG and op.access & capstone.CS_AC_WRITE:
            n = regnum(ins, op.reg)
            if n is not None:
                out.append(n)
    return out


def uses(ins):
    """Registers read by `ins`; comparison operands count as reads.

    capstone's ARM64 decoder marks cmp's first operand WRITE, so an
    `access & READ` test alone loses the compared register.
    """
    out = set()
    cmpish = ins.mnemonic in _CMPISH
    for op in ins.operands:
        if op.type == capstone.arm64.ARM64_OP_REG:
            if op.access & capstone.CS_AC_READ or cmpish:
                n = regnum(ins, op.reg)
                if n is not None:
                    out.add(n)
        elif op.type == capstone.arm64.ARM64_OP_MEM:
            for r in (op.mem.base, op.mem.index):
                if r:
                    n = regnum(ins, r)
                    if n is not None:
                        out.add(n)
    return out


def mem_operand(ins):
    for op in ins.operands:
        if op.type == capstone.arm64.ARM64_OP_MEM:
            return op
    return None


def slot_of(ins):
    """(base, disp) for an sp/fp-relative memory operand, else None."""
    op = mem_operand(ins)
    if op is None:
        return None
    b = regnum(ins, op.mem.base)
    if b not in (-1, 29):
        return None
    if op.mem.index:
        return None
    return (b, op.mem.disp)


class State:
    """Taint state: register bitmask + set of tainted sp/fp slots."""

    __slots__ = ("mask", "slots")

    def __init__(self, mask=0, slots=frozenset()):
        self.mask = mask
        self.slots = slots

    def copy(self):
        return State(self.mask, self.slots)

    def join(self, other):
        return State(self.mask | other.mask, self.slots | other.slots)

    def key(self):
        return (self.mask, self.slots)


def param_mask(insns):
    """x0..x7 that the function reads before writing (its real parameters).

    Used to stop a stale tainted register from being treated as an argument:
    `bl helper` with x2 still holding the ioctl data pointer must only flow
    taint into x2 if helper actually reads x2.  Linear scan from entry; a call
    clobbers x0..x18, which ends the scan for the registers it has not seen.
    """
    defined = 0
    used = 0
    for ins in insns:
        for r in uses(ins):
            if 0 <= r < 8 and not (defined >> r) & 1:
                used |= 1 << r
        m = ins.mnemonic
        if m == "bl" or m.startswith("blr") or m.startswith("blra"):
            defined |= CLOBBER
        for w in writes(ins):
            if w >= 0:
                defined |= 1 << w
        if defined & ARG_MASK == ARG_MASK:
            break
    return used


PM_CACHE = {}


def step(ins, st, pm=ARG_MASK):
    """One abstract transition.  Returns (new_state, call_args_or_None).

    `pm` is the callee's parameter mask for a call instruction (ARG_MASK when
    the callee is unknown, i.e. an indirect call).
    """
    m = ins.mnemonic
    if m == "bl" or m.startswith("blr") or m.startswith("blra"):
        args = st.mask & ARG_MASK & pm
        # A callee may return a value derived from any argument: keep x0
        # tainted when anything it was handed was tainted.  x0..x18 are
        # caller-saved, x19..x30 survive.
        mask = (st.mask & RETAIN) | (1 if args else 0)
        return State(mask, st.slots), args
    us = uses(ins)
    src_t = any(r >= 0 and (st.mask >> r) & 1 for r in us)
    w = [r for r in writes(ins) if r >= 0]
    mask = st.mask
    if src_t:
        for r in w:
            mask |= 1 << r
    else:
        for r in w:
            mask &= ~(1 << r)
    slots = st.slots
    sl = slot_of(ins)
    if sl is not None:
        if isa_mnem.is_load(m):
            if w and sl in st.slots:
                mask |= 1 << w[0]
        elif isa_mnem.is_store(m, ins.op_str):
            if any((st.mask >> v) & 1 for v in _value_regs(ins) if v >= 0):
                slots = slots | {sl}
    return State(mask, slots), None


def _value_regs(ins):
    """Non-address register operands of a store (the stored values)."""
    out = []
    for op in ins.operands:
        if op.type == capstone.arm64.ARM64_OP_REG:
            n = regnum(ins, op.reg)
            if n is not None:
                out.append(n)
    return out


def run_block(block, st, img=None, fva=None):
    """Execute a block abstractly; returns (out_state, trace, calls)."""
    trace = []
    calls = []
    cur = st
    for ins in block.insns:
        trace.append((ins, cur))
        pm = ARG_MASK
        if img is not None and (ins.mnemonic == "bl"):
            tgt = _bl_target(img, ins.address)
            if tgt is not None:
                pm = PM_CACHE.get(tgt, ARG_MASK)
        cur, args = step(ins, cur, pm)
        if args is not None:
            calls.append((ins.address, ins.mnemonic, args))
    return cur, trace, calls


def taint_func(img, s, entry=SEED):
    """Taint fixpoint over one function.  Returns per-store tags + call masks."""
    e = img.end_of(s)
    insns = list(disasm_all(MD, img.rd(s, e - s), s))
    if s not in PM_CACHE:
        PM_CACHE[s] = param_mask(insns)
    order, blocks = CFG.build(insns, s, e)
    if not order:
        return dict(func=s, stores=[], calls=[], entry=entry, states={})
    IN = {a: State() for a in order}
    IN[order[0]] = State(entry)
    for _ in range(60):
        changed = False
        for a in order:
            out, _trace, _calls = run_block(blocks[a], IN[a], img, s)
            for succ in blocks[a].succ:
                merged = IN[succ].join(out)
                if merged.key() != IN[succ].key():
                    IN[succ] = merged
                    changed = True
        if not changed:
            break
    stores = []
    calls = []
    for a in order:
        _out, trace, cs = run_block(blocks[a], IN[a], img, s)
        calls.extend(cs)
        for ins, st in trace:
            m = ins.mnemonic
            if not isa_mnem.is_store(m, ins.op_str):
                continue
            mem = mem_operand(ins)
            if mem is None or not mem.mem.base or not mem.mem.index:
                continue
            inum = regnum(ins, mem.mem.index)
            idx_t = bool(inum is not None and inum >= 0 and (st.mask >> inum) & 1)
            vals = _value_regs(ins)
            val_t = any((st.mask >> v) & 1 for v in vals if v >= 0)
            tag = ("both" if (idx_t and val_t) else
                   "index" if idx_t else "neither")
            stores.append(dict(func=s, addr=ins.address, mnem=m,
                               text=ins.op_str, index=inum,
                               index_tainted=idx_t, value_tainted=val_t,
                               tag=tag))
    return dict(func=s, stores=stores, calls=calls, entry=entry)


class Img:
    def __init__(self, path):
        self.data = open(path, "rb").read()
        d = self.data
        self.k = KFM.fileset_entry(d, "com.apple.kernel")
        self.segs = KFM.segments(d, self.k)
        _, _, st = funcstarts.decode(d, "com.apple.kernel")
        self.starts = sorted(st)
        self.sset = set(st)
        self.exec_segs = [s for s in self.segs if s[0] in EXEC]
        self.data_segs = [s for s in self.segs
                          if s[0] in DATA and s[2] > 0]

    def fo(self, va):
        for name, vm, vsz, fo, fsz in self.segs:
            if vm <= va < vm + vsz:
                return fo + (va - vm)
        return None

    def q(self, va):
        o = self.fo(va)
        if o is None or o + 8 > len(self.data):
            return None
        return struct.unpack_from("<Q", self.data, o)[0]

    def rd(self, va, n=None):
        for name, vm, vsz, fo, fsz in self.exec_segs:
            if vm <= va < vm + vsz:
                o = fo + (va - vm)
                end = fo + fsz
                return self.data[o:end] if n is None else self.data[o:o + n]
        return b""

    def end_of(self, s):
        i = bisect.bisect_right(self.starts, s)
        return self.starts[i] if i < len(self.starts) else s + 0x400


def fixup(img, w):
    """arm64e chained pointer -> VA (None for a bind ordinal)."""
    if w is None:
        return None
    return IMAGE_BASE + (w & 0xffffffff)


def valid_ptr(img, w):
    """(va, ok) -- ok means the fixed-up target is a known function start."""
    va = fixup(img, w)
    return va, (va in img.sset)


def scan_fileops(img):
    """Every struct fileops-shaped table: fo_type 1..11, mandatory ops valid."""
    seen = {}
    for name, vm, vsz, fo, fsz in img.data_segs:
        blob = img.data[fo:fo + fsz]
        for o in range(0, len(blob) - 64, 8):
            typ = struct.unpack_from("<I", blob, o)[0]
            if typ < 1 or typ > 11:
                continue
            ptrs = {}
            good = 0
            for slot, off in (("read", 8), ("write", 16), ("ioctl", 24),
                              ("select", 32), ("close", 40), ("kqfilter", 48),
                              ("drain", 56)):
                w = struct.unpack_from("<Q", blob, o + off)[0]
                va, ok = valid_ptr(img, w)
                ptrs[slot] = va
                if ok:
                    good += 1
            if not (ptrs["read"] in img.sset and ptrs["write"] in img.sset
                    and ptrs["ioctl"] in img.sset):
                continue
            if good < 5:
                continue
            tva = vm + o
            if tva in seen:
                continue
            seen[tva] = dict(va=tva, section=name, fo_type=typ, ops=ptrs)
    return list(seen.values())


def scan_cdevsw(img):
    """cdevsw-shaped tables: valid d_ioctl at +0x20, small d_type at +0x68."""
    out = {}
    for name, vm, vsz, fo, fsz in img.data_segs:
        blob = img.data[fo:fo + fsz]
        for o in range(0, len(blob) - 0x70, 8):
            dw = struct.unpack_from("<Q", blob, o + 0x20)[0]
            diva, diok = valid_ptr(img, dw)
            if not diok or diva is None:
                continue
            dt = struct.unpack_from("<i", blob, o + 0x68)[0]
            if dt < 0 or dt > 64:
                continue
            fn = 0
            for off in (0, 8, 0x10, 0x18):     # open/close/read/write
                w = struct.unpack_from("<Q", blob, o + off)[0]
                _, ok = valid_ptr(img, w)
                fn += ok
            if fn < 1:
                continue
            tva = vm + o
            out.setdefault(tva, dict(va=tva, section=name,
                                     d_ioctl=diva, d_type=dt, nfcn=fn))
    return list(out.values())


def scan_protosw(img):
    """Resolve concrete pru_control handlers via struct protosw.

    struct protosw (kernel-private): pr_usrreqs at +0x48.  struct pr_usrreqs:
    pru_flags at +0, pru_control at +0x40 (8th fn ptr).  pr_type stays in a
    small range, which is the discriminator that a bare pr_usrreqs scan lacks
    (dense 23-pointer tables are otherwise indistinguishable from vnops).
    """
    out = {}
    for name, vm, vsz, fo, fsz in img.data_segs:
        blob = img.data[fo:fo + fsz]
        for o in range(0, len(blob) - 0xb0, 8):
            typ = struct.unpack_from("<H", blob, o + 0x20)[0]
            if typ < 1 or typ > 20:
                continue
            ur = fixup(img, struct.unpack_from("<Q", blob, o + 0x48)[0])
            if ur is None:
                continue
            uo = img.fo(ur)
            if uo is None:
                continue
            pc = fixup(img, struct.unpack_from("<Q", img.data, uo + 0x40)[0])
            if pc in img.sset:
                proto = struct.unpack_from("<H", blob, o + 0x22)[0]
                tva = vm + o
                out.setdefault((ur, pc), []).append((tva, typ, proto))
    return out


def resolve_indirect(img, s, insns):
    """Resolve register-target branches whose target is a table pointer.

    Pattern (the C-style dispatch used all over the kernel):
        adrp x8, TABLE ; ldr x9, [x8, #off] ; ... ; blraa x9, x10
    The slot is read with the chained-fixup decode; a target that is not a
    known function start is dropped.  Values are forgotten at every branch,
    so a resolution never crosses a control-flow join.
    """
    vals = {}
    out = []
    for ins in insns:
        m = ins.mnemonic
        if CFG.is_cond_branch(m) or CFG.is_uncond_branch(m) or CFG.is_exit(m):
            vals.clear()
            continue
        if m == "adrp" and len(ins.operands) == 2:
            rd = regnum(ins, ins.operands[0].reg)
            if rd is not None:
                vals[rd] = ins.operands[1].imm & ((1 << 64) - 1)
            continue
        if m in ("add", "sub") and len(ins.operands) == 3:
            rd = regnum(ins, ins.operands[0].reg)
            rn = regnum(ins, ins.operands[1].reg)
            if rd is not None and rn in vals and \
                    ins.operands[2].type == capstone.arm64.ARM64_OP_IMM:
                d = ins.operands[2].imm
                vals[rd] = vals[rn] + d if m == "add" else vals[rn] - d
            continue
        if m in ("mov", "orr") and len(ins.operands) == 2:
            rd = regnum(ins, ins.operands[0].reg)
            rm = regnum(ins, ins.operands[1].reg)
            if rd is not None and rm in vals:
                vals[rd] = vals[rm]
            continue
        if isa_mnem.is_load(m):
            mem = mem_operand(ins)
            if mem is not None and not mem.mem.index:
                base = regnum(ins, mem.mem.base)
                rd = regnum(ins, ins.operands[0].reg) if ins.operands else None
                if base in vals and rd is not None:
                    w = img.q(vals[base] + mem.mem.disp)
                    if w is not None:
                        vals[rd] = fixup(img, w)
            continue
        if CFG.is_indirect_branch(m):
            if ins.operands:
                rt = regnum(ins, ins.operands[0].reg)
                t = vals.get(rt)
                if t in img.sset:
                    out.append((ins.address, m, t))
            continue
    return out


def build_graph(img, follow_indirect=True, max_indirect=MAX_INDIRECT):
    callees = {}
    resolved = []
    for s in img.starts:
        e = img.end_of(s)
        insns = list(disasm_all(MD, img.rd(s, e - s), s))
        outs = set()
        for ins in insns:
            if ins.mnemonic in ("bl", "b") and ins.operands:
                op = ins.operands[0]
                if op.type == capstone.arm64.ARM64_OP_IMM:
                    t = op.imm & ((1 << 64) - 1)
                    if t in img.sset and not (s <= t < e):
                        outs.add(t)
        if follow_indirect and len(resolved) < max_indirect:
            for a, m, t in resolve_indirect(img, s, insns):
                if t not in outs:
                    outs.add(t)
                    resolved.append((s, a, m, t))
                    if len(resolved) >= max_indirect:
                        break
        callees[s] = sorted(outs)
    return callees, resolved


def reach(roots, callees, max_depth=None):
    """BFS over the direct-call graph; returns (depth, parent, at_cap)."""
    seen = {}
    parent = {}
    dq = collections.deque()
    for r in roots:
        if r in callees and r not in seen:
            seen[r] = 0
            dq.append(r)
    at_cap = set()
    while dq:
        u = dq.popleft()
        if max_depth is not None and seen[u] >= max_depth:
            at_cap.add(u)
            continue
        for v in callees.get(u, ()):
            if v not in seen:
                seen[v] = seen[u] + 1
                parent[v] = u
                dq.append(v)
    return seen, parent, at_cap


def path_to(func, parent, roots):
    rset = set(roots)
    chain = [func]
    while chain[-1] not in rset:
        p = parent.get(chain[-1])
        if p is None:
            break
        chain.append(p)
    chain.reverse()
    return chain


STORE_OPS = {"str", "strb", "strh", "stur", "sturb", "sturh",
             "stp", "stnp", "st1"}


def indexed_stores(img, funcs):
    """(func, addr, mnemonic, text) for every register-indexed store."""
    out = []
    for s in funcs:
        e = img.end_of(s)
        for ins in disasm_all(MD, img.rd(s, e - s), s):
            if ins.mnemonic not in STORE_OPS:
                continue
            for op in ins.operands:
                if op.type != capstone.arm64.ARM64_OP_MEM:
                    continue
                if op.mem.base != 0 and op.mem.index != 0:
                    out.append((s, ins.address, ins.mnemonic, ins.op_str))
                    break
    return out


def taint_all(img, callees, depth, roots, max_rounds=12):
    """Interprocedural light taint: argument masks flow into callee params.

    Functions are visited in BFS-depth order so one round already propagates
    along a call chain; extra rounds only matter for recursive components.
    """
    order = sorted(depth, key=lambda f: (depth[f], f))
    entry = {r: SEED for r in roots if r in callees}
    results = {}
    rounds = 0
    converged = False
    for rounds in range(1, max_rounds + 1):
        changed = 0
        for f in order:
            r = taint_func(img, f, entry.get(f, 0))
            results[f] = r
            for (addr, mnem, argmask) in r["calls"]:
                tgt = _bl_target(img, addr)
                if tgt is None:
                    continue
                pm = PM_CACHE.get(tgt, ARG_MASK)
                new = entry.get(tgt, 0) | (argmask & pm)
                if new != entry.get(tgt, 0):
                    entry[tgt] = new
                    changed += 1
        if not changed:
            converged = True
            break
    return results, rounds, converged


def _bl_target(img, addr):
    """Direct `bl` target at `addr`, if it is a known function start."""
    w = img.rd(addr, 4)
    if len(w) != 4:
        return None
    w32 = struct.unpack("<I", w)[0]
    if (w32 & 0xFC000000) != 0x94000000:     # not a bl
        return None
    imm = w32 & 0x03FFFFFF
    if imm & 0x02000000:
        imm -= 0x04000000
    t = (addr + (imm << 2)) & ((1 << 64) - 1)
    return t if t in img.sset else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--image", default=IMAGE)
    ap.add_argument("--json", default=None)
    ap.add_argument("--max-depth", type=int, default=DEPTH_CAP,
                    help="depth cap on direct-bl following (default %d; 0 = "
                         "no cap)" % DEPTH_CAP)
    ap.add_argument("--show-roots", action="store_true")
    ap.add_argument("--show-stores", action="store_true")
    ap.add_argument("--show-tainted", action="store_true")
    ap.add_argument("--paths", action="store_true")
    ap.add_argument("--no-indirect", action="store_true",
                    help="do not resolve adrp+ldr+blr/blraa dispatch sites")
    ap.add_argument("--max-indirect", type=int, default=MAX_INDIRECT,
                    help="edge budget for resolved indirect sites")
    ap.add_argument("--seeds", default=None,
                    help="comma-separated hex roots; overrides table scan")
    args = ap.parse_args()

    img = Img(args.image)
    print("functions: %d  (%#x..%#x)"
          % (len(img.starts), img.starts[0], img.starts[-1]))

    fos = scan_fileops(img)
    cds = scan_cdevsw(img)
    print("fileops tables: %d   cdevsw tables: %d" % (len(fos), len(cds)))
    print("  fileops by fo_type:",
          dict(sorted(collections.Counter(t["fo_type"] for t in fos).items())))

    SOO = 0xfffffff00a79672c
    for t in fos:
        if t["ops"]["ioctl"] == SOO:
            print("  socketops @ %#x (%s) ioctl=%#x"
                  % (t["va"], t["section"], t["ops"]["ioctl"]))

    protosw = scan_protosw(img)
    print("protosw tables: %d   distinct pru_control: %d"
          % (sum(len(v) for v in protosw.values()), len(protosw)))
    for (ur, pc), tbls in sorted(protosw.items(), key=lambda kv: -len(kv[1])):
        print("  pru_control=%#x  (usrreqs=%#x, %d protosw)"
              % (pc, ur, len(tbls)))

    fo_roots = {t["ops"]["ioctl"] for t in fos if t["ops"]["ioctl"]}
    cd_roots = set() if os.environ.get("IOCTL_FILEOPS_ONLY") else {t["d_ioctl"] for t in cds}
    pr_roots = set() if os.environ.get("IOCTL_FILEOPS_ONLY") else {pc for _, pc in protosw}
    roots = sorted(fo_roots | cd_roots | pr_roots)
    if args.seeds:
        roots = sorted(int(x, 16) for x in args.seeds.split(",") if x)
    graph, resolved = build_graph(img, follow_indirect=not args.no_indirect,
                                  max_indirect=args.max_indirect)
    cap = args.max_depth or None
    seen, parent, at_cap = reach(roots, graph, cap)
    print("ioctl roots: %d   reachable funcs: %d   depth cap: %s%s"
          % (len(roots), len(seen), cap if cap else "none",
             ("   funcs at cap: %d" % len(at_cap)) if cap else ""))

    if args.show_roots:
        for r in roots:
            print("  root %#x" % r)

    stores = indexed_stores(img, sorted(seen))
    print("reachable funcs with indexed stores: %d   (total %d stores)"
          % (len({s for s, _, _, _ in stores}), len(stores)))

    # graph boundary: count what is still not followed after indirect
    # resolution, so the reachable set is no longer a silent lower bound.
    indirect = []
    for s in seen:
        for ins in disasm_all(MD, img.rd(s, img.end_of(s) - s), s):
            if ins.mnemonic in ("blr", "braa", "blraa", "braaz", "blraaz", "br"):
                indirect.append((s, ins.address, ins.mnemonic))
    print("indirect call/branch sites in reachable set: %d   "
          "(resolved+followed after indirect: %d edges from %d sites)"
          % (len(indirect), len(resolved),
             len({(r[0], r[1]) for r in resolved})))

    # ---- taint ----
    taint, rounds, converged = taint_all(img, graph, seen, roots)
    tags = collections.Counter()
    tainted = []
    depth_of = seen
    for f, r in taint.items():
        for st in r["stores"]:
            tags[st["tag"]] += 1
            if st["tag"] in ("index", "both"):
                st2 = dict(st)
                st2["depth"] = depth_of.get(f)
                st2["kext"] = None
                st2["path"] = path_to(f, parent, roots)
                tainted.append(st2)
    tainted.sort(key=lambda x: (x["depth"] if x["depth"] is not None else 99,
                                x["func"], x["addr"]))
    print("taint: seeds x1(cmd),x2(data)  functions analysed: %d  rounds: %d "
          "(%s)" % (len(taint), rounds,
                    "converged" if converged else "HIT ROUND CAP"))
    print("store taint tags: index=%d both=%d neither=%d "
          "(value-only-tainted=%d)"
          % (tags["index"], tags["both"], tags["neither"],
             sum(1 for f, r in taint.items() for s in r["stores"]
                 if s["tag"] == "neither" and s["value_tainted"])))
    print("TAINTED CANDIDATES (index|both): %d stores in %d funcs"
          % (len(tainted), len({s["func"] for s in tainted})))

    rows = []
    for s, a, m, t in stores:
        p = path_to(s, parent, roots) if args.paths else None
        rows.append(dict(func=hex(s), depth=seen.get(s), addr=hex(a),
                         mnem=m, text=t,
                         path=[hex(x) for x in p] if p else None))
    if args.show_stores:
        for r in rows:
            print("  d=%-2s %-14s %#010x  %-6s %s"
                  % (r["depth"], r["func"], int(r["addr"], 16),
                     r["mnem"], r["text"]))
            if r["path"]:
                print("       path: %s" % " -> ".join(r["path"]))
    if args.show_tainted:
        for s in tainted:
            print("  d=%-2s %-14s %#010x  %-6s %-24s index=%s"
                  % (s["depth"], hex(s["func"]), s["addr"], s["mnem"],
                     s["text"], s["index"]))
    if args.json:
        json.dump(dict(fileops=fos, cdevsw=cds,
                       protosw=[dict(usrreqs=hex(ur), pru_control=hex(pc),
                                     tables=[hex(a) for a, _, _ in tbls])
                                for (ur, pc), tbls in protosw.items()],
                       roots=[hex(r) for r in roots],
                       reachable={hex(k): v for k, v in seen.items()},
                       depth_cap=cap, funcs_at_cap=[hex(x) for x in at_cap],
                       indirect_sites=[dict(func=hex(f), addr=hex(a), mnem=m)
                                       for f, a, m in indirect],
                       indirect_resolved=[dict(func=hex(f), addr=hex(a),
                                               mnem=m, target=hex(t))
                                          for f, a, m, t in resolved],
                       taint_rounds=rounds,
                       taint_converged=converged,
                       taint_tags=dict(tags),
                       taint={hex(f): dict(entry=r["entry"],
                                           stores=[dict(addr=hex(s["addr"]),
                                                        mnem=s["mnem"],
                                                        text=s["text"],
                                                        tag=s["tag"],
                                                        index=s["index"])
                                                   for s in r["stores"]])
                              for f, r in taint.items()},
                       stores=rows,
                       tainted=[dict(func=hex(s["func"]), addr=hex(s["addr"]),
                                     mnem=s["mnem"], text=s["text"],
                                     tag=s["tag"], index=s["index"],
                                     path=[hex(x) for x in s.get("path", [])],
                                     depth=s["depth"])
                                for s in tainted]),
                open(args.json, "w"), indent=1)
        print("[written %s]" % args.json)


if __name__ == "__main__":
    main()
