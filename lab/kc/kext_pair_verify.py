#!/usr/bin/env python3
"""
[INPUT]: depends on a kext-level A/B candidate index (the JSON written by the
         kext delta scanner: per kext, a `cand` list of {a_va,b_va,nA,nB,ratio,
         added_ub,added_guards}) and the two standalone kext trees it was built
         against; depends on capstone for the arm64 decode.
[OUTPUT]: re-decodes each candidate straight from the two Mach-O images,
           canonicalises (immediates folded, registers renumbered by first
           appearance), and reports (a) how many candidates are byte-identical
           after canonicalisation (relink/pairing noise) and (b) the ADDED
           instruction block for every candidate above a ratio threshold, with
           the added control-flow insns pulled out. --show-blocks prints the
           added blocks so a human can classify them (bounds check vs state
           gate vs object-liveness guard).
[POS]: the reading half of the kext A/B diff family (see `kext_delta_scan.py`
       for the writing half and `regrename_audit.py` for the register-rename
       census). It exists because a candidate's `added_guards`/`added_ub` alone
       are untrustworthy: a prologue-collision mispair and a byte-identical case
       both show up as "added bound" (see
       `results/patchdiff_landscape_24A446_24B156_2026-12-11.md`). Always read
       the added block before ranking a candidate.

Usage:
  kext_pair_verify.py <json> <A_kexts_dir> <B_kexts_dir>
                      [--only KEXT_SUBSTR] [--min-ratio F] [--top N]
                      [--show-blocks N] [--list-identical]
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
import struct
from collections import OrderedDict

from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN

# A 4+ hex-digit immediate in an operand (address/immediate). Folded to `@`.
BIGHEX = re.compile(r"0x[0-9a-fA-F]{4,}")
RE_REGTOK = re.compile(
    r"(?<![\w.])(?:(?P<v>[bhsdqv])(?P<vn>\d+)(?P<ve>\.[0-9a-z]+)?"
    r"|(?P<g>[wx])(?P<gn>\d+)|(?P<sp>sp|wsp|xzr|wzr))\b")
# A control-flow check we care about: unsigned bounds branches, zero/bit tests.
GUARD = re.compile(
    r"^(b\.(hi|lo|hs|ls|cs|cc|eq|ne|gt|ge|lt|le)|cbz|cbnz|tbz|tbnz|brk)\b")


def segments(d: bytes):
    """LC_SEGMENT_64 (vmaddr, vmsize, fileoff, filesize) tuples of a Mach-O."""
    n = struct.unpack_from('<I', d, 16)[0]
    off = 32
    segs = []
    for _ in range(n):
        cmd, sz = struct.unpack_from('<II', d, off)
        if cmd == 0x19:
            vmaddr, vmsize, fileoff, filesize = struct.unpack_from('<QQQQ', d, off + 24)
            segs.append((vmaddr, vmsize, fileoff, filesize))
        off += sz
    return segs


def va2off(segs, va: int):
    for vmaddr, vmsize, fileoff, filesize in segs:
        if vmaddr <= va < vmaddr + max(vmsize, filesize, 0):
            return fileoff + (va - vmaddr)
    return None


def canon(insns) -> list[str]:
    """Fold immediates and renumber registers by first appearance."""
    rmap: "OrderedDict[str, str]" = OrderedDict()
    counter: dict[str, int] = {}

    def repl(m):
        if m.group("sp"):
            return m.group("sp")
        if m.group("g"):
            letter, num, suffix = m.group("g"), m.group("gn"), ""
        else:
            letter, num, suffix = "v", m.group("vn"), m.group("ve") or ""
        key = letter + num
        if key not in rmap:
            k = counter.get(letter, 0)
            counter[letter] = k + 1
            rmap[key] = f"R{letter}{k}"
        return rmap[key] + suffix

    out = []
    for ins in insns:
        s = RE_REGTOK.sub(repl, ins.op_str) if ins.op_str else ""
        s = BIGHEX.sub("@", s)
        s = re.sub(r"#-?0x[0-9a-fA-F]+", "#I", s)
        s = re.sub(r"#\d+", "#I", s)
        out.append(f"{ins.mnemonic} {s}".strip())
    return out


def load(path: str):
    d = open(path, 'rb').read()
    return d, segments(d)


def disasm_at(img: bytes, segs, va: int, count: int):
    o = va2off(segs, va)
    if o is None:
        return None
    md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)
    return list(md.disasm(img[o:o + count * 4], va))[:count]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("json")
    ap.add_argument("a_dir")
    ap.add_argument("b_dir")
    ap.add_argument("--only", default=None, help="restrict to kexts containing SUBSTR")
    ap.add_argument("--min-ratio", type=float, default=0.6)
    ap.add_argument("--top", type=int, default=45)
    ap.add_argument("--show-blocks", type=int, default=0,
                    help="print the added block for the first N guard-bearing candidates")
    ap.add_argument("--list-identical", action="store_true")
    args = ap.parse_args(argv)

    data = json.load(open(args.json))
    cache: dict[tuple, tuple] = {}
    identical = 0
    different = 0
    rows = []
    for kext, v in data.items():
        if args.only and args.only not in kext:
            continue
        for c in v.get("cand", []):
            for tag, dd in (("A", args.a_dir), ("B", args.b_dir)):
                if (tag, kext) not in cache:
                    try:
                        cache[(tag, kext)] = load(f"{dd}/{kext}")
                    except FileNotFoundError:
                        cache[(tag, kext)] = None
            if cache[("A", kext)] is None or cache[("B", kext)] is None:
                continue
            aimg, aseg = cache[("A", kext)]
            bimg, bseg = cache[("B", kext)]
            ai = disasm_at(aimg, aseg, int(c["a_va"], 16), c["nA"])
            bi = disasm_at(bimg, bseg, int(c["b_va"], 16), c["nB"])
            if not ai or not bi or len(ai) < c["nA"] or len(bi) < c["nB"]:
                continue
            ca, cb = canon(ai), canon(bi)
            if ca == cb:
                identical += 1
                if args.list_identical:
                    print(f"IDENTICAL {kext} A {c['a_va']} B {c['b_va']} r={c['ratio']:.2f}")
                continue
            different += 1
            if c["ratio"] < args.min_ratio:
                continue
            sm = difflib.SequenceMatcher(None, ca, cb, autojunk=False)
            added = []
            for op, _i1, _i2, j1, j2 in sm.get_opcodes():
                if op in ("insert", "replace"):
                    added += cb[j1:j2]
            if not added:
                continue
            guarded = [a for a in added if GUARD.match(a)]
            rows.append((c["ratio"], kext, c["a_va"], c["b_va"],
                         c["nA"], c["nB"], added, guarded))

    print(f"candidates: identical-after-canon={identical} different={different}")
    print(f"ratio>={args.min_ratio} with an added block: {len(rows)}")
    rows.sort(key=lambda r: (-r[0], -len(r[7])))
    print(f"\n{'ratio':6} {'kext':46} {'nA/nB':10} #add #guard  a_va")
    for r in rows[:args.top]:
        print(f"{r[0]:6.2f} {r[1]:46} {r[4]:4}/{r[5]:<4} {len(r[6]):4} {len(r[7]):5}  {r[2]}")

    if args.show_blocks:
        print(f"\n== added blocks with a guard branch (first {args.show_blocks}) ==")
        n = 0
        for r in rows:
            if not r[7]:
                continue
            n += 1
            if n > args.show_blocks:
                break
            print(f"\n--- {r[1]} A {r[2]} -> B {r[3]}  r={r[0]:.2f} ---")
            for a in r[6]:
                print("   +", a)


if __name__ == "__main__":
    main()
