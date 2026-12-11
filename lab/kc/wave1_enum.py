#!/usr/bin/env python3
"""Wave1 axis-B enumeration: ALL changed core-kernel functions 23E254 -> 23F77.

Distinct from the prior guard-before-store pass (cve28972_23e254_23f77_named_delta):
this enumerates every *changed* function (not just guard-shaped ones), with the
instruction-level hunk delta on each side, and classifies every inserted hunk by
semantic (guard-before-store / memmove-bound / pointer-validation / refcount /
other).  Names come from the KDK name chain for both builds.

Reuses lab/kc/funcstarts.decode + the cached funcs_*.json boundaries, and the
namechain cache under the opencode temp dir.
"""
import bisect
import collections
import difflib
import json
import os
import re
import sys

import capstone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import funcstarts as FS  # noqa: E402
from arm64_sweep import disasm_all  # noqa: E402

T = "/private/var/folders/pk/svbtr4r914q3cry634c3p_v80000gn/T/opencode/namechain"
KB = 0xfffffff007004000
A_PATH = os.path.join(HERE, "23E254/23E254__iPhone17,5/kernelcache.release.iPhone17,5")
B_PATH = os.path.join(HERE, "26.5/23F77__iPhone17,5/kernelcache.release.iPhone17,5")

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = True
MD.skipdata = True

NUM = re.compile(r"#-?(0x[0-9a-fA-F]+|\d+)")
CMP = {"cmp", "ccmp", "cmn", "tst", "ands", "subs", "negs", "bics"}
BR = ({"b.eq", "b.ne", "b.hs", "b.lo", "b.hi", "b.ls", "b.gt", "b.ge", "b.lt",
       "b.le", "cbz", "cbnz", "tbz", "tbnz"})
STORE = {"str", "strb", "strh", "stur", "sturb", "sturh", "stp", "stnp",
         "stlr", "stlrb", "stllr", "stxr", "swpal", "ldadd", "cas", "stset"}
LOAD = {"ldr", "ldrb", "ldrh", "ldur", "ldurb", "ldurh", "ldrsw", "ldp", "ldnp",
        "ldar", "ldarh", "ldaxr", "ldxr"}
COPY = {"bl"}
COPYNAMES = ("memmove", "memcpy", "__memcpy", "__memmove", "bcopy", "copyin",
             "copyout", "uiomove", "__copyin", "__copyout", "copyinstr",
             "copyoutstr", "memset_chk", "__memcpy_chk", "memmove_chk",
             "copyin_word", "copyio")


try:  # device-identity guard: prints the image id, refuses $KC_EXPECT
    import kcimage
except ImportError:  # a bare copy still runs, without the guard
    kcimage = None

def norm(i):
    return (i.mnemonic + " " + NUM.sub("#I", i.op_str)).strip()


def load_funcs(tag):
    return json.load(open(os.path.join(T, "funcs_%s.json" % tag)))


def load_names(tag):
    p = os.path.join(T, "names_%s.json" % tag)
    if not os.path.exists(p):
        p = os.path.join(T, "names_chain.json")
    d = json.load(open(p))
    return {int(k): v for k, v in d.items()}


NAMES_A = load_names("chain")
NAMES_B = load_names("23F77") if os.path.exists(os.path.join(T, "names_23F77.json")) \
    else load_names("a446_full")


def dis(img, va, ln):
    off = va - KB
    return list(MD.disasm(img[off:off + ln], va))


def main():
    if kcimage is not None:
        kcimage.guard_pair(A_PATH, B_PATH)
    A = open(A_PATH, "rb").read()
    B = open(B_PATH, "rb").read()
    fa = load_funcs("23E254")
    fb = load_funcs("23F77")
    endsA = {f["start"]: min(f["end"], f["start"] + 0x9000) for f in fa}
    endsB = {f["start"]: min(f["end"], f["start"] + 0x9000) for f in fb}
    print("A funcs", len(fa), "B funcs", len(fb))

    ka = [f["key"] for f in fa]
    kb = [f["key"] for f in fb]
    sm = difflib.SequenceMatcher(None, ka, kb, autojunk=False)
    changed = []   # (a_va,b_va,kind)
    newB, goneA = [], []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        if tag == "replace" and (i2 - i1) == (j2 - j1):
            for k in range(i2 - i1):
                changed.append((fa[i1 + k]["start"], fb[j1 + k]["start"]))
        else:
            for j in range(j1, j2):
                newB.append(fb[j]["start"])
            for i in range(i1, i2):
                goneA.append(fa[i]["start"])
    print("candidate replaced pairs:", len(changed), "newB:", len(newB),
          "goneA:", len(goneA))

    out = []
    for a, b in changed:
        la = endsA.get(a, a + 0x2000) - a
        lb = endsB.get(b, b + 0x2000) - b
        ia = [norm(x) for x in dis(A, a, la)]
        ib = [norm(x) for x in dis(B, b, lb)]
        if not ia or not ib:
            continue
        m = difflib.SequenceMatcher(None, ia, ib, autojunk=False)
        r = m.ratio()
        # collect inserted B hunks and deleted A hunks
        ins_b = []
        for tg, x1, x2, y1, y2 in m.get_opcodes():
            if tg in ("insert", "replace") and y2 > y1:
                ins_b.append((y1, y2))
        # strings
        sa = strings(A, a, la)
        sb = strings(B, b, lb)
        shared = sorted(sa & sb)
        na = NAMES_A.get(a)
        nb = NAMES_B.get(b)
        out.append(dict(a=a, b=b, na=na, nb=nb, nA=len(ia), nB=len(ib),
                        r=round(r, 3), shared=shared, ins_b=ins_b,
                        ib=ib))
    json.dump([{k: v for k, v in o.items() if k != "ib"} for o in out],
              open("/tmp/wave1_changed.json", "w"))
    # classify each
    rowsl = []
    for o in out:
        cls = classify(o)
        rowsl.append((cls["score"], o, cls))
    rowsl.sort(key=lambda z: -z[0])
    print("\n== changed functions with an inserted hunk, ranked ==")
    for score, o, cls in rowsl:
        if not o["ins_b"]:
            continue
        nm = (o["na"] or o["nb"] or "?")
        print("r=%.2f A=%#x n=%d->%d  %-42s  %s" %
              (o["r"], o["a"], o["nA"], o["nB"], nm[:42],
               ",".join(cls["tags"]) or "recompile"))
    return out


def strings(img, va, ln):
    out = set()
    off = va - KB
    ins = list(MD.disasm(img[off:off + ln], va))
    for i in range(len(ins) - 2):
        x, y, z = ins[i], ins[i + 1], ins[i + 2]
        if x.mnemonic == "adrp" and y.mnemonic == "add" and len(y.operands) >= 3:
            try:
                tgt = (x.operands[1].imm & 0xffffffffffffffff) + (y.operands[2].imm & 0xffffffffffffffff)
                s = img[tgt - KB:tgt - KB + 96].split(b"\0")[0]
                s = s.decode("utf-8", "replace")
                if len(s) >= 5 and all(32 <= ord(c) < 127 for c in s):
                    out.add(s)
            except Exception:
                pass
    return out


def classify(o):
    """Semantic tags for the B-side inserted hunks of one pair."""
    ib = o["ib"]
    tags = []
    detail = []
    for (y1, y2) in o["ins_b"]:
        blk = ib[y1:y2]
        ahead = ib[y2:y2 + 12]
        mn = [t.split(" ")[0] for t in blk]
        if any(t in CMP for t in mn) and any(t in BR for t in mn):
            if any(t in STORE for t in [x.split(" ")[0] for x in ahead]):
                tags.append("guard->store")
                detail.append((y1, y2, "guard->store", blk, ahead))
            elif any(t in LOAD for t in [x.split(" ")[0] for x in ahead]):
                tags.append("guard->load")
                detail.append((y1, y2, "guard->load", blk, ahead))
            else:
                tags.append("guard")
                detail.append((y1, y2, "guard", blk, ahead))
        if any(("min" in t or "csel" in t or "csneg" in t or "csinv" in t)
               for t in [t.replace(" ", "") for t in blk]):
            tags.append("clamp/min")
            detail.append((y1, y2, "clamp/min", blk, ahead))
    return dict(tags=sorted(set(tags)), detail=detail,
                score=3 * tags.count("guard->store") + 2 * tags.count("guard->load")
                + tags.count("clamp/min") + len(tags))


if __name__ == "__main__":
    main()
