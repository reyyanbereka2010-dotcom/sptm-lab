#!/usr/bin/env python3
"""Independently verify the 148 eliminated rows of the 84495 candidate matrix.

The matrix marked 148 rows `eliminated` for two reasons.  This tool re-tests
each reason with a *different* representation than the one that produced it,
and revokes any elimination whose tests do not hold.

Representations used here (none of which is the mnemonic-multiset key or the
mnemonic-delta set used by `candidate_triage.py`):

  * `semclass()`  - semantic class from the capstone opcode id;
  * `skeleton()`  - the ordered projection of the body onto the classes that
                    carry behaviour (call / branch / compare / atomic / fence /
                    assert / acquire-release), i.e. everything except plain
                    loads, stores, arithmetic and markers.  Register
                    allocation, spills, spill-splitting and width selection do
                    not move this projection, so a real guard, lock or extra
                    memory access does.
  * `mem_split()` - memory accesses weighted by registers moved (a `stp`/`ldp`
                    moves two values) and split by base register: only
                    object-relative traffic can carry semantics, while
                    stack-relative traffic is register allocation / spills
                    (`stp → str,str` keeps the weighted stack count).

Elimination of "pure codegen" (75 rows) is confirmed only if the pair really is
the same function and the behaviour skeleton, the call multiset, the
compare/atomic/fence counts and the memory value counts are all unchanged.

Elimination of "fixed-reference match" (73 rows) is confirmed only if BOTH
  (a) the A-side body really is the fixed macOS 26.7.2 body (order-sensitive
      normalised-sequence similarity against the KDK function of the same
      transferred name), and
  (b) the row's A->B delta is spurious, i.e. the ordinal pair is not the same
      function (the change belongs to a mispairing).
If (a) holds but the pair IS the same function and the delta is semantic, the
elimination is revoked and the row is escalated with reason
`fixed-ref-but-real-change`: the A-side merely happens to equal the macOS code,
which does not make the iOS change unreal.

Usage: elimination_verify.py [--json OUT] [--md OUT]
"""
import argparse
import bisect
import collections
import difflib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "lab"))   # arm64_sweep lives in lab/, not lab/kc

import capstone  # noqa: E402
from arm64_sweep import disasm_all  # noqa: E402
import mac_kernel_diff as M  # noqa: E402
import cross_branch_patch_match as CB  # noqa: E402
import kdk_symbol_keys as KK  # noqa: E402
import kdk_ios_names as KI  # noqa: E402
import isa_mnem  # noqa: E402

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = True
G = capstone.arm64
MASK = 0xffffffffffffffff

KDK = os.path.join(ROOT, "lab/tmp_work/kdk_2672/full/KDK.pkg/Payload/System/Library/Kernels/kernel.release.t8142")
KDKSYM = KDK + ".dSYM/Contents/Resources/DWARF/kernel.release.t8142"

# Store/load + atomic-RMW membership is centralised in `isa_mnem` (it used to be
# a hand list here that missed the byte/half RMW forms -- `ldaddh`, `ldseth`,
# `casah`, `swpb` -- and the pair CAS `casp`).
FENCE = {"dmb", "dsb", "isb", "clrex", "yield", "sev", "sevl", "wfe", "wfi"}
MARKER = {"nop", "bti", "hint", "pacibsp", "paciasp", "retab", "autibsp",
          "autiasp", "paciza", "autiza", "xpaclri"}
ASSERT = {"brk", "udf", "hlt", "dcps1", "dcps2", "dcps3"}
# classes whose count must be preserved for the row to stay "codegen"
BEHAVIOUR = ("call", "ret", "jump", "bcond", "cmp", "atom", "fence", "assert",
             "load_acq", "store_rel", "fp")


class Kernel:
    def __init__(self, path):
        d = open(path, "rb").read()
        koff = M.fileset_entry(d, "com.apple.kernel")
        segs = M.segments(d, koff)
        vm, vsz, fo, fsz = next(s[1:] for s in segs if s[0] == "__TEXT_EXEC")
        self.text, self.vm = d[fo:fo + fsz], vm
        self.funcs, _ = M.build(path)
        self.funcs.sort(key=lambda f: f[0])
        self.starts = [f[0] for f in self.funcs]
        self.key = {f[0]: f[2] for f in self.funcs}
        self.bykey = collections.defaultdict(list)
        for f in self.funcs:
            self.bykey[f[2]].append(f[0])
        self._ins, self._tok, self._cls = {}, {}, {}

    def ins(self, addr):
        if addr not in self._ins:
            i = bisect.bisect_left(self.starts, addr)
            if i >= len(self.starts) or self.starts[i] != addr:
                out = []
            else:
                end = self.starts[i + 1] if i + 1 < len(self.starts) else addr + 0x400
                out = list(disasm_all(MD, self.text[addr - self.vm:end - self.vm], addr))
            self._ins[addr] = out
        return self._ins[addr]

    def toks(self, addr):
        if addr not in self._tok:
            self._tok[addr] = [tok(x) for x in self.ins(addr)]
        return self._tok[addr]

    def classes(self, addr):
        if addr not in self._cls:
            self._cls[addr] = [semclass(x) for x in self.ins(addr)]
        return self._cls[addr]


def op_id(ins):
    return MD.insn_name(ins.id)


def _is_fp(n):
    return (n.startswith(("fadd", "fsub", "fmul", "fdiv", "fmla", "fmls", "fmov",
                          "fcmp", "fabs", "fneg", "fsqrt", "scvtf", "ucvtf",
                          "fcvtzs", "fcvtzu", "fmadd", "fmsub", "fnmadd",
                          "fnmsub", "fmax", "fmin", "sq", "uq"))
            or (len(n) > 1 and n[0] in "sdvq" and n[1].isdigit()))


def semclass(ins):
    n = op_id(ins)
    if isa_mnem.is_atomic_rmw(n):
        return "atom"
    if n in FENCE:
        return "fence"
    if n in MARKER:
        return "marker"
    if n in ASSERT:
        return "assert"
    if ins.group(G.ARM64_GRP_CALL):
        return "call"
    if ins.group(G.ARM64_GRP_RET):
        return "ret"
    if n.startswith(("cbz", "cbnz", "tbz", "tbnz")) or ins.mnemonic.startswith("b."):
        return "bcond"
    if ins.group(G.ARM64_GRP_JUMP):
        return "jump"
    if n in ("cmp", "cmn", "ccmp", "ccmn", "tst"):
        return "cmp"
    if n.startswith("ld"):
        return "load_acq" if n in ("ldxr", "ldaxr", "ldxp", "ldaxp") else "load"
    if n.startswith("st"):
        return "store_rel" if n in ("stxr", "stlxr", "stxp", "stlxp") else "store"
    if _is_fp(n):
        return "fp"
    return "arith"


def tok(ins):
    t = [op_id(ins)]
    pc_rel = bool(ins.group(G.ARM64_GRP_JUMP) or ins.group(G.ARM64_GRP_CALL))
    for op in ins.operands:
        if op.type == G.ARM64_OP_IMM:
            t.append("L" if pc_rel else "I")
        elif op.type == G.ARM64_OP_REG:
            r = ins.reg_name(op.reg) or "?"
            t.append("x" if r.startswith("x") else "w" if r.startswith("w") else "r")
        elif op.type == G.ARM64_OP_MEM:
            t.append("M")
        elif op.type == G.ARM64_OP_FP:
            t.append("F")
        elif op.type == G.ARM64_OP_CIMM:
            t.append("C")
        elif op.type == G.ARM64_OP_REG_MRS:
            t.append("S")
        else:
            t.append("?")
    return tuple(t)


def skeleton(ins_list):
    return tuple(semclass(x) for x in ins_list
                 if semclass(x) not in ("arith", "load", "store", "marker"))


def mem_split(ins_list):
    """Memory value traffic split by base register.

    Returns (obj_reads, obj_writes, stack_reads, stack_writes), each weighted by
    the number of registers moved (`ldp`/`stp` move two values, so a spill split
    `stp -> str,str` keeps the weighted stack count).  A base of `sp`/`wsp`/`x29`
    (or no base) is frame/stack traffic: register allocation and spill placement
    may move it, and only object-relative traffic can carry semantics.
    """
    obj_rd = obj_wr = stk_rd = stk_wr = 0
    for x in ins_list:
        c = semclass(x)
        if c not in ("load", "load_acq", "store", "store_rel"):
            continue
        w = 2 if isa_mnem.is_pair_memory(op_id(x)) else 1
        base = None
        for op in x.operands:
            if op.type == G.ARM64_OP_MEM:
                base = x.reg_name(op.mem.base) if op.mem.base else None
        stack = base in ("sp", "wsp", "x29", "w29") or base is None
        if c in ("load", "load_acq"):
            if stack:
                stk_rd += w
            else:
                obj_rd += w
        else:
            if stack:
                stk_wr += w
            else:
                obj_wr += w
    return obj_rd, obj_wr, stk_rd, stk_wr


def callees(ins_list, canonical, k):
    return sorted(canonical(x.operands[0].imm & MASK, k) for x in ins_list
                  if x.group(G.ARM64_GRP_CALL) and x.operands
                  and x.operands[0].type == G.ARM64_OP_IMM)


def seqsim(ta, tb):
    return difflib.SequenceMatcher(None, ta, tb, autojunk=False).ratio()


def load_kdk():
    d = open(KDK, "rb").read()
    segs = KK.macho_segments(d)
    tx = segs.get("__TEXT_EXEC") or segs["__TEXT"]
    names = KK.kdk_names(KDKSYM)
    addrs = sorted(a for a in names if tx[0] <= a < tx[0] + tx[1])
    ins_by_name = {}
    for i, a in enumerate(addrs):
        end = addrs[i + 1] if i + 1 < len(addrs) else tx[0] + tx[1]
        if end <= a or end - a > 0x20000:
            continue
        o = KK.va_to_off(segs, a)
        ins_by_name[names[a]] = list(disasm_all(MD, d[o:o + (end - a)], a))
    return ins_by_name


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--triage", default=os.path.join(ROOT, "lab/tmp_work/candidate_triage.json"))
    ap.add_argument("--json", default=os.path.join(ROOT, "lab/tmp_work/elimination_verify.json"))
    ap.add_argument("--md", default=os.path.join(ROOT, "lab/tmp_work/elimination_verify.md"))
    ap.add_argument("--window", type=int, default=0x40000)
    ap.add_argument("--seq-ok", type=float, default=0.85)
    ap.add_argument("--margin", type=float, default=0.10,
                    help="similarity margin by which an alternate B must beat the "
                         "ordinal B before the pair is re-assigned")
    args = ap.parse_args()

    triage = json.load(open(args.triage))
    eliminated = [r for r in triage if r["verdict"] == "eliminated"]

    A = Kernel(os.path.join(HERE, "kernel-24A446.decompressed"))
    B = Kernel(os.path.join(HERE, "kernel-24B119.decompressed"))
    _, _, _, changed, _, _ = CB.ios_align()
    b2a = {v: k for k, v in changed.items()}

    def canonical(addr, k):
        f = A if k == "A" else B
        g = f.key.get(addr)
        if g is None:
            return "off:%x" % (addr & 0xFFFFF)
        if k == "B":
            aa = b2a.get(addr)
            if aa is not None and aa in A.key:
                return A.key[aa]
        return g

    print("loading KDK bodies ...")
    kdk_ins = load_kdk()
    print("KDK functions: %d" % len(kdk_ins))

    keynames = KI.kdk_key_names()

    def nm(key):
        """Unique transferred symbol name for a mnemonic key, else None."""
        s = keynames.get(key)
        return next(iter(s)) if s and len(s) == 1 else None

    out = []
    for r in eliminated:
        a, b = r["ios_a"], r["ios_b"]
        ia = A.ins(a)
        ta = A.toks(a)
        seq_ord = seqsim(ta, B.toks(b))
        kind = "fixed-reference" if r["attribution"] == "fixed-reference match" else "codegen"
        name = r["name_a"] or r["name_b"]
        # independent name identity: A's key and the ordinal-B key, transferred
        # through the KDK symbol table
        name_a = nm(A.key.get(a))
        name_b_ord = nm(B.key.get(b))

        # Locate the counterpart.  Prefer the ordinal B, but when another B in
        # the window is *clearly* closer, re-pair to it; when the two are a near
        # tie the pairing is ambiguous and the row cannot be adjudicated.
        lo, hi = b - args.window, b + args.window
        scored = sorted(((seqsim(ta, B.toks(f[0])), f[0]) for f in B.funcs
                         if lo <= f[0] <= hi), key=lambda x: -x[0])
        best = scored[0] if scored else (0.0, None)
        pair_ambiguous = False
        b_pair = b
        if best[1] is not None and best[1] != b:
            # an alternate B is a decisive counterpart when it beats the ordinal
            # by the margin, or when it is an (almost) exact match that the
            # ordinal is not, or when the ordinal is a poor match altogether
            decisive = ((best[0] - seq_ord >= args.margin)
                        or (best[0] >= 0.99 and best[0] > seq_ord)
                        or (seq_ord < 0.60 and best[0] > seq_ord + 0.05))
            if decisive:
                b_pair = best[1]
            else:
                pair_ambiguous = True
        ib = B.ins(b_pair)
        seq_ab = seqsim(ta, B.toks(b_pair))
        name_b_best = nm(B.key.get(best[1])) if best[1] else None
        name_b_pair = nm(B.key.get(b_pair))

        ha = collections.Counter(A.classes(a))
        hb = collections.Counter(B.classes(b_pair))
        orda, owra, srda, swra = mem_split(ia)
        ordb, owrb, srdb, swrb = mem_split(ib)
        ska, skb = skeleton(ia), skeleton(ib)
        calla = callees(ia, canonical, "A")
        callb = callees(ib, canonical, "B")
        same_fn = (b_pair == b)

        sem = []            # semantic deltas (object-relative only)
        if ska != skb:
            sem.append("skeleton")
        if calla != callb:
            sem.append("call-multiset")
        for c in BEHAVIOUR:
            if ha.get(c, 0) != hb.get(c, 0):
                sem.append(c)
        if orda != ordb:
            sem.append("object-reads %d->%d" % (orda, ordb))
        if owra != owrb:
            sem.append("object-writes %d->%d" % (owra, owrb))
        if abs(len(ia) - len(ib)) > 2:
            sem.append("size %d->%d" % (len(ia), len(ib)))

        rec = {
            "ios_a": a, "ios_b": b, "ios_b_paired": b_pair, "name": name,
            "kind": kind, "klass": r["klass"],
            "seq_ordinal": round(seq_ord, 3), "seq_ab": round(seq_ab, 3),
            "best_b": best[1], "best_sim": round(best[0], 3),
            "same_function": same_fn, "pair_ambiguous": pair_ambiguous,
            "name_a": name_a, "name_b_ordinal": name_b_ord,
            "name_b_best": name_b_best, "name_b_paired": name_b_pair,
            "mem": {"obj_reads": (orda, ordb), "obj_writes": (owra, owrb),
                    "stack_reads": (srda, srdb), "stack_writes": (swra, swrb)},
            "semantic": sem, "sizes": (len(ia), len(ib)),
        }

        if pair_ambiguous:
            rec["verdict"] = "unresolved"
            rec["category"] = "pairing-ambiguous"
            rec["reason"] = ("ordinal %.2f vs best B `%x` %.2f: near tie, no "
                             "unique counterpart" % (seq_ord, best[1] or 0, best[0]))
        elif kind == "codegen":
            # the row is only a reliable elimination if the behaviour skeleton +
            # object memory accounting are unchanged against the paired B
            # (stack spill traffic is codegen and does not disqualify).
            checks = {
                "no-call-change": calla == callb,
                "skeleton-unchanged": ska == skb,
                "behaviour-counts": all(ha.get(c, 0) == hb.get(c, 0)
                                        for c in BEHAVIOUR),
                "object-reads-unchanged": orda == ordb,
                "object-writes-unchanged": owra == owrb,
                "size-delta<=2": abs(len(ia) - len(ib)) <= 2,
            }
            failed = [k for k, v in checks.items() if not v]
            rec["checks"] = checks
            if not failed:
                rec["verdict"] = "confirmed"
                rec["category"] = "codegen-confirmed"
                rec["reason"] = ("pure codegen: skeleton, calls, compares and object "
                                 "memory accounting all unchanged")
            else:
                rec["verdict"] = "escalated"
                rec["category"] = "codegen-escalated"
                rec["reason"] = ("codegen elimination not confirmed: "
                                 + ", ".join(failed))
        else:
            ki = kdk_ins.get(name) if name else None
            s_kdk = seqsim(ta, [tok(x) for x in ki]) if ki else 0.0
            a_is_fix = bool(ki) and s_kdk >= args.seq_ok
            rec["kdk_seq"] = round(s_kdk, 3)
            if not a_is_fix:
                rec["verdict"] = "escalated"
                rec["category"] = "fixed-ref-key-collision"
                rec["reason"] = ("A-side does not match the KDK body (seq %.2f): the "
                                 "name transfer is a key collision, not a fixed "
                                 "reference" % s_kdk)
            elif b_pair != b:
                # the ordinal B is a different function; the true counterpart is
                # the re-paired B
                if seq_ab >= 0.99:
                    rec["verdict"] = "confirmed"
                    rec["category"] = "fixed-ref-mispaired-unchanged"
                    rec["reason"] = ("A-side matches KDK `%s`; the ordinal B was a "
                                     "different function and the real counterpart "
                                     "`%x` is identical (seq %.2f): A did not change"
                                     % (name, b_pair, seq_ab))
                elif sem:
                    rec["verdict"] = "unresolved"
                    rec["category"] = "fixed-ref-mispaired-changed"
                    rec["reason"] = ("ordinal B was a different function; the real "
                                     "counterpart `%x` (seq %.2f) nevertheless "
                                     "differs: semantic delta [%s]"
                                     % (b_pair, seq_ab, "; ".join(sem)))
                else:
                    rec["verdict"] = "confirmed"
                    rec["category"] = "fixed-ref-mispaired-codegen"
                    rec["reason"] = ("ordinal B was a different function; the real "
                                     "counterpart `%x` (seq %.2f) differs only in "
                                     "codegen" % (b_pair, seq_ab))
            elif not sem:
                rec["verdict"] = "confirmed"
                rec["category"] = "fixed-ref-codegen-only"
                rec["reason"] = ("A-side matches KDK `%s` (seq %.2f); the A->B delta "
                                 "is real but pure codegen" % (name, s_kdk))
            else:
                rec["verdict"] = "escalated"
                rename_hint = (name_b_ord and name_a and name_b_ord != name_a)
                rec["identity"] = ("ordinal B named `%s` (different function)"
                                   % name_b_ord) if rename_hint else (
                    "ordinal B named `%s` (same function)" % name_b_ord
                    if name_b_ord else
                    "ordinal B carries no unique KDK name")
                rec["category"] = ("fixed-ref-rename-mispairing" if rename_hint
                                   else "fixed-ref-but-real-change")
                rec["reason"] = ("A-side matches KDK `%s` (seq %.2f) yet the same "
                                 "function really changes at B (seq %.2f, best %.2f): "
                                 "semantic delta [%s]; %s" %
                                 (name, s_kdk, seq_ab, best[0], "; ".join(sem),
                                  rec["identity"]))
        out.append(rec)

    vc = collections.Counter(r["verdict"] for r in out)
    cc = collections.Counter(r["category"] for r in out)
    print("\neliminated rows re-tested: %d" % len(out))
    print("  " + "  ".join("%s=%d" % (k, v) for k, v in
                           (("confirmed", vc["confirmed"]),
                            ("escalated", vc["escalated"]),
                            ("unresolved", vc["unresolved"]))))
    print("  by category:")
    for k in sorted(cc):
        print("    %-32s %d (verdict %s)" % (k, cc[k],
              next(r["verdict"] for r in out if r["category"] == k)))
    print("\nnon-confirmed rows by category:")
    for cat in sorted(cc):
        if cat in ("codegen-confirmed", "fixed-ref-codegen-only",
                   "fixed-ref-mispaired-unchanged", "fixed-ref-mispaired-codegen"):
            continue
        rows = [r for r in out if r["category"] == cat]
        print("\n  == %s (%d) ==" % (cat, len(rows)))
        for r in rows[:40]:
            print("    %-9s %x %-46s %s"
                  % (r["klass"], r["ios_a"], (r["name"] or "—")[:46],
                     r["reason"][:110]))

    json.dump(out, open(args.json, "w"), indent=1)
    with open(args.md, "w") as fh:
        fh.write("| A (24A446) | name (A key) | ordinal B | paired B | name (ord B) | kind | class | seq ord | seq paired | obj reads A→B | obj writes A→B | semantic delta | verdict | reason |\n")
        fh.write("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|\n")
        for r in out:
            m = r["mem"]
            fh.write("| `%x` | %s | `%x` | `%x` | %s | %s | %s | %.2f | %.2f | %d→%d | %d→%d | %s | **%s** | %s |\n"
                     % (r["ios_a"],
                        (r["name_a"] or r["name"] or "—").replace("|", "\\|"),
                        r["ios_b"], r["ios_b_paired"],
                        (r["name_b_ordinal"] or "—").replace("|", "\\|"),
                        r["kind"], r["klass"], r["seq_ordinal"], r["seq_ab"],
                        m["obj_reads"][0], m["obj_reads"][1],
                        m["obj_writes"][0], m["obj_writes"][1],
                        "; ".join(r["semantic"]) or "—", r["verdict"],
                        r["reason"].replace("|", "\\|")))
    print("\n[written %s, %s]" % (args.json, args.md))


if __name__ == "__main__":
    main()
