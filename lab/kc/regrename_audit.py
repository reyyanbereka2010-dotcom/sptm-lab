#!/usr/bin/env python3
"""Quantify register-rename-only "candidates" in a kext_delta_scan JSON.

`kext_delta_scan` (and the sibling ordered-diff scanners) fold immediate values
but **not register renames**.  A relink that merely reallocates registers —
`mov x25, x4` -> `mov x24, x2`, `tbz w26, #b` -> `tbz w6, #b` — therefore shows
up as a changed function whose "added guards" are spurious.  This tool applies a
canonicalising rename (registers numbered by first appearance, width preserved;
`sp`/`xzr`/`wzr`/`pc` untouched) and re-diffs A vs B, so it can report how many
candidates are *pure register-rename artifacts* (A and B identical once
registers are canonicalised) versus real instruction-level deltas.

Usage:
  regrename_audit.py --json kds.json [--top N]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import OrderedDict
from pathlib import Path

KC = Path(__file__).resolve().parent
sys.path.insert(0, str(KC))
sys.path.insert(0, str(KC.parent))

from arm64_sweep import disasm_all  # noqa: E402
import capstone  # noqa: E402
import difflib  # noqa: E402
import funcstarts  # noqa: E402
from kext_func_diff import get_section, kext_sections  # noqa: E402

BIGHEX = re.compile(r"0x[0-9a-fA-F]{4,}")
# A register token: vector (v0 / v0.2d), general (w/x + digits), or a fixed name.
# A negative lookbehind stops `0x19` from being read as `x19`.
RE_REGTOK = re.compile(
    r"(?<![\w.])(?:(?P<v>[bhsdqv])(?P<vn>\d+)(?P<ve>\.[0-9a-z]+)?"
    r"|(?P<g>[wx])(?P<gn>\d+)"
    r"|(?P<sp>sp|wsp|xzr|wzr))\b")


try:  # device-identity guard: prints the image id, refuses $KC_EXPECT
    import kcimage
except ImportError:  # a bare copy still runs, without the guard
    kcimage = None

class KCache:
    def __init__(self):
        self.c = {}

    def load(self, path, name="com.apple.kernel"):
        key = (str(path), name)
        if key in self.c:
            return self.c[key]
        data = Path(path).read_bytes()
        _n, sections, _r = kext_sections(data, name)
        tva, text = get_section(data, sections, "__TEXT_EXEC", "__text")
        if not text:
            tva, text = get_section(data, sections, "__TEXT", "__text")
        starts = sorted(funcstarts.decode(data, name)[2])
        self.c[key] = (text, tva, starts)
        return self.c[key]

    def insns(self, path, addr, name="com.apple.kernel"):
        import bisect
        text, tva, starts = self.load(path, name)
        i = bisect.bisect_left(starts, addr)
        if i >= len(starts) or starts[i] != addr:
            return None
        nxt = starts[i + 1] if i + 1 < len(starts) else tva + len(text)
        md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
        return list(disasm_all(md, text[addr - tva:nxt - tva], addr))


def canon(insns):
    """Normalized tokens: immediates folded, registers renumbered by first use.

    Registers are canonicalised *everywhere* in the operand string — memory
    base/index/offset as well as destination and source operands — otherwise a
    relink that only reallocates registers (`mov x25, x4` -> `mov x24, x2`)
    still differs in the non-bracket operands and the function is misreported as
    a real delta.  Vector element views (`v0.2d`) keep their suffix; the same
    physical register referenced under one view always maps to one canonical
    name.  `sp`/`wzr`/`xzr`/`wsp` are architectural and left untouched.
    """
    rmap: "OrderedDict[str, str]" = OrderedDict()
    counter = {}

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
        s = BIGHEX.sub("0xA", s)
        s = re.sub(r"#0x[0-9a-fA-F]+", "#0xA", s)
        out.append(f"{ins.mnemonic} {s}".strip())
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", required=True)
    ap.add_argument("--kernel-a", default=str(KC / "kernel-24A446.decompressed"))
    ap.add_argument("--kernel-b", default=str(KC / "kernel-24B119.decompressed"))
    ap.add_argument("--top", type=int, default=20)
    args = ap.parse_args(argv)
    if kcimage is not None:
        kcimage.guard_pair(args.kernel_a, args.kernel_b)

    rep = json.load(open(args.json))
    rows = []
    for nm, v in rep.items():
        for c in v["cand"]:
            rows.append((nm, c))
    rows.sort(key=lambda t: -float(t[1]["ratio"]))

    k = KCache()
    stats = {"pure-rename": 0, "real": 0, "unresolved": 0}
    real_rows = []
    for nm, c in rows:
        a = k.insns(args.kernel_a, int(c["a_va"], 16), nm)
        b = k.insns(args.kernel_b, int(c["b_va"], 16), nm)
        if a is None or b is None:
            stats["unresolved"] += 1
            continue
        ca, cb = canon(a), canon(b)
        if ca == cb:
            stats["pure-rename"] += 1
        else:
            stats["real"] += 1
            sm = difflib.SequenceMatcher(None, ca, cb, autojunk=False)
            ndiff = sum((i2 - i1) + (j2 - j1)
                        for tag, i1, i2, j1, j2 in sm.get_opcodes()
                        if tag != "equal")
            real_rows.append((ndiff, float(c["ratio"]), c["added_guards"], nm, c))

    print(f"candidates in {args.json}: {len(rows)}")
    print("after register-rename canonicalisation:", json.dumps(stats, sort_keys=True))
    print(f"\nreal deltas (register-canonical), {len(real_rows)} shown by smallest delta:")
    real_rows.sort(key=lambda t: t[0])
    for ndiff, ratio, ag, nm, c in real_rows[: args.top]:
        print(f"  nd={ndiff:5d} ratio={ratio:<6} +guards={len(ag):2d} "
              f"{c['a_va']} -> {c['b_va']}  {nm}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
