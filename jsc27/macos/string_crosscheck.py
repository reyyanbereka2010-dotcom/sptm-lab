#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
[INPUT]: depends on stdlib only (argparse, importlib, os, sys); depends on the
        two jsc27 tools `../jsc_refs.py` (used as a library, not copied) and on
        one or more arm64e JavaScriptCore images extracted from dyld shared
        caches; depends on a text file of invariant strings, one per line.
[OUTPUT]: exports the CLI `string_crosscheck.py LIST IMAGE... [-o TSV]`, which
        writes one row per (image, string): whether the exact byte string is in
        __TEXT,__cstring, its virtual address, the adrp+add referrers, and the
        containing symbol names.
[POS]: the cross-validation step of the macOS lane. diff_jsc.py says which
       release-assertion strings are new in 27.2.1; this tool answers the next
       question, "does the same assertion exist in the macOS image, and in which
       function", so a platform difference cannot be mistaken for a fix. It
       adds no decoder of its own: the adrp+add scan is jsc_refs.scan_adrp_add.
"""

import argparse
import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REFS = os.path.join(os.path.dirname(HERE), "jsc_refs.py")


def load_refs():
    spec = importlib.util.spec_from_file_location("jsc_refs", REFS)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def rows_for_image(refs, image, strings):
    with open(image, "rb") as f:
        buf = f.read()
    have = {s: va for va, s in refs.cstrings(buf)}
    text_addr, text_size, text_off = refs.section(buf, "__TEXT", "__text")
    fstarts = None
    out = []
    for text in strings:
        va = have.get(text)
        if va is None:
            out.append((image, text, "absent", "", "", ""))
            continue
        hits, funcs = refs.scan_adrp_add(buf, text_addr, text_off, text_size, {va})
        if fstarts is None:
            fstarts = {f[0]: f for f in funcs}
        names, addrs = [], []
        seen = set()
        for fstart, _target in hits:
            if fstart in seen:
                continue
            seen.add(fstart)
            f = fstarts.get(fstart)
            if f is None:
                continue
            names.append(f[2])
            addrs.append(f"{fstart:#x}")
        if not names:
            out.append((image, text, "present-no-ref", f"{va:#x}", "", ""))
        else:
            out.append((image, text, "present", f"{va:#x}",
                        ",".join(addrs), ",".join(names)))
    return out


def main(argv=None):
    p = argparse.ArgumentParser(description="Cross-check invariant strings across JSC images")
    p.add_argument("list", help="text file, one string per line, blank lines and # comments skipped")
    p.add_argument("images", nargs="+")
    p.add_argument("-o", "--out")
    a = p.parse_args(argv)

    with open(a.list) as f:
        strings = [ln.rstrip("\n") for ln in f
                   if ln.strip() and not ln.startswith("#")]

    refs = load_refs()
    rows = []
    for image in a.images:
        rows.extend(rows_for_image(refs, image, strings))

    header = "image\tstring\tstate\tva\tfunction_start\tfunction"
    lines = [header] + ["\t".join(r) for r in rows]
    body = "\n".join(lines) + "\n"
    if a.out:
        with open(a.out, "w") as f:
            f.write(body)
        present = sum(1 for r in rows if r[2] == "present")
        print(f"{present}/{len(rows)} rows present -> {a.out}")
    else:
        sys.stdout.write(body)
    return 0


if __name__ == "__main__":
    sys.exit(main())
