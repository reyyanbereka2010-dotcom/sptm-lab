#!/usr/bin/env python3
"""Classify and triage every changed iOS 24A446 -> 24B119 core-kernel function.

Candidate matrix over ALL changed pairs.  Each delta is classified with the
available identity evidence:

  * KDK-transferred symbol names (kdk_symbol_keys keys) for both sides;
  * source-file hits from a light literal scan of the function body;
  * added/removed CALLS, canonicalised across builds (a callee is identified by
    its 24A446 mnemonic key, so the header shift between builds does not make
    every call "new");
  * read-modify-write atomics (ldadd/ldclr/ldset/cas/swp) as a refcount signal;
  * control-flow and bound-check mnemonics.

Classification (priority ordered):
  lifetime     RMW atomic added, or a new/removed call to a lifetime verb
               (retain/release/free/dealloc/ref/os_ref)
  behavioral   canonical callee set changed, no lifetime marker
  bounds       bound-check edit: a new conditional branch + bound op added, or
               a localized predicate flip that *replaces* the compare (widened
               operand + inverted branch sense), no callee change
  codegen      only register/width/imm/spill substitutions, no new branch,
               no callee change, no RMW atomic, |net insns| small
  unknown      insufficient signal

Usage: candidate_matrix.py [--json OUT] [--csv OUT] [--min-insns N]
"""
import argparse
import bisect
import collections
import csv
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

import capstone  # noqa: E402
from arm64_sweep import disasm_all  # noqa: E402
import mac_kernel_diff as M  # noqa: E402
import cross_branch_patch_match as CB  # noqa: E402
import kdk_ios_names as KI  # noqa: E402
from delta_string_fingerprint import KernelStrings  # noqa: E402

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = True
MASK = 0xffffffffffffffff

IOS_A = os.path.join(HERE, "kernel-24A446.decompressed")
IOS_B = os.path.join(HERE, "kernel-24B119.decompressed")
CROSS = os.path.join(os.path.dirname(HERE), "tmp_work/cross_branch_84495_candidates.json")

CODEGEN = {
    "ldr", "ldrh", "ldrb", "ldrsb", "ldrsh", "ldrsw", "ldur", "ldurh", "ldurb",
    "ldursw", "ldp", "str", "strh", "strb", "stur", "sturh", "sturb", "stp",
    "mov", "movz", "movk", "movn", "orr", "orn", "and", "lsl", "lsr", "asr",
    "ubfiz", "sbfiz", "ubfx", "sbfx", "add", "sub", "adrp", "adr", "sxtb",
    "sxth", "sxtw", "uxtb", "uxth", "mrs", "msr", "dup", "ins", "movi", "nop",
    "fmadd", "fadd", "fmul", "fmov", "fsub", "mul", "madd", "msub", "smaddl",
    "umaddl", "umulh", "smulh", "rev", "rev16", "rbit", "cls", "clz", "extr",
    "bfi", "bfxil", "cinc", "csinv", "cset", "csetm", "csel", "csinc", "csinv",
    "csneg", "neg", "mvn", "sdiv", "udiv", "ldxr", "ldaxr", "stxr", "stlxr",
    "ldxp", "stxp", "cmn", "cmp",
}
CFG = {"cbz", "cbnz", "tbz", "tbnz", "b.eq", "b.ne", "b.hi", "b.hs", "b.lo",
       "b.ls", "b.mi", "b.pl", "b.vs", "b.vc", "b.gt", "b.ge", "b.lt", "b.le"}
BOUND = {"cmp", "cmn", "ccmp", "ccmn", "tst", "tbnz", "tbz", "brk", "udf",
         "subs", "ands", "sbcs", "adcs", "bics"}
STRONG_ATOM = {"ldadd", "ldadda", "ldaddl", "ldaddal", "ldaddab", "ldaddlb",
               "ldaddalb", "ldclr", "ldclra", "ldclrl", "ldclral", "ldset",
               "ldseta", "ldsetl", "ldsetal", "ldsmax", "ldsmaxl", "ldsmin",
               "ldsminl", "ldumax", "ldumaxl", "ldumin", "lduminl", "cas",
               "casa", "casl", "casal", "casb", "casab", "caslb", "casalb",
               "cash", "cashl", "swp", "swpa", "swpl", "swpal", "swpb"}
LIFE_VERB = re.compile(r"(retain|release|_free$|Free$|dealloc|refcount|os_ref|"
                       r"Deallocate|Retain|Release|os_member_|_drop)")


def load(path):
    d = open(path, "rb").read()
    koff = M.fileset_entry(d, "com.apple.kernel")
    segs = M.segments(d, koff)
    vm, vsz, fo, fsz = next(s[1:] for s in segs if s[0] == "__TEXT_EXEC")
    text = d[fo:fo + fsz]
    funcs, syms = M.build(path)
    return text, vm, funcs, syms


def body(text, vm, funcs, addr):
    starts = [f[0] for f in funcs]
    i = bisect.bisect_left(starts, addr)
    if i >= len(starts) or starts[i] != addr:
        return []
    end = starts[i + 1] if i + 1 < len(starts) else addr + 0x400
    return list(disasm_all(MD, text[addr - vm:end - vm], addr))


def literal_hits(addr, ks):
    try:
        f = ks.fingerprint(addr)
    except Exception:
        return []
    out = []
    for s in f:
        if "/Sources/" in s:
            out.append(s.split("/Sources/")[-1])
        elif s.endswith((".c", ".cpp", ".cc", ".h")):
            out.append(os.path.basename(s))
    return out[:3]


def bound_flip(add, rem, ia, ib, net):
    """True when a *localized* delta flips a bound predicate instead of adding one.

    A bound-check fix can replace rather than add the compare: the fix widens
    the checked quantity and inverts the branch sense, so the compare mnemonic
    count is unchanged and the predicate is swapped (`cmp w9,w10; b.lo` ->
    `cmp x10,w9,uxtw; b.hi`).  Count that as a bound edit, but only for a
    localized change: a wholesale rewrite that incidentally swaps a branch
    (net +/- dozens of insns) is not a bound fix.  Measured on the
    24A446->24B119 kernel scan: +2 true positives (kern-msum16
    0xfffffff00a7b9394, kern-madjsum16 0xfffffff00a7b9148) and 4 further
    same-shape localized edits, with no wholesale rewrite pulled in (the
    ungated rule added 19 rows, mostly net +/-32..77 rewrites).
    """
    branch_repl = (sum(v for k, v in add.items() if k in CFG) > 0
                   and sum(v for k, v in rem.items() if k in CFG) > 0)
    tot_changed = sum(add.values()) + sum(rem.values())
    return (branch_repl
            and any(x.mnemonic in BOUND for x in ia)
            and any(x.mnemonic in BOUND for x in ib)
            and tot_changed <= 12 and abs(net) <= 4)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default=None)
    ap.add_argument("--csv", default=None)
    ap.add_argument("--min-insns", type=int, default=6)
    args = ap.parse_args()

    bykey = KI.kdk_key_names()

    def name_of(k):
        v = bykey.get(k)
        return next(iter(v)) if v and len(v) == 1 else None

    ta, vma, fa, _ = load(IOS_A)
    tb, vmb, fb, _ = load(IOS_B)
    a_start = {f[0]: f for f in fa}
    b_start = {f[0]: f for f in fb}
    a_name = {f[0]: name_of(f[2]) for f in fa}
    b_name = {f[0]: name_of(f[2]) for f in fb}

    _, _, _, changed, _, _ = CB.ios_align()
    b_to_a = {v: k for k, v in changed.items()}

    def canonical(addr, which):
        """Stable callee identity: the 24A446 mnemonic key of the target."""
        f = (a_start if which == "A" else b_start).get(addr)
        if not f:
            return "off:%x" % (addr & 0xFFFFF)
        if which == "A":
            return f[2]
        # B side: map back to its 24A446 partner when it is a changed pair
        aa = b_to_a.get(addr)
        if aa is not None and aa in a_start:
            return a_start[aa][2]
        return f[2]

    def callee_ids(ins, which, name_map):
        out = {}
        for x in ins:
            if x.mnemonic == "bl" and x.operands and \
               x.operands[0].type == capstone.arm64.ARM64_OP_IMM:
                t = x.operands[0].imm & MASK
                out[canonical(t, which)] = name_map.get(t)
        return out

    cross = {}
    if os.path.exists(CROSS):
        for r in json.load(open(CROSS)):
            cross[r["ios_a"]] = r

    ksa = KernelStrings(IOS_A)
    ksb = KernelStrings(IOS_B)

    rows = []
    for a in sorted(changed):
        b = changed[a]
        ia = body(ta, vma, fa, a)
        ib = body(tb, vmb, fb, b)
        if len(ia) < args.min_insns or len(ib) < args.min_insns:
            continue
        ca = callee_ids(ia, "A", a_name)
        cb = callee_ids(ib, "B", b_name)
        new_c = set(cb) - set(ca)
        gone_c = set(ca) - set(cb)
        # names for reporting
        new_names = [cb[k] for k in new_c if cb.get(k)]
        gone_names = [ca[k] for k in gone_c if ca.get(k)]
        life_call = any(LIFE_VERB.search(n) for n in new_names + gone_names)

        ha = collections.Counter(x.mnemonic for x in ia)
        hb = collections.Counter(x.mnemonic for x in ib)
        add = {k: hb[k] - ha.get(k, 0) for k in hb if hb[k] - ha.get(k, 0) > 0}
        rem = {k: ha[k] - hb.get(k, 0) for k in ha if ha[k] - hb.get(k, 0) > 0}
        net = sum(add.values()) - sum(rem.values())
        atom_add = sum(v for k, v in add.items() if k in STRONG_ATOM)
        cfg_add = sum(v for k, v in add.items() if k in CFG)
        bnd_add = sum(v for k, v in add.items() if k in BOUND)
        adds, rems = set(add), set(rem)

        # A bound-check fix can also *replace* rather than add the compare (see
        # `bound_flip`): recover the localized predicate-flip shape that the
        # count-based `bnd_add` rule cannot see.
        bnd_flip = bound_flip(add, rem, ia, ib, net)

        if atom_add or (life_call and (new_c or gone_c)):
            cls = "lifetime"
        elif new_c or gone_c:
            cls = "behavioral"
        elif (bnd_add and cfg_add) or bnd_flip:
            cls = "bounds"
        elif (adds | rems) <= (CODEGEN | BOUND | CFG) and abs(net) <= 2:
            cls = "codegen"
        elif not adds and not rems:
            cls = "codegen"
        else:
            cls = "unknown"

        why = []
        if atom_add:
            why.append("rmw-atom:+%d" % atom_add)
        if new_c or gone_c:
            why.append("callee:+%d/-%d%s" % (
                len(new_c), len(gone_c),
                (" [" + ",".join((sorted(new_names) + sorted(gone_names))[:3])
                 + "]")
                if (new_names or gone_names) else ""))
        if bnd_add:
            why.append("bound-op:%d" % bnd_add)
        if cfg_add:
            why.append("cfg:+%d" % cfg_add)
        if bnd_flip and not (bnd_add and cfg_add):
            why.append("bound-flip")
        why.append("net:%+d" % net)
        why.append("size:%d->%d" % (len(ia), len(ib)))

        rows.append({
            "ios_a": a, "ios_b": b,
            "name_a": a_name.get(a), "name_b": b_name.get(b),
            "files_a": literal_hits(a, ksa), "files_b": literal_hits(b, ksb),
            "klass": cls, "why": ";".join(why),
            "added": add, "removed": rem, "net": net,
            "insns_a": len(ia), "insns_b": len(ib),
            "new_callees": sorted(new_names + gone_names)[:6],
            "both_branch": a in cross,
            "both_identical": bool(cross.get(a, {}).get("b_key_equal")),
        })

    hist = collections.Counter(r["klass"] for r in rows)
    print("classified %d changed pairs" % len(rows))
    for k in ("lifetime", "behavioral", "bounds", "codegen", "unknown"):
        print("  %-10s %4d" % (k, hist.get(k, 0)))
    print("with a KDK name: %d"
          % sum(1 for r in rows if r["name_a"] or r["name_b"]))
    print("with a source-file hit: %d"
          % sum(1 for r in rows if r["files_a"] or r["files_b"]))
    print("both-branch: %d ; identical: %d"
          % (sum(1 for r in rows if r["both_branch"]),
             sum(1 for r in rows if r["both_identical"])))

    for cls in ("lifetime", "behavioral", "bounds", "unknown"):
        sub = [r for r in rows if r["klass"] == cls]
        print("\n== %s (%d) ==" % (cls, len(sub)))
        for r in sub[:25] if cls == "behavioral" else sub:
            nm = r["name_a"] or r["name_b"] or "?"
            fl = (r["files_a"] or r["files_b"])
            print("  %x -> %x  %-34s %-24s %s"
                  % (r["ios_a"], r["ios_b"], nm[:34],
                     (fl[0][:24] if fl else ""), r["why"]))

    if args.json:
        json.dump(rows, open(args.json, "w"), indent=1)
        print("\n[written %s]" % args.json)
    if args.csv:
        with open(args.csv, "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["ios_a", "ios_b", "name_a", "name_b", "klass",
                        "insns_a", "insns_b", "net", "both_branch",
                        "both_identical", "files_a", "files_b", "new_callees",
                        "why"])
            for r in rows:
                w.writerow([hex(r["ios_a"]), hex(r["ios_b"]), r["name_a"] or "",
                            r["name_b"] or "", r["klass"], r["insns_a"],
                            r["insns_b"], r["net"], r["both_branch"],
                            r["both_identical"], "|".join(r["files_a"]),
                            "|".join(r["files_b"]),
                            "|".join(r["new_callees"]), r["why"]])
        print("[written %s]" % args.csv)


if __name__ == "__main__":
    main()
