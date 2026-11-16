#!/usr/bin/env python3
"""T-INPUT-BASE — sweep app-reachable user-client handlers for a memory
access whose base register is a *value read out of the method arguments
struct*, i.e. a user-supplied pointer used as a kernel address.

This is a distinct class from the closed bound hunts:

  * G11 / T-ACCEL-TABLE / T-ACCEL-VCALL asked "is a store indexed or
    lengthed by structureInput without a dominating bound?".
  * G13-G16 asked "does a copyout/copyin/memcpy over-read or overflow?".
  * IOSurface selector-17 field-provenance was one handler and only asked
    whether the 24-byte input becomes a *store* base.

None of those tested the whole app-reachable handler set for the simplest
arbitrary-dereference shape:

    x2      = IOExternalMethodArguments*            (handler ABI)
    xA      = [x2 + off]          ; pointer field   (kernel buf or user VA)
    xV      = [xA + off2]         ; USER DATA       (scalar/struct content)
    ldr/str/ldr ... [xV ...]      ; deref of user data  -> arbitrary

The dispatcher hands the handler a kernel-owned args struct, so every
`[xA + off2]` load returns bytes the app controls (scalarInput array or
structureInput bytes).  Dereferencing such a value as an address is an
arbitrary kernel read/write.  Handlers that pass a user VA to
`IOMemoryDescriptor::withAddressRange(..., task)` are *not* flagged: that
path resolves in the caller's own task and is already closed (STATUS 4,
T-ACCEL-VCALL).

Method (static, read-only):
  roots    = every selector `fn` of the tables whose kext is in
             openable_audit.OPENABLE_KEXTS (436 selectors), sourced from
             results/kctriage_0x18_2026-11-15/kctriage_all_24A446_0x18_validated.json
             UNION every handler of the 14 selector maps
             (results/selmap_census_24A446_2026-11-15/selmap_dispatchers.json)
  taint    = forward register taint over the handler body, following direct
             bl/b to `--depth` levels when a tainted register is passed:
               L_ARGS args ptr (x2 at entry; mov-propagated)
               L_PTR  64-bit pointer field loaded from the args struct
               L_VAL  value read from an L_PTR buffer, or a 32-bit scalar field
                      (both user-controlled)
               L_OFF  untainted object base + user index (bounded-array class)
  flag     = a load/store/indirect-call whose base/target register is L_VAL
             (an arbitrary kernel address / control-flow target)
  weak     = a load/store whose base is L_PTR (normal structureInput buffer)
  idxbase  = a load/store whose base is L_OFF (bounded indexed access)
  argpass  = an L_VAL register passed as a virtual-call argument
  importarg= an L_VAL register passed to a direct bl into a non-text
             (__auth_stubs) target, i.e. the import boundary

Usage:
  input_base_deref.py [kernel.decompressed] [--json OUT] [--depth N]
"""
import argparse
import bisect
import json
import os
import struct
import sys

import capstone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

from kext_callers import kext_regions                      # noqa: E402

BASE = 0xfffffff007004000
BTI_C = 0xD503245F

# taint levels
L_NONE, L_ARGS, L_PTR, L_VAL, L_OFF = 0, 1, 2, 3, 4

LOADS = {"ldr", "ldur", "ldrb", "ldurb", "ldrh", "ldurh", "ldrsw", "ldursb",
         "ldrsh", "ldp", "ldpsw"}
STORES = {"str", "stur", "strb", "sturb", "strh", "sturh", "stp", "stgp"}
CALLS = {"bl", "b"}
ICALLS = {"blr", "br", "braa", "blraa", "braaz", "blraaz", "brab", "blrab"}
# instructions whose operand 0 is a destination register
WRITES_OP0 = {
    "mov", "movz", "movk", "movn", "adrp", "adr", "add", "sub", "subs", "adds",
    "and", "ands", "orr", "eor", "bic", "orn", "eon", "lsl", "lsr", "asr",
    "ubfm", "sbfm", "bfm", "ubfx", "sbfx", "sxtw", "uxtw", "sxtb", "sxth",
    "uxtb", "uxth", "mrs", "rev", "rev16", "rev32", "clz", "rbit", "cinv",
    "mvn", "neg", "negs", "orr", "extr",
}
ARGS_REGS = [f"x{i}" for i in range(8)]


class Image:
    def __init__(self, path):
        self.path = path
        self.d = open(path, "rb").read()
        self.regions = kext_regions(self.d)
        # __text regions only, plus per-kext BTI start cache
        self.text = [(f0, f1, va, kn) for (f0, f1, va, kn, sn) in self.regions
                     if sn in ("__text", "__text_exec")]
        self.text.sort()
        self._starts = {}

    def v2f(self, va):
        for f0, f1, v0, kn in self.text:
            if v0 <= va < v0 + (f1 - f0):
                return f0 + (va - v0)
        return None

    def kext_of(self, va):
        for f0, f1, v0, kn in self.text:
            if v0 <= va < v0 + (f1 - f0):
                return kn
        return None

    def text_range(self, kext):
        lo = hi = None
        for f0, f1, v0, kn in self.text:
            if kn != kext:
                continue
            a, b = v0, v0 + (f1 - f0)
            lo = a if lo is None else min(lo, a)
            hi = b if hi is None else max(hi, b)
        return lo, hi

    def starts_of(self, kext):
        if kext in self._starts:
            return self._starts[kext]
        lo, hi = self.text_range(kext)
        if lo is None:
            self._starts[kext] = []
            return []
        fo = self.v2f(lo)
        s = []
        for i in range((hi - lo) // 4):
            if struct.unpack_from("<I", self.d, fo + i * 4)[0] == BTI_C:
                s.append(lo + i * 4)
        s = sorted(set(s))
        self._starts[kext] = s
        return s

    def fn_end(self, kext, va):
        S = self.starts_of(kext)
        i = bisect.bisect_right(S, va)
        lo, hi = self.text_range(kext)
        return S[i] if i < len(S) else hi


def norm_reg(r):
    """Canonicalize a register name to its 64-bit form so wN and xN share
    one taint entry (wzr -> xzr)."""
    if not r:
        return r
    if r == "wzr":
        return "xzr"
    if len(r) >= 2 and r[0] == "w" and r[1:].isdigit():
        return "x" + r[1:]
    return r


def reg_name(ins, op):
    return norm_reg(ins.reg_name(op.reg))


def taint_of(t, reg):
    return t.get(reg, L_NONE)


def merge_t(t):
    return max(t) if t else L_NONE


ARITH = {"add", "adds", "sub", "subs"}


def propagate_mov(t, ins):
    """dst op0 <- op1/op2 taint for simple data-movement ops.

    `add/sub Rd, Rb, Ri` needs care: when one operand is an untainted object
    base and the other is a user-derived *index*, the result is an
    object+index address (L_OFF) -- the bounded indexed-access class -- not a
    user value used directly as pointer (L_VAL).  Mixing the two would turn
    every bounds-checked array walk into a false arbitrary-address hit.
    """
    if len(ins.operands) < 2:
        return
    dst = ins.operands[0]
    if dst.type != capstone.arm64.ARM64_OP_REG:
        return
    d = reg_name(ins, dst)
    srcs = []
    for op in ins.operands[1:]:
        if op.type == capstone.arm64.ARM64_OP_REG:
            srcs.append(reg_name(ins, op))
    if not srcs:
        t[d] = L_NONE
        return
    if ins.mnemonic in ARITH and len(srcs) == 2:
        a, b = taint_of(t, srcs[0]), taint_of(t, srcs[1])
        if a == L_NONE and b == L_NONE:
            t[d] = L_NONE
        elif a == L_NONE:
            t[d] = L_OFF                      # object base + user index
        elif b == L_NONE:
            t[d] = a                          # user value + constant/object
        else:
            t[d] = max(a, b)
        return
    t[d] = max(taint_of(t, r) for r in srcs)


CALLER_SAVED = [f"x{i}" for i in range(19)] + [f"w{i}" for i in range(19)]


def clobber_callers(t):
    for r in CALLER_SAVED:
        t[r] = L_NONE


def scan_function(im, md, kext, va, entry_taint, depth, budget, out, seen, root=None):
    if root is None:
        root = va
    key = (va, tuple(sorted(entry_taint.items())))
    if key in seen or budget[0] <= 0:
        return
    seen.add(key)
    budget[0] -= 1

    end = im.fn_end(kext, va)
    fo = im.v2f(va)
    if fo is None:
        return
    code = im.d[fo:fo + (end - va)]
    insns = list(md.disasm(code, va))
    if not insns:
        return

    t = dict(entry_taint)
    for ins in insns:
        m = ins.mnemonic
        # --- memory accesses -------------------------------------------------
        if m in LOADS:
            ops = ins.operands
            if m in ("ldp", "ldpsw") and len(ops) >= 3:
                mem = ops[2]
                dests = [reg_name(ins, ops[0]), reg_name(ins, ops[1])]
            elif len(ops) >= 2 and ops[1].type == capstone.arm64.ARM64_OP_MEM:
                mem = ops[1]
                dests = [reg_name(ins, ops[0])]
            else:
                mem = None
                dests = []
            if mem is not None and mem.type == capstone.arm64.ARM64_OP_MEM:
                b = norm_reg(ins.reg_name(mem.mem.base)) if mem.mem.base else None
                bt = taint_of(t, b) if b else L_NONE
                lvl = L_NONE
                if bt == L_ARGS:
                    # IOExternalMethodArguments: 64-bit fields are pointers
                    # (scalarInput/structureInput/structureOutput), 32-bit
                    # fields are scalars (counts/sizes/selector).  A scalar is
                    # user data; a pointer's *contents* are user data.
                    raw0 = ins.reg_name(ins.operands[0].reg) \
                        if ins.operands[0].type == capstone.arm64.ARM64_OP_REG else ""
                    wide = raw0.startswith("x")
                    lvl = L_PTR if wide else L_VAL
                elif bt == L_PTR:
                    lvl = L_VAL
                elif bt == L_VAL:
                    out["flags"].append({"va": ins.address, "kind": "load-deref-input",
                                         "insn": f"{m} {ins.op_str}", "base": b,
                                         "kext": kext, "root": root})
                    lvl = L_VAL
                elif bt == L_OFF:
                    out["idxbase"].append({"va": ins.address, "kind": "load-obj+index",
                                           "insn": f"{m} {ins.op_str}", "base": b,
                                           "kext": kext, "root": root})
                    lvl = L_OFF
                for dreg in dests:
                    t[dreg] = lvl
            else:
                for dreg in dests:
                    t[dreg] = L_NONE
        elif m in STORES:
            ops = ins.operands
            mem = None
            if len(ops) >= 2 and ops[-1].type == capstone.arm64.ARM64_OP_MEM:
                mem = ops[-1]
            if mem is not None and mem.type == capstone.arm64.ARM64_OP_MEM:
                b = norm_reg(ins.reg_name(mem.mem.base)) if mem.mem.base else None
                bt = taint_of(t, b) if b else L_NONE
                if bt == L_VAL:
                    out["flags"].append({"va": ins.address, "kind": "store-deref-input",
                                         "insn": f"{m} {ins.op_str}", "base": b,
                                         "kext": kext, "root": root})
                elif bt == L_OFF:
                    out["idxbase"].append({"va": ins.address, "kind": "store-obj+index",
                                           "insn": f"{m} {ins.op_str}", "base": b,
                                           "kext": kext, "root": root})
                elif bt == L_PTR:
                    out["weak"].append({"va": ins.address, "kind": "store-to-argptr",
                                        "insn": f"{m} {ins.op_str}", "base": b,
                                        "kext": kext, "root": root})
        elif m in CALLS:
            tv = target_of(ins)
            if m == "bl" and tv is not None and im.kext_of(tv) is None:
                # out-of-kext import: record user *values* handed to it (a
                # buffer pointer/length is normal; a bare value used as an
                # address inside the import is outside this sweep)
                imp = {f"x{i}": taint_of(t, f"x{i}") for i in range(8)}
                imp = {k: v for k, v in imp.items() if v == L_VAL}
                if imp:
                    out["importarg"].append({"va": ins.address,
                                             "kind": "direct-call-import-input",
                                             "insn": f"{m} {ins.op_str}", "taint": imp,
                                             "target": tv, "kext": kext, "root": root})
            # pass tainted argument registers into a direct callee
            if tv is not None and im.kext_of(tv) is not None and depth > 0:
                argt = {f"x{i}": taint_of(t, f"x{i}") for i in range(8)}
                argt = {k: v for k, v in argt.items() if v}
                if argt:
                    scan_function(im, md, im.kext_of(tv), tv, argt, depth - 1,
                                  budget, out, seen, root)
            # AAPCS64: x0-x18 are caller-saved; their values are undefined
            # after a call.  Not modelling the callee's return value keeps the
            # sweep conservative (no false read/write from a returned ptr).
            clobber_callers(t)
        elif m in ICALLS:
            ops = ins.operands
            treg = reg_name(ins, ops[0]) if ops and \
                ops[0].type == capstone.arm64.ARM64_OP_REG else None
            if treg and taint_of(t, treg) >= L_VAL:
                out["flags"].append({"va": ins.address,
                                     "kind": "indirect-call-user-target",
                                     "insn": f"{m} {ins.op_str}", "base": treg,
                                     "kext": kext, "root": root})
            # passing a user-data value as an *argument* to a virtual method is
            # normal (buffer ptr / length); recorded, not flagged
            argp = {f"x{i}": taint_of(t, f"x{i}") for i in range(8)}
            argp = {k: v for k, v in argp.items() if v == L_VAL}
            if argp:
                out["argpass"].append({"va": ins.address,
                                       "kind": "indirect-call-arg-input",
                                       "insn": f"{m} {ins.op_str}", "taint": argp,
                                       "kext": kext, "root": root})
            clobber_callers(t)
        # --- register writes -------------------------------------------------
        if m in WRITES_OP0:
            propagate_mov(t, ins)
        elif m in ("ldr", "ldur", "ldrb", "ldurb", "ldrh", "ldurh", "ldrsw",
                   "ldursb", "ldrsh", "ldp", "ldpsw"):
            pass  # handled above
        else:
            # conservative: clear op0 if it is a plain dest reg and the
            # mnemonic is not purely a compare/test/branch
            if m not in ("cmp", "cmn", "tst", "ccmp", "ccmn", "b", "bl",
                         "cbz", "cbnz", "tbz", "tbnz", "ret", "nop", "bti",
                         "pacibsp", "autibsp", "dmb", "dsb", "isb"):
                if ins.operands and ins.operands[0].type == capstone.arm64.ARM64_OP_REG:
                    t[reg_name(ins, ins.operands[0])] = L_NONE


def target_of(ins):
    if not ins.operands:
        return None
    op = ins.operands[0]
    if op.type == capstone.arm64.ARM64_OP_IMM:
        return op.imm & 0xFFFFFFFFFFFFFFFF
    return None


def load_roots():
    import ast
    roots = {}
    # single source of truth for "app-openable": openable_audit.OPENABLE_KEXTS
    src = open(os.path.join(HERE, "openable_audit.py")).read()
    openable = set()
    for node in ast.parse(src).body:
        if isinstance(node, ast.Assign) and any(
                getattr(t, "id", None) == "OPENABLE_KEXTS" for t in node.targets):
            openable = set(ast.literal_eval(node.value))
            break
    # every selector of every table in an app-openable kext (436 selectors)
    p = "results/kctriage_0x18_2026-11-15/kctriage_all_24A446_0x18_validated.json"
    if os.path.exists(p):
        d = json.load(open(p))
        for t in d.get("tables", []):
            if t.get("kext") not in openable:
                continue
            for e in t.get("entries", []):
                fn = e.get("fn")
                if fn:
                    roots.setdefault(int(fn), set()).add(t.get("kext", "?"))
    # outputs-only audit table (kept as a cross-check; subset of the above)
    p = "results/kctriage_0x18_2026-11-15/openable_audit_0x18.json"
    if os.path.exists(p):
        d = json.load(open(p))
        for row in d.get("tables", []):
            fn = int(row["fn"], 16)
            roots.setdefault(fn, set()).add(row.get("kext", "?"))
    # selector-map family (getTargetAndMethodForIndex / getTargetAndTrapForIndex)
    p = "results/selmap_census_24A446_2026-11-15/selmap_dispatchers.json"
    if os.path.exists(p):
        d = json.load(open(p))
        for m in d.get("maps", []):
            for h in m.get("handlers", []):
                roots.setdefault(int(h, 16), set()).add(m.get("kext", "?"))
    return roots


def load_trap_roots():
    """Roots for the *trap* ABI: every handler of the 6 getTargetAndTrapForIndex
    maps.  These are entered with `{x1..x6: L_VAL}` (user raw uintptr_t scalars),
    x0 = the kernel target object (untainted) -- see result doc §7."""
    roots = {}
    p = "results/selmap_census_24A446_2026-11-15/selmap_dispatchers.json"
    if os.path.exists(p):
        d = json.load(open(p))
        for m in d.get("maps", []):
            if m.get("kind") != "getTargetAndTrapForIndex":
                continue
            for h in m.get("handlers", []):
                roots.setdefault(int(h, 16), set()).add(m.get("kext", "?"))
    return roots


# entry taint per ABI: method = args struct in x2; trap = raw scalars in x1..x6
def entry_taint(abi):
    if abi == "trap":
        return {f"x{i}": L_VAL for i in range(1, 7)}
    return {"x2": L_ARGS}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("image", nargs="?", default=os.path.join(
        HERE, "kernel-24A446.decompressed"))
    ap.add_argument("--json")
    ap.add_argument("--depth", type=int, default=2)
    ap.add_argument("--show", type=int, default=40)
    ap.add_argument("--abi", choices=["method", "trap"], default="method",
                    help="method=IOExternalMethodDispatch (args in x2); "
                         "trap=IOConnectTrapN (user scalars in x1..x6)")
    args = ap.parse_args()

    im = Image(args.image)
    md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
    md.detail = True
    if args.abi == "trap":
        roots = load_trap_roots()
        print(f"trap handler roots: {len(roots)} (getTargetAndTrapForIndex maps)")
    else:
        roots = load_roots()
        print(f"handler roots: {len(roots)} (openable tables + selector maps)")

    out = {"flags": [], "weak": [], "idxbase": [], "argpass": [], "importarg": [], "handlers": 0}
    seen = set()
    budget = [200000]
    for va in sorted(roots):
        kext = im.kext_of(va)
        if kext is None:
            continue
        out["handlers"] += 1
        scan_function(im, md, kext, va, entry_taint(args.abi), args.depth, budget, out, seen)

    # dedupe by (va, kind)
    for k in ("flags", "weak", "idxbase", "argpass", "importarg"):
        seenk = set()
        uniq = []
        for r in out[k]:
            key = (r["va"], r["kind"])
            if key in seenk:
                continue
            seenk.add(key)
            uniq.append(r)
        out[k] = uniq

    print(f"handlers scanned : {out['handlers']}")
    print(f"FUNC BUDGET left : {budget[0]}")
    print(f"strong flags     : {len(out['flags'])}")
    print(f"weak (argptr)    : {len(out['weak'])}")
    print(f"obj+index bases  : {len(out['idxbase'])}")
    print(f"user-data argpass: {len(out['argpass'])}")
    print(f"import-arg sites : {len(out['importarg'])}")

    def show(rows, title, n):
        print(f"\n=== {title} ===")
        for r in rows[:n]:
            print(f"  {r['va']:#x}  {r['kext']}  {r['kind']}")
            print(f"      {r['insn']}")

    show(out["flags"], "STRONG: user data used as an address / call target", args.show)
    show(out["idxbase"], "informational: object base + user index (bounded-array class)", min(args.show, 5))
    show(out["argpass"], "informational: user data passed as a virtual-call argument", min(args.show, 5))
    show(out["importarg"], "informational: user value passed to an out-of-kext import", min(args.show, 10))

    if args.json:
        json.dump(out, open(args.json, "w"), indent=1)
        print(f"\njson -> {args.json}")


if __name__ == "__main__":
    main()
