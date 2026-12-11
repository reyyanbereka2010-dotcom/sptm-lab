#!/usr/bin/env python3
"""rebase_delta_sweep.py — 24A446-centered kext delta matrix.

Target (vulnerable) = 27.0.1 / 24A446.  Fix oracle = 27.2.1 / 24B156 and the
27.3 beta 24C5058a.  For each named kext it prints the function-body delta
(pairs / removed / added / sequence-changed) so a fix that lands *after* the
device build stands out.

Usage:
    venv/bin/python lab/kc/rebase_delta_sweep.py [--out FILE]
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import kext_semdiff as S  # noqa: E402

KC = "lab/kc"
TARGET = f"{KC}/27.0.1/24A446__iPhone17,5/kernelcache.release.iPhone17,5"
FIXES = [
    ("24B156 (27.2.1)", f"{KC}/27.2.1/24B156__iPhone17,5/kernelcache.release.iPhone17,5"),
    ("24C5058a (27.3b)", f"{KC}/24C5037i/24C5058a__iPhone17,5/kernelcache.release.iPhone17,5"),
]

# app-openable surface + the kexts behind the primary lead rows (full bundle ids
# so a short substring can never resolve to the wrong kext)
KEXTS = [
    "com.apple.AGXG17P", "com.apple.iokit.IOSurface", "com.apple.iokit.IOGPUFamily",
    "com.apple.driver.AppleJPEGDriver", "com.apple.driver.AppleM2ScalerCSCDriver",
    "com.apple.driver.AppleSEPKeyStore",
    "com.apple.driver.AppleH16ANEInterface", "com.apple.driver.AppleT8140ANEHAL",
    "com.apple.driver.AppleM68Buttons", "com.apple.iokit.IOHIDFamily",
    "com.apple.driver.AppleSPU", "com.apple.driver.AOPTouchKext",
    "com.apple.driver.AppleProxDriver",
    "com.apple.driver.AppleARMPMU", "com.apple.driver.AppleSPMI",
    "com.apple.driver.AppleEmbeddedTempSensor",
    "com.apple.driver.AppleTemperatureSensor", "com.apple.driver.AppleSMC",
    "com.apple.driver.ApplePMGR", "com.apple.driver.AppleT8140PMGR",
    "com.apple.iokit.IONVMeFamily", "com.apple.driver.AppleSmartIO2",
    "com.apple.driver.AppleStockholmControl",
    "com.apple.driver.AppleDCP", "com.apple.driver.AppleMobileDispH17P-DCP",
    "com.apple.iokit.IOMobileGraphicsFamily-DCP",
]


def summarize(old_path, new_path, names, out):
    print(f"\n===== {os.path.basename(os.path.dirname(new_path))} =====", file=out)
    for name in names:
        try:
            vo, to, oo = S.load_kext(old_path, name)
            vn, tn, on = S.load_kext(new_path, name)
        except BaseException as e:  # noqa: BLE001
            print(f"  {name:28s} SKIP ({type(e).__name__}: {e})", file=out)
            continue
        bo, bn = S.bodies(to, oo), S.bodies(tn, on)
        pairs = removed = added = changed = 0
        for kind, i, j in S.align(bo, bn, S.loose):
            if kind == "del":
                removed += 1
                continue
            if kind == "ins":
                added += 1
                continue
            pairs += 1
            lo = S.loose(bo[i][1], vo + bo[i][0])
            ln = S.loose(bn[j][1], vn + bn[j][0])
            if lo != ln:
                changed += 1
        print(f"  {name:28s} funcs {len(bo):5d}->{len(bn):5d}  "
              f"paired {pairs:5d}  seq-changed {changed:4d}  "
              f"removed {removed:3d}  added {added:3d}", file=out)
        out.flush()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="-")
    args = ap.parse_args()
    out = sys.stdout if args.out == "-" else open(args.out, "w")
    print(f"# rebase delta sweep: target = {TARGET}", file=out)
    for label, path in FIXES:
        if not os.path.exists(path):
            print(f"# MISSING fix image: {label} {path}", file=out)
            continue
        summarize(TARGET, path, KEXTS, out)
    if out is not sys.stdout:
        out.close()


if __name__ == "__main__":
    main()
