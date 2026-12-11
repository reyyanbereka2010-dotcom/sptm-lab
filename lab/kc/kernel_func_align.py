#!/usr/bin/env python3
"""Align the two stripped kernels at *function* granularity and report, per
changed function, which instruction mnemonics were **added** in 24B119.

`kernel_func_match.py` answers "which functions differ" but not "how". For a
security triage the interesting direction is one-sided: a fix usually *adds* a
`cmp` + conditional branch before a store, or adds a call, or adds a load. This
tool aligns the ordered function lists of the two builds (difflib on the
mnemonic-multiset key, so relocation/struct drift cannot perturb the alignment),
pairs the members of each `replace` run positionally, and prints the multiset
delta (B minus A) together with the literals the B function references.

Usage:
  kernel_func_align.py [--json OUT] [--min-bound N] [--all]
    --min-bound N   only show pairs whose B side added >= N branch-ish ops
                    (cmp/tst/ccmp/b.*/cbz/cbnz/tbz/tbnz) -- the shape of a
                    newly inserted bounds check
    --all           show every replace/insert, not just bound-adding ones
"""
import argparse
import collections
import json
import os
import struct
import sys

import capstone
import difflib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import funcstarts  # noqa: E402
from delta_string_fingerprint import KernelStrings  # noqa: E402
from arm64_sweep import disasm_all  # noqa: E402

U32 = lambda b, o: struct.unpack_from("<I", b, o)[0]
U64 = lambda b, o: struct.unpack_from("<Q", b, o)[0]
MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = False

BRANCHISH = ("cmp", "tst", "ccmp", "cbz", "cbnz", "tbz", "tbnz")
BRANCHISH += tuple("b." + c for c in (
    "eq", "ne", "cs", "hs", "cc", "lo", "mi", "pl", "vs", "vc", "hi", "ls",
    "ge", "lt", "gt", "le", "al"))


try:  # device-identity guard: prints the image id, refuses $KC_EXPECT
    import kcimage
except ImportError:  # a bare copy still runs, without the guard
    kcimage = None

def fileset_entry(data, name):
    off = 32
    for _ in range(U32(data, 16)):
        cmd, size = U32(data, off), U32(data, off + 4)
        if cmd == 0x80000035:
            nm = data[off + 32:off + 96].split(b"\0")[0].decode()
            if nm == name:
                return U64(data, off + 16)
        off += size


def segments(data, koff):
    o = koff + 32
    out = []
    for _ in range(U32(data, koff + 16)):
        cmd, size = U32(data, o), U32(data, o + 4)
        if cmd == 0x19:
            nm = data[o + 8:o + 24].split(b"\0")[0].decode()
            out.append((nm, U64(data, o + 24), U64(data, o + 32),
                        U64(data, o + 40), U64(data, o + 48)))
        o += size
    return out


def load(path):
    data = open(path, "rb").read()
    _, _, starts = funcstarts.decode(data, "com.apple.kernel")
    starts = sorted(starts)
    koff = fileset_entry(data, "com.apple.kernel")
    vm, vsz, fo, fsz = next(s[1:] for s in segments(data, koff) if s[0] == "__TEXT_EXEC")
    text = data[fo:fo + fsz]
    funcs = []
    for i, st in enumerate(starts):
        end = starts[i + 1] if i + 1 < len(starts) else st + 0x400
        insns = [ins.mnemonic for ins in disasm_all(MD, text[st - vm:end - vm], st)]
        hist = collections.Counter(insns)
        key = ";".join("%s=%d" % (m, c) for m, c in sorted(hist.items()))
        funcs.append({"start": st, "end": end, "key": key, "hist": hist,
                      "n": len(insns)})
    return funcs


def pairs(A, B):
    """Yield ('replace', ai, bj) and ('insert', None, bj) alignment events."""
    sm = difflib.SequenceMatcher(None, [f["key"] for f in A],
                                 [f["key"] for f in B], autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        if tag == "replace" and (i2 - i1) == (j2 - j1):
            for k in range(i2 - i1):
                yield "replace", i1 + k, j1 + k
        else:
            for j in range(j1, j2):
                yield "insert", None, j


def delta(a_hist, b_hist):
    added = {}
    for m, c in b_hist.items():
        d = c - a_hist.get(m, 0)
        if d > 0:
            added[m] = d
    return added


def bound_gain(added):
    return sum(n for m, n in added.items() if m in BRANCHISH)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--a", default=os.path.join(HERE, "kernel-24A446.decompressed"))
    ap.add_argument("--b", default=os.path.join(HERE, "kernel-24B119.decompressed"))
    ap.add_argument("--json", default=None)
    ap.add_argument("--min-bound", type=int, default=1)
    ap.add_argument("--all", action="store_true")
    args = ap.parse_args()
    if kcimage is not None:
        kcimage.guard_pair(args.a, args.b)

    A = load(args.a)
    B = load(args.b)
    ks = KernelStrings(args.b)

    out = []
    for kind, ai, bj in pairs(A, B):
        b = B[bj]
        if kind == "replace":
            a = A[ai]
            added = delta(a["hist"], b["hist"])
        else:
            added = dict(b["hist"])
        gain = bound_gain(added)
        if not args.all and gain < args.min_bound:
            continue
        rec = {
            "kind": kind,
            "a": A[ai]["start"] if kind == "replace" else None,
            "b": b["start"],
            "a_insns": A[ai]["n"] if kind == "replace" else 0,
            "b_insns": b["n"],
            "bound_gain": gain,
            "added": added,
            "strings": ks.fingerprint(b["start"]),
        }
        out.append(rec)

    out.sort(key=lambda r: (-r["bound_gain"], r["b"]))
    print("pairs passing filter: %d" % len(out))
    for r in out:
        tag = "replace A 0x%x" % r["a"] if r["kind"] == "replace" else "insert      "
        print("\n%s -> B 0x%x   %d->%d insns   bound_gain %d"
              % (tag, r["b"], r["a_insns"], r["b_insns"], r["bound_gain"]))
        add = " ".join("%s+%d" % (m, n) for m, n in
                       sorted(r["added"].items(), key=lambda x: -x[1])[:8])
        print("   added: %s" % (add[:160]))
        for s in r["strings"][:6]:
            print("   | %s" % s.replace("\n", " ")[:130])
    if args.json:
        json.dump(out, open(args.json, "w"), indent=1)
        print("\n[written %s]" % args.json)


if __name__ == "__main__":
    main()
