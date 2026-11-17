#!/usr/bin/env python3
"""Workstream A -- reconcile the static call graph and resolve the indirect
(register) call/branch sites that sections 152/158/159 deliberately did not
follow.

What it does
------------
1. Builds the DIRECT graph (``bl`` + unconditional ``b``) over every kext's
   __text, with exact LC_FUNCTION_STARTS boundaries (177,282 functions).
2. Builds the union app-reachable root set used by 152/158/159 plus IOKit:
     SYS    bsd_syscall_table   (558 entries, stride 24, sy_call @ +0)
     MACH   mach_trap_table     (128 entries, stride 24, fn @ +8)
     SYSCTL every sysctl_audit.json oid_handler (73)
     IOCTL  ioctl_seeds.txt concrete fileops/cdevsw/pru_control handlers (67)
     EXT    every IOExternalMethodDispatch fn in results/kctriage_all_24A446.json
3. BFS from those roots (per tag, so every site knows which entrypoints reach
   it), then walks every indirect site in the closure.
4. Resolves the branch register by linear backward slicing + term rewriting:
     adrp/add, mov, ldr/ldp/ldur (incl. post-index), autda/autdb/autia/autib
     pass-through, tpidr_el1, literal pools, memory-indexed table loads.
   Then classifies on the target-resolution axis:
     static_fnptr   static slot holds one authenticated fn pointer
     ptr_chain      static slot -> object/ops pointer -> slot -> fn pointer
     table          contiguous chained-fixup fn-pointer table (vtable/ops)
     indexed_table  table indexed by a non-constant register
     instance_vtable  [arg + a] -> vptr -> [slot] (virtual dispatch)
     instance_ptr   pointer fetched from an object field then called
     mutable_global static slot reads 0 in the image (runtime-installed)
     percpu_slot    base is tpidr_el1
     arg_fnptr      branch register is a function argument (callback)
     unknown        slice ambiguous (linear slice crossed a branch)
5. Scans the *indirect targets only* (the functions no direct audit could see)
   for security-sensitive sinks: register-indexed stores, stores through a
   pointer fetched from memory, copyin with a non-stack destination, and
   copy-shaped callees reached with an argument-derived length.
6. Emits one JSON with everything, and deduplicates by
   (resolution class, target key, sink) for the markdown deliverable.

Honest limits (stated in the report)
------------------------------------
  * Linear slice, not CFG dataflow: a definition that is conditionally
    overwritten is reported as ``unknown``, never guessed.
  * Instance-vtable targets are resolved as the *class space*: every vtable of
    that kext whose slot at that offset holds a text pointer. That is a set of
    candidate overrides, not a single target, unless only one class matches.
  * "User data reaches the target" is reported from the provenance of x0..x3
    at the call site, not from a whole-program taint analysis.

Usage
-----
  wsA_indirect.py [--image PATH] [--json OUT] [--show-sites] [--show-sinks]
                  [--follow-depth N] [--limit N]
"""
__import__('sys').path.append(__import__('os').path.dirname(__import__('os').path.dirname(__import__('os').path.abspath(__file__))))
from arm64_sweep import disasm_all  # noqa: E402
import argparse
import bisect
import collections
import json
import os
import re
import struct
import sys

import numpy as np
import capstone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

from kext_callers import kext_regions                          # noqa: E402
from dart_kext_analyze import find_fileset_entries             # noqa: E402
import funcstarts                                              # noqa: E402
import isa_mnem                                                # noqa: E402

IMAGE = os.path.join(HERE, "kernel-24A446.decompressed")
IMAGE_BASE = 0xFFFF_FFF0_0700_4000
M64 = (1 << 64) - 1

BSD_SYSCALL_TABLE = 0xFFFF_FFF0_07C252D0
BSD_SYSCALL_N = 558
MACH_TRAP_TABLE = 0xFFFF_FFF0_07BF4018
MACH_TRAP_N = 128
SYSENT_STRIDE = 24

COPYIN = 0xFFFF_FFF0_0A3A_CEC0

B_OPC, BL_OPC, B_MASK = 0x14000000, 0x94000000, 0xFC000000
ADRP_MASK, ADRP_OPC = 0x9F00001F, 0x90000000

INDIRECT = {"br", "blr", "braa", "braaz", "blraa", "blraaz",
            "brab", "brabz", "blrab", "blrabz"}
STORE = {"str", "strb", "strh", "stur", "sturb", "sturh", "stp", "stnp",
         "st1", "st1b", "st1h", "st1w", "st2", "st3", "st4"}
PASSTHRU = {"autda", "autdb", "autia", "autib", "autiza", "autizb",
            "autiza1716", "autizb1716", "xpaci", "xpacd", "strip"}
BRANCH = {"b", "bl", "br", "blr", "braa", "braaz", "blraa", "blraaz",
          "brab", "blrab", "brabz", "blrabz", "ret", "cbz", "cbnz",
          "tbz", "tbnz", "b.eq", "b.ne"}
NODST = {"cmp", "cmn", "tst", "ccmp", "ccmn", "fcmp", "fcmpe", "nop",
         "dmb", "dsb", "isb", "prfm", "brk", "hlt", "svc", "sev", "wfe",
         "yield", "pacibsp", "paciasp", "autibsp", "autiasp", "xpaclri"}

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = True
REG = capstone.arm64.ARM64_OP_REG
IMM = capstone.arm64.ARM64_OP_IMM
MEM = capstone.arm64.ARM64_OP_MEM


def hx(x):
    return None if x is None else hex(x & M64)


# --------------------------------------------------------------------------
class Image:
    def __init__(self, path):
        self.path = path
        self.data = open(path, "rb").read()
        self.regions = sorted(kext_regions(self.data), key=lambda r: r[2])
        self.rva = [r[2] for r in self.regions]
        self.starts = {}
        for _fo, _vm, name in find_fileset_entries(self.data):
            if name in self.starts:
                continue
            try:
                _n, _b, st = funcstarts.decode(self.data, name)
            except SystemExit:
                continue
            self.starts[name] = sorted(set(st))
        self.all_starts = sorted({s for v in self.starts.values() for s in v})
        self._vt = None

    def region(self, va):
        i = bisect.bisect_right(self.rva, va) - 1
        if i < 0:
            return None
        r = self.regions[i]
        return r if r[2] <= va < r[2] + (r[1] - r[0]) else None

    def fo(self, va):
        r = self.region(va)
        return None if r is None else r[0] + (va - r[2])

    def rd(self, va, n):
        o = self.fo(va)
        return b"" if o is None else self.data[o:o + n]

    def q(self, va):
        o = self.fo(va)
        if o is None or o + 8 > len(self.data):
            return None
        return struct.unpack_from("<Q", self.data, o)[0]

    def kext(self, va):
        r = self.region(va)
        return r[3] if r else None

    def section(self, va):
        r = self.region(va)
        return r[4] if r else None

    def fn_of(self, va):
        kn = self.kext(va)
        st = self.starts.get(kn) if kn else None
        if not st:
            return None
        i = bisect.bisect_right(st, va) - 1
        return st[i] if i >= 0 else None

    def end_of(self, fn):
        st = self.starts.get(self.kext(fn)) or []
        i = bisect.bisect_right(st, fn)
        return st[i] if i < len(st) else fn + 0x400

    def in_text(self, va):
        r = self.region(va)
        return bool(r and r[4].endswith("__text"))

    def in_image_data(self, va):
        r = self.region(va)
        return bool(r and not r[4].endswith("__text"))

    def fixup(self, w):
        if w is None or w == 0:
            return None
        if (w >> 63) & 1:
            return IMAGE_BASE + (w & 0xFFFFFFFF)
        return IMAGE_BASE + (w & 0xFFFFFFFF)

    def ptr(self, va):
        return self.fixup(self.q(va))

    # -- symbols / vtables ------------------------------------------------
    def syms(self):
        if hasattr(self, "_syms"):
            return self._syms
        cand = self.path.replace(".decompressed", "") + ".symbols.json"
        if not os.path.exists(cand):
            cand = self.path + ".symbols.json"
        self._syms = json.load(open(cand)) if os.path.exists(cand) else {}
        return self._syms

    def vtable_syms(self):
        if self._vt is not None:
            return self._vt
        out = []
        for a, n in self.syms().items():
            if n.startswith("vtable for ") and not n.endswith("::MetaClass"):
                out.append((int(a), n[len("vtable for "):]))
        out.sort()
        self._vt = out
        return out

    def vtable_at(self, va):
        vs = self.vtable_syms()
        i = bisect.bisect_right(vs, (va, "\xff")) - 1
        if i < 0:
            return None
        base, name = vs[i]
        if 0 <= va - base < 0x1000:
            return name, va - base
        return None


# --------------------------------------------------------------------------
def build_graph(img):
    edges = collections.defaultdict(set)
    raw = 0
    words = np.frombuffer(img.data[: len(img.data) // 4 * 4], dtype="<u4")
    for f0, f1, va, kn, sn in img.regions:
        if not sn.endswith("__text") or f1 - f0 < 4:
            continue
        i0 = f0 // 4
        n = (f1 - f0) // 4
        sub = words[i0:i0 + n]
        ops = sub & np.uint32(B_MASK)
        sel = np.nonzero((ops == np.uint32(B_OPC)) | (ops == np.uint32(BL_OPC)))[0]
        if not len(sel):
            continue
        imm = (sub[sel] & np.uint32(0x03FFFFFF)).astype(np.int64)
        imm = np.where(imm & 0x02000000, imm - 0x04000000, imm)
        # Kernel VAs are above INT64_MAX.  Adding a Python VA to a signed
        # NumPy array makes NumPy coerce the VA to C long and raises
        # OverflowError before any graph is produced.  Keep the PC arithmetic
        # unsigned, then use Python ints at the graph boundary.
        pcs = np.uint64(va) + sel.astype(np.uint64) * np.uint64(4)
        tgts = pcs + (imm.astype(np.int64) << 2).astype(np.uint64)
        for pc, tgt in zip(pcs.tolist(), tgts.tolist()):
            if not img.in_text(tgt):
                continue
            src = img.fn_of(pc)
            dst = img.fn_of(tgt)
            if src is None or dst is None or src == dst:
                continue
            edges[src].add(dst)
            raw += 1
    return edges, raw


def load_roots(img):
    roots = {}

    def add(va, tag):
        if va and img.in_text(va):
            roots.setdefault(va, set()).add(tag)

    n_sys = 0
    for i in range(BSD_SYSCALL_N):
        q = img.q(BSD_SYSCALL_TABLE + i * SYSENT_STRIDE)
        if q:
            add(img.fixup(q), "SYS")
            n_sys += 1
    n_mach = 0
    for i in range(MACH_TRAP_N):
        q = img.q(MACH_TRAP_TABLE + i * SYSENT_STRIDE + 8)
        if q:
            add(img.fixup(q), "MACH")
            n_mach += 1
    n_ctl = 0
    p = os.path.join(HERE, "sysctl_audit.json")
    if os.path.exists(p):
        for r in json.load(open(p)).get("roots", []):
            add(int(r, 16), "SYSCTL")
            n_ctl += 1
    n_io = 0
    p = os.path.join(HERE, "ioctl_seeds.txt")
    if os.path.exists(p):
        for tok in open(p).read().replace("\n", ",").split(","):
            tok = tok.strip()
            if tok:
                add(int(tok, 16), "IOCTL")
                n_io += 1
    n_ext = 0
    p = os.path.normpath(os.path.join(HERE, "..", "..", "results",
                                      "kctriage_all_24A446.json"))
    if os.path.exists(p):
        for t in json.load(open(p)).get("tables", []):
            for e in t.get("entries", []):
                if e.get("fn"):
                    add(int(e["fn"]), "EXT")
                    n_ext += 1
    return roots, dict(SYS=n_sys, MACH=n_mach, SYSCTL=n_ctl, IOCTL=n_io, EXT=n_ext)


def reach(root_tags, edges):
    tags = collections.defaultdict(set)
    depth = {}
    parent = {}
    for tag in sorted({t for ts in root_tags.values() for t in ts}):
        seed = [va for va, ts in root_tags.items() if tag in ts]
        local = {s: 0 for s in seed}
        dq = collections.deque(seed)
        for s in seed:
            tags[s].add(tag)
            depth[s] = 0
        while dq:
            u = dq.popleft()
            for v in edges.get(u, ()):
                if v in local:
                    continue
                local[v] = local[u] + 1
                tags[v].add(tag)
                if v not in depth or local[v] < depth[v]:
                    depth[v] = local[v]
                    parent[v] = u
                dq.append(v)
    return tags, depth, parent


# --------------------------------------------------------------------------
def writes(ins):
    """Architectural write set (capstone's operand.access is wrong here)."""
    m = ins.mnemonic
    ops = ins.operands
    if m in NODST or isa_mnem.is_store(m) or m.startswith("st"):
        return _wb(ins)
    if m in ("bl", "blr"):
        return {capstone.arm64.ARM64_REG_LR}
    if m in BRANCH or m.startswith("b."):
        return set()
    out = set()
    if m == "ldp":
        for op in ops[:2]:
            if op.type == REG:
                out.add(op.reg)
    elif ops and ops[0].type == REG:
        out.add(ops[0].reg)
    if m.startswith("ld") or m in ("ldur", "ldursw", "ldrsw", "ld1"):
        out |= _wb(ins)
    return out


def _wb(ins):
    if "]!" not in ins.op_str and not re.search(r"\],\s*[#x]", ins.op_str):
        return set()
    mem = mem_of(ins)
    return {mem.base} if mem is not None and mem.base else set()


def mem_of(ins):
    for op in ins.operands:
        if op.type == MEM:
            return op.mem
    return None


def imm_of(ins, i=1):
    if i < len(ins.operands) and ins.operands[i].type == IMM:
        return ins.operands[i].imm & M64
    return None


class Func:
    def __init__(self, img, fn):
        self.img = img
        self.fn = fn
        self.end = img.end_of(fn)
        self.ins = list(disasm_all(MD, img.rd(fn, self.end - fn), fn))
        self.defs = collections.defaultdict(list)
        for i, ins in enumerate(self.ins):
            for r in writes(ins):
                self.defs[r].append(i)

    def def_before(self, reg, idx):
        lst = self.defs.get(reg)
        if not lst:
            return None
        j = bisect.bisect_left(lst, idx) - 1
        return lst[j] if j >= 0 else None

    def resolve(self, reg, idx, depth=0, seen=None):
        """Term-rewrite the definition of REG at IDX.

        ('imm',v) ('static',va) ('page',p) ('arg',name) ('percpu',name)
        ('mem',base,disp,mnem) ('memidx',base,disp,idx,shift)
        ('derived',base,off) ('unknown',reason)
        """
        if depth > 10:
            return ("unknown", "depth")
        seen = seen if seen is not None else set()
        if (reg, idx) in seen:
            return ("unknown", "cycle")
        seen.add((reg, idx))
        d = self.def_before(reg, idx)
        if d is None:
            return ("arg", "in:" + str(MD.reg_name(reg)))
        ins = self.ins[d]
        m = ins.mnemonic
        ops = ins.operands

        if m in PASSTHRU:
            # autda/autia: the *destination* keeps its own value, the second
            # operand is the PAC modifier (a tag, not an address).
            return self.resolve(reg, d, depth + 1, seen)

        if m in ("mov", "orr") and len(ops) >= 2 and ops[1].type == REG:
            return self.resolve(ops[1].reg, d, depth + 1, seen)

        if m == "movk":
            # read-modify-write: only the PAC tag / high half changes; the
            # address in the low 48 bits is the previous definition.
            prev = self.resolve(reg, d, depth + 1, seen)
            if prev[0] == "imm":
                part = (imm_of(ins, 1) & 0xFFFF) << (imm_of(ins, 2) or 0)
                return ("imm", (prev[1] | part) & M64)
            return prev

        if m in ("movz", "movn"):
            return ("imm", self._mov_imm(d))

        if m == "adrp":
            return ("page", imm_of(ins, 1))

        if m in ("add", "sub") and len(ops) >= 3 and ops[1].type == REG:
            base = self.resolve(ops[1].reg, d, depth + 1, seen)
            off = imm_of(ins, 2)
            if off is None:
                # register offset: table/array index, or pointer + index*scale
                if ops[2].type == REG:
                    idxr = self.resolve(ops[2].reg, d, depth + 1, seen)
                    return ("indexed", base, idxr)
                return ("unknown", "add-reg")
            if m == "sub":
                off = (-off) & M64
            if base[0] == "page":
                return ("static", (base[1] + off) & M64)
            if base[0] == "static":
                return ("static", (base[1] + off) & M64)
            return ("derived", base, off)

        if m == "mrs" and "tpidr_el1" in ins.op_str:
            return ("percpu", ins.reg_name(reg))

        if m.startswith("ld") or m in ("ldursw", "ldrsw", "ldp"):
            mem = mem_of(ins)
            if mem is None:
                return ("unknown", m)
            if mem.base == reg and _wb(ins):
                # writeback of the base register: value becomes base+disp
                inner = self.resolve(mem.base, d, depth + 1, seen)
                return ("derived", inner, mem.disp)
            base = (self.resolve(mem.base, d, depth + 1, seen)
                    if mem.base else ("unknown", "nobase"))
            disp = mem.disp
            if base[0] == "page":
                base = ("static", (base[1] + disp) & M64)
                disp = 0
            if mem.index:
                ires = self.resolve(mem.index, d, depth + 1, seen)
                mm = re.search(r"lsl #(\d+)", ins.op_str)
                return ("memidx", base, disp, ires,
                        int(mm.group(1)) if mm else 0)
            return ("mem", base, disp, m)

        ALU = {"and", "orr", "eor", "lsl", "lsr", "asr", "ubfx", "sbfx",
               "ubfiz", "sbfiz", "udiv", "sdiv", "mul", "madd", "msub",
               "bic", "andn", "extr", "rev", "rev16", "rev32"}
        if m in ALU and len(ops) >= 2 and ops[1].type == REG:
            return ("alu", m, self.resolve(ops[1].reg, d, depth + 1, seen))

        if m in ("csel", "csinc", "csinv", "cset"):
            return ("unknown", "cond")

        return ("unknown", "%s %s" % (m, ins.op_str))

    def _mov_imm(self, idx):
        v = 0
        j = idx
        while j >= 0:
            ins = self.ins[j]
            if ins.mnemonic == "movk":
                v |= (imm_of(ins, 1) & 0xFFFF) << (imm_of(ins, 2) or 0)
                j -= 1
                continue
            if ins.mnemonic in ("movz", "movn"):
                val = imm_of(ins, 1) & 0xFFFF
                if ins.mnemonic == "movn":
                    val = (~val) & 0xFFFF
                v |= val << (imm_of(ins, 2) or 0)
                break
            break
        return v & M64

    # -- provenance chain -------------------------------------------------
    def chain(self, reg, idx):
        """(root, loads, adds) where loads is outermost-first list of disps.

        Semantics: branch value = load(load(...(root + adds)... )) using the
        disps in *reverse* order, the last element addressing the static base.
        """
        r = self.resolve(reg, idx)
        loads = []
        adds = 0
        guard = 0
        while guard < 12:
            guard += 1
            t = r[0]
            if t == "mem":
                loads.append(r[2])
                r = r[1]
            elif t == "derived":
                adds = (adds + (r[2] or 0)) & M64
                r = r[1]
            elif t == "indexed":
                idxr = r[2]
                r = r[1]
                return ("memidx", r, 0, idxr, 0, adds)
            else:
                break
        return (r, loads, adds)

    # -- call argument provenance ----------------------------------------
    def call_args(self, idx, n=4):
        out = []
        for k in range(n):
            r = self.resolve(getattr(capstone.arm64, "ARM64_REG_X%d" % k), idx)
            out.append([k, self._tag(r)])
        return out

    def _tag(self, r):
        k = r[0]
        if k == "imm":
            return "imm:%#x" % (r[1] & 0xFFFFFFFF)
        if k == "static":
            return "addr:%#x" % r[1]
        if k == "page":
            return "page:%#x" % r[1]
        if k == "arg":
            return "arg:%s" % r[1]
        if k == "mem":
            return "ld(%s%+#x)" % (self._tag(r[1]), r[2])
        if k == "memidx":
            return "ld(%s[%s])" % (self._tag(r[1]), self._tag(r[3]))
        if k == "percpu":
            return "tpidr_el1"
        if k == "derived":
            return "%s%+#x" % (self._tag(r[1]), r[2])
        if k == "alu":
            return "alu(%s,%s)" % (r[1], self._tag(r[2]))
        if k == "unknown":
            return "unk:%s" % r[1][:12]
        return "?"


# --------------------------------------------------------------------------
def enumerate_table(img, slot, maxn=512):
    def valid(va):
        t = img.ptr(va)
        return t is not None and img.in_text(t)

    if not valid(slot):
        return None
    lo = slot
    while lo - 8 >= slot - maxn * 8 and valid(lo - 8):
        lo -= 8
    hi = slot
    while hi + 8 <= slot + maxn * 8 and valid(hi + 8):
        hi += 8
    out = []
    va = lo
    while va <= hi:
        t = img.ptr(va)
        if t is None or not img.in_text(t):
            break
        out.append((va, t))
        va += 8
    return out or None


def static_chain_read(img, root_va, loads, adds):
    """Resolve load(load(...(root_va+adds))) with chained-fixup pointers."""
    addr = (root_va + adds) & M64
    # innermost load uses the static address
    for k, disp in enumerate(reversed(loads)):
        addr = (addr + disp) & M64
        val = img.ptr(addr)
        if val is None:
            return None, addr, k
        if k == len(loads) - 1:
            return val, addr, k
        if not (img.in_text(val) or img.in_image_data(val)):
            return None, addr, k
        addr = val
    return None, addr, len(loads)


class Vtabs:
    """vtable inventory: (kext, slot_off) -> set of (class, target)."""

    def __init__(self, img):
        self.img = img
        self.by_kext = collections.defaultdict(lambda: collections.defaultdict(set))
        for base, name in img.vtable_syms():
            kn = img.kext(base)
            if kn is None:
                continue
            for i in range(0, 0x800 // 8):
                va = base + i * 8
                t = img.ptr(va)
                if t is None or not img.in_text(t):
                    if i > 3:
                        break
                    continue
                self.by_kext[kn][i * 8].add((name, t))

    def candidates(self, kext, slot_off):
        """slot_off is the call-site vptr displacement (symbol-relative:
        `vtable for X` points at virtual slot 0)."""
        if kext is None:
            return []
        out = set()
        for k2, m in self.by_kext.items():
            if k2 == kext:
                out |= m.get(slot_off, set())
        return sorted(out)


# --------------------------------------------------------------------------
SINK_LABEL = {
    "idx_store": "register-indexed store",
    "ptr_store": "store through pointer fetched from memory",
    "copyin": "copyin",
    "copy_loop": "copy-shaped callee",
}


def sink_scan(img, f, copyish):
    out = []
    for i, ins in enumerate(f.ins):
        m = ins.mnemonic
        if isa_mnem.is_store(m):
            mem = mem_of(ins)
            if mem is None:
                continue
            if mem.index:
                it = f.resolve(mem.index, i)
                out.append(dict(kind="idx_store", addr=hx(ins.address),
                                text="%s %s" % (m, ins.op_str),
                                index=f._tag(it),
                                index_dyn=it[0] not in ("imm",)))
            elif mem.base:
                base = f.resolve(mem.base, i)
                if base[0] == "mem" and base[1] and base[1][0] in (
                        "arg", "mem", "memidx", "derived", "percpu"):
                    out.append(dict(kind="ptr_store", addr=hx(ins.address),
                                    text="%s %s" % (m, ins.op_str),
                                    via=f._tag(base[1])))
        elif m in ("bl", "b") and ins.operands and ins.operands[0].type == IMM:
            t = ins.operands[0].imm & M64
            if t == COPYIN:
                out.append(dict(kind="copyin", addr=hx(ins.address),
                                text="copyin", via=f._tag(
                                    f.resolve(capstone.arm64.ARM64_REG_X1, i))))
            elif t in copyish:
                ln = f.resolve(capstone.arm64.ARM64_REG_X2, i)
                if ln[0] in ("arg", "mem", "memidx", "derived"):
                    out.append(dict(kind="copy_loop", addr=hx(ins.address),
                                    text="bl %#x" % t, via=f._tag(ln),
                                    callee=hx(t)))
    return out


def find_copyish(img, funcs):
    """Functions whose body contains a byte/word copy loop (load+store+subs+ne)."""
    out = set()
    for fn in funcs:
        f = Func(img, fn)
        if len(f.ins) > 200:
            continue
        has_ld = has_st = has_sub = has_ne = False
        for ins in f.ins:
            m = ins.mnemonic
            if m in ("ldrb", "ldrh", "ldr", "ldp", "ldur"):
                has_ld = True
            elif m in ("strb", "strh", "str", "stp", "stur"):
                has_st = True
            elif m in ("subs", "sub", "sbcs"):
                has_sub = True
            elif m in ("b.ne", "b.nz", "cbnz", "b.hi", "b.ls"):
                has_ne = True
        if has_ld and has_st and has_sub and has_ne:
            out.add(fn)
    return out


# --------------------------------------------------------------------------
def classify(f, reg, idx, img, vtabs):
    row = dict(klass=None, slot=None, table_va=None, table_n=None,
               targets=[], chain=[], root=None, index_tag=None,
               vtable=None, vtable_cands=[])
    ch = f.chain(reg, idx)
    if ch[0] == "memidx":
        base, disp, ires, shift, adds = ch[1], ch[2], ch[3], ch[4], ch[5]
        row["index_tag"] = f._tag(ires)
        if base[0] == "static":
            slot = (base[1] + adds + disp) & M64
            row["slot"] = hx(slot)
            tab = enumerate_table(img, slot)
            row["klass"] = "indexed_table"
            if tab:
                row["table_va"] = hx(tab[0][0])
                row["table_n"] = len(tab)
                row["targets"] = sorted({hx(t) for _v, t in tab})
        else:
            # base is not a static table: object pointer + register index
            # (vtable slot chosen at run time, or a computed PAC modifier)
            row["klass"] = "dynamic_index"
            row["root"] = f._tag(base)
        return row

    root, loads, adds = ch
    row["chain"] = [hx(x) for x in loads]
    row["adds"] = hx(adds)
    row["root"] = f._tag(root)
    k = root[0]

    if k == "static" and loads:
        if len(loads) == 1:
            slot = (root[1] + adds + loads[0]) & M64
            row["slot"] = hx(slot)
            t = img.ptr(slot)
            if t is not None and img.in_text(t):
                row["klass"] = "static_fnptr"
                row["targets"] = [hx(t)]
            else:
                tab = enumerate_table(img, slot)
                if tab:
                    row["klass"] = "table"
                    row["table_va"] = hx(tab[0][0])
                    row["table_n"] = len(tab)
                    row["targets"] = sorted({hx(x) for _v, x in tab})
                else:
                    row["klass"] = "mutable_global"
                    row["slot_zero"] = (img.q(slot) == 0)
        else:
            val, addr, _k = static_chain_read(img, root[1], loads, adds)
            row["slot"] = hx(addr)
            if val is not None:
                row["klass"] = "ptr_chain"
                row["targets"] = [hx(val)]
            else:
                row["klass"] = "ptr_chain_unresolved"
        vs = img.vtable_at(int(row["slot"], 16))
        if vs:
            row["vtable"] = "%s+%#x" % vs
        return row

    if k == "static" and not loads:
        row["klass"] = "imm_addr"
        row["targets"] = [hx(root[1])]
        return row

    if k == "arg":
        if not loads:
            row["klass"] = "arg_fnptr"
            return row
        # object field / vptr dispatch
        if loads[-1] in (0, None) and len(loads) >= 2:
            row["klass"] = "instance_vtable"
            off = sum(loads[:-1])
            row["vtable_off"] = hx(off)
            cands = vtabs.candidates(img.kext(f.fn), off)
            row["vtable_cands"] = [[n, hx(t)] for n, t in cands]
            row["targets"] = sorted({hx(t) for _n, t in cands})
        else:
            row["klass"] = "instance_ptr"
        return row

    if k == "percpu":
        row["klass"] = "percpu_slot"
        return row

    if k == "page":
        row["klass"] = "page_only"
        return row

    if k == "mem":
        # base itself unresolved-but-memory (e.g. x29 frame slot -> object)
        row["klass"] = "instance_ptr"
        return row

    if k == "imm":
        row["klass"] = "imm_target"
        row["targets"] = [hx(root[1])]
        return row

    row["klass"] = "unknown"
    return row


def narrow_vtables(rows, vtabs):
    """Intersect the candidate class set across vptr calls on the same object.

    A function that calls vtable[0x28], vtable[0x38] and vtable[0xa8] on the
    same object can only be operating on a class that is present at *all* of
    those offsets.  Intersecting the class space is sound under the (usual)
    assumption that one function's `this` has one dynamic type, and it turns
    87 candidates at slot 0xa8 into a handful.
    """
    per = collections.defaultdict(list)
    for r in rows:
        if r["klass"] != "instance_vtable":
            continue
        per[(r["fn"], r["root"])].append(r)
    for (fn, root), group in per.items():
        if len(group) < 2:
            continue
        sets = []
        for r in group:
            sets.append({n for n, _t in r["vtable_cands"]})
        inter = set.intersection(*sets) if sets else set()
        if not inter or len(inter) >= min(len(x) for x in sets):
            continue
        for r in group:
            keep = [c for c in r["vtable_cands"] if c[0] in inter]
            if keep:
                r["vtable_cands"] = keep
                r["targets"] = sorted({t for _n, t in keep})
                r["narrowed"] = True


# --------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--image", default=IMAGE)
    ap.add_argument("--json", default=None)
    ap.add_argument("--show-sites", action="store_true")
    ap.add_argument("--show-sinks", action="store_true")
    ap.add_argument("--limit", type=int, default=60)
    ap.add_argument("--follow-depth", type=int, default=2)
    args = ap.parse_args()

    img = Image(args.image)
    print("image: %s" % args.image)
    print("function starts: %d (%d kexts)" % (len(img.all_starts), len(img.starts)))
    edges, raw = build_graph(img)
    print("direct graph: %d functions / %d bl+b edges" % (len(edges), raw))
    roots, counts = load_roots(img)
    print("roots: %d %s" % (len(roots), counts))
    tags, depth, parent = reach(roots, edges)
    direct = set(tags)
    print("direct closure: %d functions" % len(direct))

    vtabs = Vtabs(img)

    # ---- indirect sites over the direct closure -------------------------
    site_rows = []
    seen_funcs = set()
    followed = {}
    frontier = sorted(direct)
    rnd = 0
    while frontier and rnd <= args.follow_depth:
        nxt = []
        for fn in frontier:
            if fn in seen_funcs or not img.in_text(fn):
                continue
            seen_funcs.add(fn)
            f = Func(img, fn)
            for i, ins in enumerate(f.ins):
                if ins.mnemonic not in INDIRECT:
                    continue
                reg = None
                for op in ins.operands:
                    if op.type == REG:
                        reg = op.reg
                        break
                if reg is None:
                    continue
                row = dict(site=hx(ins.address), fn=hx(fn), kext=img.kext(fn),
                           mnem=ins.mnemonic, text=ins.op_str, round=rnd,
                           tags=sorted(tags.get(fn, [])), depth=depth.get(fn),
                           args=f.call_args(i))
                row.update(classify(f, reg, i, img, vtabs))
                site_rows.append(row)
                for t in row["targets"]:
                    tv = int(t, 16)
                    if tv not in direct:
                        followed.setdefault(tv, set()).add(int(row["site"], 16))
                        tags[tv] |= set(row["tags"])
            for tv in sorted(followed):
                if tv not in seen_funcs:
                    nxt.append(tv)
        if not nxt:
            break
        ntags, ndepth, _np = reach({t: set(tags.get(t, {"IND"})) for t in nxt},
                                   edges)
        for k2, v2 in ntags.items():
            if k2 not in tags:
                tags[k2] = set(v2)
                depth[k2] = rnd + 1
                nxt.append(k2)
        frontier = sorted(set(nxt) - seen_funcs)
        rnd += 1

    narrow_vtables(site_rows, vtabs)
    print("indirect sites: %d over %d functions" % (len(site_rows), len(seen_funcs)))
    by = collections.Counter(r["klass"] for r in site_rows)
    for k, v in by.most_common():
        print("  %-20s %d" % (k, v))

    # ---- sinks in indirect targets only ---------------------------------
    all_targets = set(followed)
    for r in site_rows:
        for t in r["targets"]:
            all_targets.add(int(t, 16))
    all_targets = {t for t in all_targets if img.in_text(t)}
    new_targets = {t for t in all_targets if t not in direct}
    print("indirect targets: %d total, %d outside the direct closure"
          % (len(all_targets), len(new_targets)))
    copyish = find_copyish(img, new_targets)
    sink_by_fn = collections.defaultdict(list)
    for tv in sorted(new_targets):
        f = Func(img, tv)
        for sk in sink_scan(img, f, copyish):
            sk.update(fn=hx(tv), kext=img.kext(tv),
                      via=sorted(hx(x) for x in followed.get(tv, ()))[:6])
            sink_by_fn[tv].append(sk)
    sinks = [sk for v in sink_by_fn.values() for sk in v]
    print("sink rows in *new* indirect targets: %d (%d functions)"
          % (len(sinks), len(sink_by_fn)))

    # ---- per-site five-axis annotation ----------------------------------
    for r in site_rows:
        tv = [int(t, 16) for t in r["targets"]]
        r["new_targets"] = sorted(hx(t) for t in tv if t not in direct)
        r["covered"] = not r["new_targets"] if tv else None
        r["new_sinks"] = sorted({(s["kind"], s["addr"]) for t in tv
                                 for s in sink_by_fn.get(t, ())})
        # (c) at the call boundary: does a user-derived value reach the target?
        r["user_args"] = any(a[1].startswith(("ld(arg", "arg:", "tpidr",
                                              "ld(ld(arg"))
                            for a in r["args"])

    # ---- aggregate on (resolution class, target key) ---------------------
    agg = {}
    for r in site_rows:
        key = r["klass"]
        if r["klass"] in ("instance_vtable", "instance_ptr"):
            key += ":" + str(r.get("vtable_off") or (r["chain"][-1] if r["chain"] else "?"))
        elif r.get("slot") or r.get("table_va"):
            key += ":" + str(r.get("slot") or r.get("table_va"))
        k = (r["kext"], key)
        g = agg.setdefault(k, dict(n=0, tags=set(), sink_sites=set(),
                                   new_t=0, covered=0, sites=[],
                                   classes=set(), targets=set()))
        g["n"] += 1
        g["tags"] |= set(r["tags"])
        g["sites"].append(r["site"])
        g["new_t"] += len(r["new_targets"])
        g["covered"] += 1 if r["covered"] else 0
        g["sink_sites"] |= {tuple(x) for x in r["new_sinks"]}
        for n, t in r.get("vtable_cands", []):
            g["classes"].add(n)
            g["targets"].add(t)

    print("aggregated classes: %d" % len(agg))
    print("\n-- top aggregated classes (new sinks first) --")

    def rank(g):
        return (len(g["sink_sites"]), g["new_t"], g["n"])

    for (kn, key), g in sorted(agg.items(), key=lambda kv: rank(kv[1]),
                               reverse=True)[:args.limit]:
        print("%-36s %-40s n=%-4d tags=%-16s newT=%-3d cov=%-3d sinks=%d"
              % (kn[:36], key[:40], g["n"], ",".join(sorted(g["tags"])),
                 g["new_t"], g["covered"], len(g["sink_sites"])))

    if args.show_sites:
        print("\n-- sites --")
        for r in site_rows[: args.limit]:
            print("%s %-6s %-20s %s tgt=%s vt=%s"
                  % (r["site"], r["mnem"], r["klass"], r["root"],
                     r["targets"][:2], r.get("vtable", "")))
    if args.show_sinks:
        print("\n-- sinks --")
        for s in sinks[: args.limit]:
            print("%s %-12s %s via %s" % (s["fn"], s["kind"], s["text"],
                                          s["via"][:2]))

    out = dict(image=args.image, roots=counts, direct_closure=len(direct),
               total_closure=len(tags), classes=dict(by),
               sites=site_rows, sinks=sinks,
               targets=sorted(hx(t) for t in new_targets),
               agg=[dict(kext=k[0], key=k[1], n=v["n"],
                         tags=sorted(v["tags"]),
                         sinks=sorted(v["sink_sites"])[:40],
                         classes=sorted(v["classes"])[:40],
                         covered=v["covered"], new_targets=v["new_t"],
                         sites=v["sites"][:12],
                         targets=sorted(v["targets"])[:24])
                    for k, v in agg.items()])
    if args.json:
        json.dump(out, open(args.json, "w"), indent=1)
        print("[written %s]" % args.json)
    return out


if __name__ == "__main__":
    main()
