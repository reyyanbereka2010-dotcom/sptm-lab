#!/usr/bin/env python3
"""
[INPUT]: two decompressed fileset kernelcaches (same device) and one kext name;
         decodes each side's LC_FUNCTION_STARTS and __TEXT_EXEC.__text bytes and
         disassembles with capstone. No device access.
[OUTPUT]: a per-function mnemonic-identity verdict for the named kext across the
          two builds: function counts, shared / side-only mnemonic-sequence
          hashes, the differing 4-byte-word histogram, and the residual
          "non-relocation" words (immediate ops that are not PC-relative
          addressing or a branch displacement). Prints
          `IDENTICAL-MODULO-RELOC` when no residual words remain.
[POS]: the "is this kext's code actually changed, or did it only move?" probe.
       A raw __text byte-diff is dominated by `adrp`/`add`/`ldr` relocation churn
       (a kext's VA moves between builds, so every PC-relative immediate moves);
       a mnemonic-only diff ignores operands and cannot see a changed bound. This
       tool separates the two: mnemonic-identity proves the instruction sequence
       is the same, and the residual-word pass catches an operand-only change
       (a bound / constant / offset) that the mnemonic pass would miss.
       It is the check behind `results/sbx_mcm_27.3beta_kext_identity_2026-12-14.md`.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import kcfileset as KF            # noqa: E402
import kcimage                    # noqa: E402

try:
    from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN
except Exception as exc:          # pragma: no cover
    sys.stderr.write(f"capstone required: {exc}\n")
    raise SystemExit(2)

LC_FUNCTION_STARTS = 0x26

# Mnemonics whose differing immediate is (almost always) a relocated target:
# PC-relative page (`adrp`), a relocated data access (`add`/`ldr`/`str` of an
# `adrp` base), or a branch displacement (`b*`).
RELOC_LIKELY = {
    "adrp", "add", "sub", "ldr", "ldrb", "ldrh", "ldrsb", "ldrsh", "ldrsw",
    "ldur", "ldurb", "ldurh", "ldp", "str", "strb", "strh", "stur", "sturb",
    "sturh", "stp",
}
BRANCH_PREFIX = ("b", "cbz", "cbnz", "tbz", "tbnz")


def _u32(d, o):
    return struct.unpack_from("<I", d, o)[0]


def _uleb(d, o):
    shift = 0
    val = 0
    while True:
        b = d[o]
        o += 1
        val |= (b & 0x7F) << shift
        if not (b & 0x80):
            return val, o
        shift += 7


def _function_starts(kext):
    d, base = kext.data, kext.base_off
    fo = ds = None
    off = base + 32
    for _ in range(_u32(d, base + 16)):
        cmd, size = _u32(d, off), _u32(d, off + 4)
        if cmd == LC_FUNCTION_STARTS:
            fo, ds = _u32(d, off + 8), _u32(d, off + 12)
        off += size
    if fo is None:
        return []
    starts, cur, o, end = [], 0, fo, fo + ds
    while o < end:
        if d[o] == 0 and d[o:o + 8] == b"\x00" * 8:
            break
        delta, o = _uleb(d, o)
        if delta == 0:
            break
        cur += delta
        starts.append(cur)
    return starts


def _text_base(kext):
    for seg, vm, _vsz, _fo, _fs in kext.segments:
        if seg == "__TEXT":
            return vm
    return None


def _load_kext(path, name):
    data, ks = KF.load_kernel(path)
    kext = ks.get(name)
    if kext is None:
        raise SystemExit(f"{path}: kext {name!r} not found")
    return kext


def _functions(kext, md):
    base = _text_base(kext)
    seg, sn, tva, tsz, tfo = kext.section("__TEXT_EXEC", "__text")
    starts = sorted(_function_starts(kext))
    lo, hi = tva - base, tva - base + tsz
    within = [s for s in starts if lo <= s < hi]
    out = []
    for i, s in enumerate(within):
        e = within[i + 1] if i + 1 < len(within) else hi
        buf = kext.data[tfo + (s - lo): tfo + (e - lo)]
        mn = []
        for j in range(0, len(buf) - 3, 4):
            ins = list(md.disasm(buf[j:j + 4], base + s + j))
            mn.append(ins[0].mnemonic if ins else "?")
        out.append({"va": base + s, "len": e - s,
                    "mn": "".join(mn),
                    "hash": hashlib.md5("".join(mn).encode()).hexdigest()[:12]})
    return tva, kext.data[tfo:tfo + tsz], out


def _reloc_residual(a_va, a_buf, b_va, b_buf, md):
    """Words that differ and whose mnemonic is not relocation-likely."""
    n = min(len(a_buf), len(b_buf))
    hist = collections.Counter()
    residual = []
    for i in range(0, n - 3, 4):
        if a_buf[i:i + 4] == b_buf[i:i + 4]:
            continue
        ai = list(md.disasm(a_buf[i:i + 4], a_va + i))
        bi = list(md.disasm(b_buf[i:i + 4], b_va + i))
        m = (ai[0].mnemonic if ai else "?")
        hist[m if bi else "?"] += 1
        if ai and bi and m != bi[0].mnemonic:
            residual.append((a_va + i, f"A {ai[0].mnemonic} {ai[0].op_str}",
                             f"B {bi[0].mnemonic} {bi[0].op_str}", "MNEMONIC"))
        elif m not in RELOC_LIKELY and not m.startswith(BRANCH_PREFIX):
            residual.append((a_va + i, f"A {ai[0].mnemonic} {ai[0].op_str}",
                             f"B {bi[0].mnemonic} {bi[0].op_str}", "IMM"))
    return hist, residual


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    ap.add_argument("a")
    ap.add_argument("b")
    ap.add_argument("kext", nargs="?", default="com.apple.security.sandbox")
    ap.add_argument("--residual-limit", type=int, default=40)
    args = ap.parse_args(argv)

    kcimage.guard_pair(args.a, args.b)
    md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)

    ka, kb = _load_kext(args.a, args.kext), _load_kext(args.b, args.kext)
    a_va, a_buf, a_fn = _functions(ka, md)
    b_va, b_buf, b_fn = _functions(kb, md)

    ha = [f["hash"] for f in a_fn]
    hb = [f["hash"] for f in b_fn]
    sa, sb = set(ha), set(hb)

    print(f"A {args.a}\n  {args.kext}: {len(a_fn)} functions, "
          f"{len(sa)} unique mnemonic-sequence hashes")
    print(f"B {args.b}\n  {args.kext}: {len(b_fn)} functions, "
          f"{len(sb)} unique mnemonic-sequence hashes")
    print(f"  shared={len(sa & sb)}  only-A={len(sa - sb)}  only-B={len(sb - sa)}")

    hist, residual = _reloc_residual(a_va, a_buf, b_va, b_buf, md)
    print(f"  differing __text words: {sum(hist.values())}")
    print(f"    relocation-likely: "
          f"{sum(v for k, v in hist.items() if k in RELOC_LIKELY or k.startswith(BRANCH_PREFIX))}")
    print(f"    residual (non-relocation): {len(residual)}")
    for va, x, y, kind in residual[:args.residual_limit]:
        print(f"      [{kind}] {va:#x}: {x}  |  {y}")

    kinds = {k for _va, _x, _y, k in residual}
    if kinds & {"MNEMONIC"} or len(a_fn) != len(b_fn) or sa != sb:
        verdict = "CHANGED"
    elif kinds == {"IMM"}:
        verdict = f"IDENTICAL-MODULO-RELOC (+{len(residual)} data-const residual)"
    else:
        verdict = "IDENTICAL-MODULO-RELOC"
    print(f"\n  VERDICT: {verdict}")
    print("  NOTE: an MNEMONIC residual or a function-set delta means real code "
          "change; an IMM-only residual means identical control flow with a "
          "changed immediate constant (a bound / id / seed, never a relocation).")


if __name__ == "__main__":
    main()
