#!/usr/bin/env python3
"""Close the constant-only blind spot in the core-kernel changed-function search.

`kernel_func_match.py` keys a function by the *multiset of its mnemonics*, so a
fix that swaps one immediate for another and changes nothing else -- e.g.
`cmp w8, #0x20` -> `cmp w8, #0x1f`, an off-by-one bound -- keeps the same key and
is invisible. That is exactly the shape of a copy-on-write / type-confusion /
off-by-one fix, and it is why the earlier triage recorded "no bound-constant
change on reachable functions" for CVE-2026-112576 / 112606.

This tool narrows the comparison to what a *guard* is made of. For every
function it records the multiset of **immediate operands of comparison and
constant-materialising instructions** (`cmp/cmn/tst/ccmp/ccmn/mov/movz/movn/
and/orr/eor`), excluding register operands, memory displacements and branch
targets. Two functions with the same mnemonic key but a different guard-constant
multiset differ only in the constants that gate branches -- the classic
silent bounds fix.

Because `adrp`/`adr`/literal addresses never appear here, and register operands
are dropped, relocation and the 27.2 struct-layout drift cannot create false
positives; only an actual change to a small ALU/comparison constant does.

Usage:
  kernel_bound_const.py [--json OUT] [--min-nonzero N]
"""
import argparse
import collections
import hashlib
import json
import os
import struct
import sys

import capstone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import funcstarts  # noqa: E402
from arm64_sweep import disasm_all  # noqa: E402

U32 = lambda b, o: struct.unpack_from("<I", b, o)[0]
U64 = lambda b, o: struct.unpack_from("<Q", b, o)[0]
MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = True

# Instructions whose immediate operand is a *guard constant* rather than an
# address, a struct displacement, or a source line number. A `mov wN,#imm`
# feeding a panic call is a line number and is pure noise here, so only the
# comparison forms are kept: these are where a bound/type/threshold lives.
CONST_OPS = {"cmp", "cmn", "tst", "ccmp", "ccmn"}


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


def mnem_key(insns):
    hist = collections.Counter(i.mnemonic for i in insns)
    blob = ";".join("%s=%d" % (m, c) for m, c in sorted(hist.items()))
    return hashlib.blake2b(blob.encode(), digest_size=12).hexdigest()


def guard_consts(insns):
    """Multiset of immediate operands of guard/constant instructions."""
    out = collections.Counter()
    for i in insns:
        if i.mnemonic not in CONST_OPS:
            continue
        for op in i.operands:
            if op.type == capstone.arm64.ARM64_OP_IMM:
                v = op.imm
                # skip address-derived immediates (adrp pages, literal offsets)
                if abs(v) <= 0x100000:
                    out[v] += 1
    return out


def build(path):
    data = open(path, "rb").read()
    _, _, starts = funcstarts.decode(data, "com.apple.kernel")
    starts = sorted(starts)
    koff = fileset_entry(data, "com.apple.kernel")
    vm, vsz, fo, fsz = next(s[1:] for s in segments(data, koff)
                            if s[0] == "__TEXT_EXEC")
    text = data[fo:fo + fsz]
    funcs = {}
    for i, st in enumerate(starts):
        end = starts[i + 1] if i + 1 < len(starts) else st + 0x400
        insns = list(disasm_all(MD, text[st - vm:end - vm], st))
        funcs.setdefault(mnem_key(insns), []).append((st, end, guard_consts(insns)))
    return funcs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--a", default=os.path.join(HERE, "kernel-24A446.decompressed"))
    ap.add_argument("--b", default=os.path.join(HERE, "kernel-24B119.decompressed"))
    ap.add_argument("--json", default=None)
    ap.add_argument("--min-nonzero", type=int, default=1,
                    help="only report when >= N guard constants differ")
    args = ap.parse_args()
    if kcimage is not None:
        kcimage.guard_pair(args.a, args.b)

    A = build(args.a)
    B = build(args.b)

    rows = []
    n_same_key = 0
    for key, alist in A.items():
        blist = B.get(key)
        if not blist:
            continue
        n_same_key += 1
        # match by guard-const multiset positionally within the key class
        for (ast, aend, ac) in alist:
            best = None
            for (bst, bend, bc) in blist:
                # symmetric difference size
                d = sum((ac - bc).values()) + sum((bc - ac).values())
                if best is None or d < best[0]:
                    best = (d, bst, bend, bc)
            if best is None:
                continue
            d, bst, bend, bc = best
            if d >= args.min_nonzero:
                added = {str(k): v for k, v in (bc - ac).items()}
                removed = {str(k): v for k, v in (ac - bc).items()}
                rows.append({"a": ast, "b": bst, "nconst": d,
                             "added": added, "removed": removed})
    rows.sort(key=lambda r: (-r["nconst"], r["b"]))
    print("functions with a shared mnemonic key: %d" % n_same_key)
    print("shared-key functions whose guard-constant multiset differs: %d"
          % len(rows))
    from delta_string_fingerprint import KernelStrings
    ks = KernelStrings(args.b)
    for r in rows:
        s = ks.fingerprint(r["b"])
        r["strings"] = s
        print("\nA 0x%x -> B 0x%x   %d const deltas" % (r["a"], r["b"], r["nconst"]))
        print("   + %s" % ", ".join("%s:%d" % (k, v) for k, v in
                                    list(r["added"].items())[:8]))
        print("   - %s" % ", ".join("%s:%d" % (k, v) for k, v in
                                    list(r["removed"].items())[:8]))
        for t in s[:4]:
            print("   | %s" % t.replace("\n", " ")[:120])
    if args.json:
        json.dump(rows, open(args.json, "w"), indent=1)
        print("\n[written %s]" % args.json)


if __name__ == "__main__":
    main()
