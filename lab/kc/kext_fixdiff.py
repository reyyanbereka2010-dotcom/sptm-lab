#!/usr/bin/env python3
"""
[INPUT]: depends on kext_sections/get_section from lab/kc/kext_func_diff, on
         decode() from lab/kc/funcstarts (LC_FUNCTION_STARTS), and on capstone.
[OUTPUT]: exports load_kext(), align(), main(); prints per-function deltas for
          one kext between two kernelcaches.
[POS]: kext-local counterpart of results/kc265/kern_funcs.txt. Where the global
       census answers "which kext changed", this answers "which function inside
       that kext changed, and what does the change look like".

Why index alignment. Measured on 23E254 -> 23F77: function order inside a kext
`__text` is stable even when bodies change (only 6 of 818 IOSkywalkFamily
functions differed, and each pair sat at the same index). Pairing by "nearest
preceding bti c" instead mis-pairs whenever a function body grows past the next
landing pad. LC_FUNCTION_STARTS gives exact boundaries, so index alignment is
sound for adjacent builds.

Usage:
  kext_fixdiff.py list <old> <new> <kext>
  kext_fixdiff.py diff <old> <new> <kext> [func_index ...]
"""
import os
import re
import sys

import capstone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from funcstarts import decode as decode_funcstarts  # noqa: E402
from kext_func_diff import get_section, kext_sections  # noqa: E402

BTI_C = 0xD503245F
MASK = (1 << 64) - 1
HEX = re.compile(r"0x[0-9a-f]+")

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = True


try:  # device-identity guard: prints the image id, refuses $KC_EXPECT
    import kcimage
except ImportError:  # a bare copy still runs, without the guard
    kcimage = None

def load_kext(path, name):
    """Return (data, text_va, text_bytes, [body_offsets]) for one kext."""
    data = open(path, "rb").read()
    try:
        _n, sections, _rng = kext_sections(data, name)
    except SystemExit:
        raise SystemExit(f"{path}: no kext {name!r}")
    va, text = get_section(data, sections, "__TEXT_EXEC", "__text")
    if not text:
        va, text = get_section(data, sections, "__TEXT", "__text")
    if not text:
        raise SystemExit(f"{name}: no __text")
    offs = None
    try:
        _nm, text_base, starts = decode_funcstarts(data, name)
    except SystemExit:
        starts = None
    if starts and text_base is not None:
        offs = sorted({s - va for s in starts if va <= s < va + len(text)})
    if not offs:
        offs = [i for i in range(0, max(0, len(text) - 3), 4)
                if int.from_bytes(text[i:i + 4], "little") == BTI_C]
    if offs and offs[0] != 0:
        offs.insert(0, 0)
    return data, va, text, offs


def bodies(text, offs):
    for k, i in enumerate(offs):
        end = offs[k + 1] if k + 1 < len(offs) else len(text)
        if end > i:
            yield i, text[i:end]


def canon(body, base):
    out = []
    for ins in MD.disasm(body, base):
        op = HEX.sub("X", ins.op_str)
        out.append(ins.mnemonic + " " + op)
    return out


def align(old, new):
    """Yield (idx, va_old, va_new, body_old, body_new, identical) per index."""
    d_old, va_old, t_old, off_old = old
    d_new, va_new, t_new, off_new = new
    bo = list(bodies(t_old, off_old))
    bn = list(bodies(t_new, off_new))
    for k in range(max(len(bo), len(bn))):
        if k >= len(bo):
            yield k, None, va_new + bn[k][0], b"", bn[k][1], False
        elif k >= len(bn):
            yield k, va_old + bo[k][0], None, bo[k][1], b"", False
        else:
            ob, nb = bo[k][1], bn[k][1]
            same = ob == nb
            yield (k, va_old + bo[k][0], va_new + bn[k][0], ob, nb, same)


def describe(body, base, limit=None):
    ins = list(MD.disasm(body, base))
    if limit:
        ins = ins[:limit]
    for x in ins:
        print(f"    {x.address:#x}  {x.mnemonic:9} {x.op_str}")


def report(path_old, path_new, name, only=None):
    old = load_kext(path_old, name)
    new = load_kext(path_new, name)
    print(f"{name}")
    print(f"  old {path_old}")
    print(f"  new {path_new}")
    print(f"  __text old={len(old[2]):#x} new={len(new[2]):#x} "
          f"delta={len(new[2]) - len(old[2]):+#x}")
    print(f"  funcs old={len(old[3])} new={len(new[3])}")
    rows = []
    for idx, vo, vn, bo, bn, same in align(old, new):
        if same:
            continue
        co = canon(bo, vo or 0)
        cn = canon(bn, vn or 0)
        rows.append((idx, vo, vn, len(bo), len(bn), co, cn))
    print(f"  differing functions: {len(rows)}")
    for idx, vo, vn, lo, ln, co, cn in rows:
        tag = " "
        if only and idx not in only:
            tag = " "
        print(f"   #{idx:<5} {0 if vo is None else vo:#014x} -> "
              f"{0 if vn is None else vn:#014x}  len {lo:#x} -> {ln:#x}  "
              f"ins {len(co)} -> {len(cn)}")
    if only:
        for idx, vo, vn, lo, ln, co, cn in rows:
            if idx not in only:
                continue
            print(f"\n=== func #{idx}  {vo:#x} -> {vn:#x}")
            import difflib
            sm = difflib.SequenceMatcher(a=co, b=cn, autojunk=False)
            for op, i1, i2, j1, j2 in sm.get_opcodes():
                if op == "equal":
                    continue
                print(f"  [{op}] old#{i1}:{i2} new#{j1}:{j2}")
                for k in range(max(0, i1 - 5), min(len(co), i2 + 5)):
                    mark = "> " if i1 <= k < i2 else "  "
                    print(f"   O{mark}{k:4d}  {co[k]}")
                for k in range(max(0, j1 - 5), min(len(cn), j2 + 5)):
                    mark = "> " if j1 <= k < j2 else "  "
                    print(f"   N{mark}{k:4d}  {cn[k]}")


def main(argv):
    if len(argv) < 4:
        raise SystemExit(__doc__)
    mode, po, pn, name = argv[0], argv[1], argv[2], argv[3]
    if kcimage is not None:
        kcimage.guard_pair(po, pn)
    only = {int(x) for x in argv[4:]} if len(argv) > 4 else None
    report(po, pn, name, None if mode == "list" else only)


if __name__ == "__main__":
    main(sys.argv[1:])
