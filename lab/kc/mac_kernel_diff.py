#!/usr/bin/env python3
"""Function-level diff for macOS kernelcaches (fileset `com.apple.kernel`).

The iOS `com.apple.kernel` is stripped, but the macOS kernelcache keeps an
LC_SYMTAB with the exported core symbols and is built from the same XNU tree.
This tool is the macOS-side counterpart to `kernel_func_match.py`: it splits
each build with LC_FUNCTION_STARTS, keys every function by the multiset of its
instruction mnemonics, aligns the two ordered function lists with difflib, and
reports the paired changes together with the symbol name and the mnemonics that
were added on the B side.

Usage:
  mac_kernel_diff.py --a OLD --b NEW [--json OUT] [--min-added N] [--all]
"""
import argparse
import collections
import difflib
import hashlib
import json
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

from arm64_sweep import disasm_all  # noqa: E402
import capstone  # noqa: E402
import funcstarts  # noqa: E402

U32 = lambda b, o: struct.unpack_from("<I", b, o)[0]
U64 = lambda b, o: struct.unpack_from("<Q", b, o)[0]
MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = False

FS_ENTRY = 0x80000035
SEGMENT = 0x19
SYMTAB = 0x2


try:  # device-identity guard: prints the image id, refuses $KC_EXPECT
    import kcimage
except ImportError:  # a bare copy still runs, without the guard
    kcimage = None

def fileset_entry(data, name):
    off = 32
    for _ in range(U32(data, 16)):
        cmd, size = U32(data, off), U32(data, off + 4)
        if cmd == FS_ENTRY:
            nm = data[off + 32:off + 96].split(b"\0")[0].decode()
            if nm == name:
                return U64(data, off + 16)
        off += size
    raise KeyError(name)


def segments(data, koff):
    out = []
    off = koff + 32
    for _ in range(U32(data, koff + 16)):
        cmd, size = U32(data, off), U32(data, off + 4)
        if cmd == SEGMENT:
            nm = data[off + 8:off + 24].split(b"\0")[0].decode()
            out.append((nm, U64(data, off + 24), U64(data, off + 32),
                        U64(data, off + 40), U64(data, off + 48)))
        off += size
    return out


def cstr(data, off):
    end = data.find(b"\0", off)
    return data[off:end].decode("utf-8", "replace")


def symbols(data, koff):
    """address -> exported name, from the entry's LC_SYMTAB."""
    symoff = nsyms = stroff = None
    off = koff + 32
    for _ in range(U32(data, koff + 16)):
        cmd, size = U32(data, off), U32(data, off + 4)
        if cmd == SYMTAB:
            symoff, nsyms, stroff, _ = struct.unpack_from("<IIII", data, off + 8)
        off += size
    out = {}
    if symoff is None:
        return out
    for i in range(nsyms):
        o = symoff + 16 * i
        strx, ntype, nsect, ndesc, nval = struct.unpack_from("<IBBHQ", data, o)
        if ntype & 0xe0 == 0xe0:  # N_STAB
            continue
        if not nval:
            continue
        out.setdefault(nval, cstr(data, stroff + strx))
    return out


def mnem_hist(code, start):
    hist = collections.Counter()
    n = 0
    for ins in disasm_all(MD, code, start):
        hist[ins.mnemonic] += 1
        n += 1
    blob = ";".join("%s=%d" % (m, c) for m, c in sorted(hist.items()))
    return hashlib.blake2b(blob.encode(), digest_size=12).hexdigest(), n, hist


def build(path):
    data = open(path, "rb").read()
    koff = fileset_entry(data, "com.apple.kernel")
    segs = segments(data, koff)
    vm, vsz, fo, fsz = next(s[1:] for s in segs if s[0] == "__TEXT_EXEC")
    text = data[fo:fo + fsz]
    _, _, starts = funcstarts.decode(data, "com.apple.kernel")
    starts = sorted(s for s in starts if vm <= s < vm + vsz)
    funcs = []
    for i, st in enumerate(starts):
        end = starts[i + 1] if i + 1 < len(starts) else vm + vsz
        h, n, hist = mnem_hist(text[st - vm:end - vm], st)
        funcs.append((st, end, h, n, hist))
    return funcs, symbols(data, koff)


def added_hist(bhist, ahist):
    out = {}
    for m, c in bhist.items():
        d = c - ahist.get(m, 0)
        if d > 0:
            out[m] = d
    return out


def pair(a, b):
    return {"a": a[0], "b": b[0], "a_end": a[1], "b_end": b[1],
            "a_insns": a[3], "b_insns": b[3], "added": added_hist(b[4], a[4])}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--a", required=True)
    ap.add_argument("--b", required=True)
    ap.add_argument("--json", default=None)
    ap.add_argument("--min-added", type=int, default=0,
                    help="only show pairs whose B side added at least N instructions")
    ap.add_argument("--all", action="store_true",
                    help="include equal-length replace runs with no added instruction")
    args = ap.parse_args()
    if kcimage is not None:
        kcimage.guard_pair(args.a, args.b)

    A, anames = build(args.a)
    B, bnames = build(args.b)
    print("A funcs %d   B funcs %d" % (len(A), len(B)))

    sm = difflib.SequenceMatcher(None, [f[2] for f in A], [f[2] for f in B],
                                 autojunk=False)
    rows = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        if tag in ("replace", "delete", "insert"):
            for k in range(max(i2 - i1, j2 - j1)):
                a = A[i1 + k] if i1 + k < i2 else None
                b = B[j1 + k] if j1 + k < j2 else None
                if a and b:
                    r = pair(a, b)
                    r["kind"] = "replace"
                elif b:
                    r = {"a": None, "b": b[0], "a_end": None, "b_end": b[1],
                         "a_insns": 0, "b_insns": b[3],
                         "added": dict(b[4]), "kind": "insert"}
                else:
                    r = {"a": a[0], "b": None, "a_end": a[1], "b_end": None,
                         "a_insns": a[3], "b_insns": 0,
                         "added": {}, "kind": "delete"}
                r["name"] = bnames.get(b[0]) if b else None
                r["name_a"] = anames.get(a[0]) if a else None
                r["added_n"] = sum(r["added"].values())
                if r["kind"] == "replace" and not args.all and r["added_n"] < args.min_added:
                    continue
                rows.append(r)
    rows.sort(key=lambda r: (r["b"] is None, r["b"] or 0))
    print("changed pairs/inserts/deletes: %d" % len(rows))
    for r in rows:
        nm = r["name"] or r["name_a"] or "?"
        add = ",".join("%s+%d" % (m, c) for m, c in
                       sorted(r["added"].items(), key=lambda x: (-x[1], x[0]))[:8])
        print("%s  %s -> %s  %s->%s  %s  %s" % (
            r["kind"], hex(r["a"]) if r["a"] else "-",
            hex(r["b"]) if r["b"] else "-", r["a_insns"], r["b_insns"], nm, add))
    if args.json:
        json.dump(rows, open(args.json, "w"), indent=1)
        print("[written %s]" % args.json)


if __name__ == "__main__":
    main()
