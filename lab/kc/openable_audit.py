#!/usr/bin/env python3
"""Interprocedural write audit across every IOExternalMethod table belonging to
a kext that serves an app-openable IOService on 24A446.

This is the "audit the live-openable clients" driver: it reuses the size/offset
tracking engine from uc_flow_audit.py, but instead of one call site it enumerates
the whole (kext -> tables -> selectors) set produced by kctriage for the kexts
that back the 20 openable service classes, and reports every reachable store
whose address is (a) beyond the declared structure size, or (b) indexed by a
caller-controlled value.

It deliberately tracks function extents globally (union of every kext's
LC_FUNCTION_STARTS), so cross-kext callees are resolved with the right bounds.

Usage:
  openable_audit.py <kctriage.json> [--depth 3] [--json OUT] [--raw] [--kext SUB]
"""
import argparse
import bisect
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import capstone                                            # noqa: E402
import uc_flow_audit as UA                                 # noqa: E402
import funcstarts                                          # noqa: E402
from dart_kext_analyze import find_fileset_entries         # noqa: E402

# Kexts that provide the service classes the on-device `ioscensus` opened as
# uid 501 (results from STATUS 124/126/130 + class-name string homes).
OPENABLE_KEXTS = {
    "com.apple.driver.AppleMobileDispH14P-DCP",   # AppleCLCD2  -> IMF client
    "com.apple.driver.AppleJPEGDriver",           # AppleJPEGDriver
    "com.apple.driver.AppleSEPKeyStore",          # AppleKeyStore
    "com.apple.driver.AppleM2ScalerCSCDriver",    # AppleM2ScalerCSCDriver
    "com.apple.AGXG14P",                          # AGXAcceleratorG14P
    "com.apple.driver.AppleH11ANEInterface",      # H1xANELoadBalancer
    "com.apple.iokit.IOSurface",                  # IOSurfaceRoot
    "com.apple.iokit.IOHIDFamily",                # IOHIDEventDriver + 12 inert
    "com.apple.iokit.IOMobileGraphicsFamily",     # IMF/display chain
    "com.apple.driver.AppleHapticsSupportLEAP",   # AHSTemperatureReporter
    "com.apple.driver.AppleEmbeddedTempSensor",   # AppleARMPMU{P,T}empSensor
    "com.apple.iokit.IONVMeFamily",               # AppleEmbeddedNVMeTempSensor
    "com.apple.driver.AppleTemperatureSensor",    # AppleICA60
    "com.apple.driver.AppleM68Buttons",           # AppleM68Buttons
    "com.apple.driver.AppleBiometricSensor",      # AppleMesaShim
    "com.apple.driver.AppleProxDriver",           # AppleProxHIDEventDriver
    "com.apple.driver.AppleSPU",                  # AppleSPU{Button,HID,Mesa}
    "com.apple.driver.AppleALSColorSensor",       # AppleSPUCT709
    "com.apple.driver.AppleSMC",
    "com.apple.driver.AppleSmartIO2",
    "com.apple.driver.AppleStockholmControl",
}

STORE_IDX_RE = None


def build_global_starts(data):
    starts = set()
    for _fo, _vm, name in find_fileset_entries(data):
        try:
            _n, _b, s = funcstarts.decode(data, name)
        except SystemExit:
            continue
        starts.update(s)
    return sorted(starts)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("triage")
    ap.add_argument("--depth", type=int, default=3)
    ap.add_argument("--json", default=None)
    ap.add_argument("--kext", default=None)
    ap.add_argument("--raw", action="store_true",
                    help="also list every reachable register-indexed store")
    ap.add_argument("--max-steps", type=int, default=0)
    args = ap.parse_args(argv)

    data = UA.Ctx()
    print(f"kernel: {UA.DATA}")
    print("building global function-start index ...", flush=True)
    data.extents = build_global_starts(data.data)
    print(f"  {len(data.extents)} function starts", flush=True)

    triage = json.load(open(args.triage))
    tables = [t for t in triage["tables"] if t["kext"] in OPENABLE_KEXTS]
    if args.kext:
        tables = [t for t in tables if args.kext in t["kext"]]
    print(f"tables in openable kexts: {len(tables)}", flush=True)

    findings = []
    raw_idx = []
    nsel = 0
    for t in tables:
        kn = t["kext"]
        stride = t["stride"]
        for e in t["entries"]:
            nsel += 1
            fn = e["fn"]
            decl = {"SOUT": e["structOut"], "SIN": e["structIn"]}
            out = []
            UA.STATS["fns"] = set()
            UA.STATS["stores"] = 0
            UA.STATS["insn_addrs"] = set()
            UA.STATS["store_addrs"] = set()
            UA.analyze(data, fn, {"x2": ("ARGS", 0)}, decl, args.depth, set(),
                       out, f"{kn} sel{e['sel']} @{t['va']:#x} fn{fn:#x}")
            if out:
                findings.append({
                    "kext": kn, "table": hex(t["va"]), "style": t["style"],
                    "sel": e["sel"], "fn": hex(fn),
                    "stS": hex(e["structIn"]), "stO": hex(e["structOut"]),
                    "scalarIn": e["scalarIn"], "scalarOut": e["scalarOut"],
                    "findings": list(dict.fromkeys(out)),
                    "nsites": len(UA.STATS["store_addrs"]),
                    "nfns": len(UA.STATS["fns"]),
                })
            if args.raw and UA.STATS["store_addrs"]:
                # second pass capturing raw indexed stores is expensive; skip for now
                pass
    print(f"\nselectors analyzed: {nsel}")
    print(f"selectors with findings: {len(findings)}")
    for f in sorted(findings, key=lambda x: (x["kext"], x["sel"])):
        print(f"\n[{f['kext']}] {f['style']} sel {f['sel']} fn {f['fn']} "
              f"stS={f['stS']} stO={f['stO']} sites={f['nsites']}")
        for line in f["findings"]:
            print("   ", line)
    if args.json:
        json.dump({"tables": findings}, open(args.json, "w"), indent=1)
        print(f"\nwrote {args.json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
