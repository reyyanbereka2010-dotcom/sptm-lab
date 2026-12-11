#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
[INPUT]: depends on stdlib only (argparse, importlib, os, sys); depends on
        `../diff_jsc.py` (used as a library, not copied) for the extent hash of
        every defined text symbol; depends on three arm64e JavaScriptCore
        images: the macOS host image and two iOS builds.
[OUTPUT]: exports the CLI `set_overlap.py MAC IOS_OLD IOS_NEW [-o TXT]`, which
        prints the common/changed counts for the three pairings and, the point
        of the tool, the number of functions whose bytes are identical between
        the two iOS builds yet still hash differently on macOS.
[POS]: the cross-platform control of the macOS lane. A macOS-vs-iOS symbol diff
       mixes real patches with platform churn; this tool measures the floor of
       that churn by holding the source constant (iOS 27.0.1 == iOS 27.2.1 for
       the function) and asking how many of those functions the macOS image
       still reports as changed. It counts, and names nothing.
"""

import argparse
import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DIFF = os.path.join(os.path.dirname(HERE), "diff_jsc.py")


def load_diff():
    spec = importlib.util.spec_from_file_location("diff_jsc", DIFF)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def pct(n, d):
    return f"{n} ({100.0 * n / d:.1f}%)" if d else f"{n} (n/a)"


def main(argv=None):
    p = argparse.ArgumentParser(description="Measure platform churn in JSC symbol diffs")
    p.add_argument("mac")
    p.add_argument("ios_old")
    p.add_argument("ios_new")
    p.add_argument("-o", "--out")
    a = p.parse_args(argv)

    d = load_diff()
    mac, _u, _b, _n, _d = d.function_hashes(a.mac)
    old, _u, _b, _n, _d = d.function_hashes(a.ios_old)
    new, _u, _b, _n, _d = d.function_hashes(a.ios_new)

    all3 = set(mac) & set(old) & set(new)
    stable_ios = {n for n in all3 if old[n] == new[n]}
    changed_ios = {n for n in all3 if old[n] != new[n]}
    mac_vs_old = {n for n in all3 if mac[n] != old[n]}
    mac_vs_new = {n for n in all3 if mac[n] != new[n]}

    lines = [
        "JavaScriptCore cross-platform churn control",
        f"mac      : {os.path.abspath(a.mac)}",
        f"ios_old  : {os.path.abspath(a.ios_old)}",
        f"ios_new  : {os.path.abspath(a.ios_new)}",
        "",
        f"names in all three images        : {len(all3)}",
        f"ios-old == ios-new (source stable): {len(stable_ios)}",
        f"ios-old != ios-new (real delta)   : {len(changed_ios)}",
        "",
        "of the source-stable set, macOS still reports changed:",
        f"  mac vs ios_old : {pct(len(stable_ios & mac_vs_old), len(stable_ios))}",
        f"  mac vs ios_new : {pct(len(stable_ios & mac_vs_new), len(stable_ios))}",
        "",
        "of the real iOS delta set, macOS reports changed:",
        f"  mac vs ios_old : {pct(len(changed_ios & mac_vs_old), len(changed_ios))}",
        f"  mac vs ios_new : {pct(len(changed_ios & mac_vs_new), len(changed_ios))}",
        "",
        "reading: the first pair is churn that no patch explains; the second is the",
        "subset a macOS-vs-iOS diff can even in principle localise. A macOS-vs-iOS",
        "count is not a patch list because the first number is not zero.",
    ]
    body = "\n".join(lines) + "\n"
    if a.out:
        with open(a.out, "w") as f:
            f.write(body)
        print(f"wrote {a.out}")
    sys.stdout.write(body)
    return 0


if __name__ == "__main__":
    sys.exit(main())
