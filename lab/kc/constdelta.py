#!/usr/bin/env python3
"""
[INPUT]: depends on load_kext()/bodies()/align()/loose() from
         lab/kc/kext_semdiff.py and on capstone.
[OUTPUT]: for one (old_kernel, new_kernel, kext) triple, prints every function
          whose loose instruction SEQUENCE is unchanged but whose bound-carrying
          immediate(s) changed (a tightened / re-bound constant), plus the exact
          old/new immediate lists. Also has a --kexts-from mode to sweep the
          whole fileset.
[POS]: closes the documented blind spot of bounddelta_sweep.py /
       kext_semdiff.py: both `loose` and `strict` fold `#imm`->`#N`, so an
       in-place bound change (e.g. `cmp w8,#0x1000` -> `cmp w8,#0x100`) is
       invisible to them. This tool keeps bound-carrying immediates and diffs
       those, so "a bound got tightened without adding an instruction" is a
       table read.

Usage:
  constdelta.py <old_kc> <new_kc> <kext> [<kext> ...] [--json PATH] [--quiet]
  constdelta.py <old_kc> <new_kc> --all [--json PATH] [--quiet]
"""
import json
import os
import re
import sys

import capstone

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(_HERE))
sys.path.insert(0, _HERE)

import importlib.util  # noqa: E402

from kext_semdiff import align, bodies, loose  # noqa: E402


def _load_local(modname):
    """Import lab/kc/<modname>.py unambiguously (two same-named modules exist)."""
    spec = importlib.util.spec_from_file_location(
        "_kc_" + modname, os.path.join(_HERE, modname + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_kfd = _load_local("kext_func_diff")
_regions = _kfd._regions
get_section = _kfd.get_section
kext_sections = _kfd.kext_sections
_fs = _load_local("funcstarts")
decode_funcstarts = _fs.decode

_BTI_C = 0xD503245F

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = False

# bound-carrying mnemonics: their immediate operands are semantic constants,
# not adrp/add address arithmetic, so a changed value is a changed bound.
# Narrow to comparison/flag arithmetic only. `add`/`sub`/`and`/`orr`/`eor`
# carry adrp+add address arithmetic and are pure noise; `movz`/`movk` carry
# error codes. Keep the set to the instructions a bounds check is written with.
BOUND_MNEMS = {
    "cmp", "cmn", "ccmp", "ccmn", "tst",
    "subs", "adds", "ands", "bics",
}
_IMM = re.compile(r"#-?(?:0x[0-9a-f]+|\d+)")


def bound_imms(body, base):
    """Return the ordered list of (mnemonic, [immediate tokens]) for every
    bound-carrying instruction in the function. Memory displacements are not
    immediates here: only operands outside `[...]` are kept."""
    out = []
    for ins in MD.disasm(body, base):
        m = ins.mnemonic
        if m not in BOUND_MNEMS:
            continue
        op = ins.op_str
        # drop bracketed memory operands so [x8,#disp] never counts
        op = re.sub(r"\[[^\]]*\]", "", op)
        imms = _IMM.findall(op)
        if imms:
            out.append((m, imms))
    return out


def imms_equal(a, b):
    if len(a) != len(b):
        return False
    for (ma, ia), (mb, ib) in zip(a, b):
        if ma != mb or ia != ib:
            return False
    return True


def diff_imms(a, b):
    """First differing (mnemonic, old_imms, new_imms) pair, else None."""
    for (ma, ia), (mb, ib) in zip(a, b):
        if ma != mb or ia != ib:
            return (ma, ia, mb, ib)
    return None


def load_cached(data, name):
    """load_kext() over an already-read (and region-cached) buffer."""
    _resolved, sections, _regs = kext_sections(data, name)
    va, text = get_section(data, sections, "__TEXT_EXEC", "__text")
    if not text:
        va, text = get_section(data, sections, "__TEXT", "__text")
    if not text:
        raise SystemExit(f"{name}: no __text")
    starts = None
    try:
        _nm, text_base, starts = decode_funcstarts(data, name)
    except SystemExit:
        starts = None
    offs = None
    if starts and text_base is not None:
        offs = sorted({s - va for s in starts if va <= s < va + len(text)})
    if not offs:
        offs = [i for i in range(0, max(0, len(text) - 3), 4)
                if int.from_bytes(text[i:i + 4], "little") == _BTI_C]
    if offs and offs[0] != 0:
        offs.insert(0, 0)
    return va, text, offs


def regions_kext_names(data):
    """The genuine kext identifiers present in the fileset."""
    return sorted({kn for _f0, _f1, _va, kn, _sn in _regions(data)})


def sweep(old_path, new_path, kext_names, quiet=False):
    rows = []
    checked = 0
    skipped = set()
    do = open(old_path, "rb").read()
    dn = open(new_path, "rb").read()
    for name in kext_names:
        try:
            vo, to, oo = load_cached(do, name)
            vn, tn, on = load_cached(dn, name)
        except SystemExit:
            skipped.add(name)
            continue
        bo, bn = bodies(to, oo), bodies(tn, on)
        checked += 1
        for kind, i, j in align(bo, bn, loose):
            if kind != "pair":
                continue
            lo = loose(bo[i][1], vo + bo[i][0])
            ln = loose(bn[j][1], vn + bn[j][0])
            if lo != ln:
                continue
            ia = bound_imms(bo[i][1], vo + bo[i][0])
            ib = bound_imms(bn[j][1], vn + bn[j][0])
            if imms_equal(ia, ib):
                continue
            d = diff_imms(ia, ib)
            rows.append({
                "kext": name,
                "va_old": vo + bo[i][0],
                "va_new": vn + bn[j][0],
                "old_imms": ia,
                "new_imms": ib,
                "first_diff": d,
            })
    return rows, checked, skipped


def main(argv):
    if len(argv) < 3:
        raise SystemExit(__doc__)
    old_path, new_path = argv[0], argv[1]
    rest = argv[2:]
    jsonout = None
    if "--json" in rest:
        jsonout = rest[rest.index("--json") + 1]
        rest = [a for a in rest if a not in ("--json", jsonout)]
    quiet = "--quiet" in rest
    rest = [a for a in rest if a != "--quiet"]
    if "--all" in rest:
        names = regions_kext_names(open(old_path, "rb").read())
    else:
        names = rest
    rows, checked, skipped = sweep(old_path, new_path, names, quiet)
    by_kext = {}
    for r in rows:
        by_kext.setdefault(r["kext"], []).append(r)
    for k in sorted(by_kext):
        print(f"== {k} ({len(by_kext[k])}) ==\n")
        for r in by_kext[k]:
            d = r["first_diff"]
            print(f"  {r['va_old']:#x} -> {r['va_new']:#x}")
            if d:
                print(f"      {d[0]} {d[1]}  ->  {d[2]} {d[3]}")
    print(f"\nkexts checked: {checked}, skipped(non-fileset): {len(skipped)}, "
          f"const-changed functions: {len(rows)}")
    if jsonout:
        json.dump(rows, open(jsonout, "w"), indent=2)
        print(f"wrote {jsonout}")


if __name__ == "__main__":
    main(sys.argv[1:])
