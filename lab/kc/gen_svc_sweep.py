#!/usr/bin/env python3
"""Generate JBApp/SvcSweepTable.swift -- the in-app exact-shape selector sweep.

For every app-openable IOUserClient whose kext carries IOExternalMethod
dispatch tables (kctriage inventory), emit the exact declared
(selector, scalarIn, structIn, scalarOut, structOut) tuples for that service.
The device sweep (`selsweep`) calls every tuple with patterned input; a
variable-size field (0xffffffff / kIOUCVariableStructureSize) becomes st=-1 and
the app expands it into a size ladder, because the dispatcher accepts any size
there and the handler must bound itself.

Why exact tuples. `IOConnectCallMethod` is rejected with kIOReturnBadArgument
*before* the handler runs unless the declared counts match the table entry
byte-for-byte.  The old `fuzzsvc` grid therefore only ever reached selectors
whose declared shape happened to be in its 36-shape list, and it always passed
zeroed input.  This table reaches every selector with nonzero input.

Usage:
  gen_svc_sweep.py /tmp/kctriage_full.json JBApp/SvcSweepTable.swift
"""
import argparse
import collections
import json
import sys

VAR = 0xffffffff            # kIOUCVariableStructureSize
VARW = -1                   # Swift encoding of VAR

# service class (IOKit name) -> kexts whose dispatch tables back it.
# AppleCLCD2 and IOMobileFramebuffer share the IMF user client (STATUS §126).
CLASS2KEXTS = {
    "IOSurfaceRoot": ["com.apple.iokit.IOSurface"],
    "AGXAcceleratorG14P": ["com.apple.AGXG14P"],
    "H1xANELoadBalancer": ["com.apple.driver.AppleH11ANEInterface"],
    "IOMobileFramebuffer": ["com.apple.iokit.IOMobileGraphicsFamily",
                            "com.apple.iokit.IOMobileGraphicsFamily-DCP"],
    "AppleCLCD2": ["com.apple.driver.AppleMobileDispH14P-DCP",
                   "com.apple.iokit.IOMobileGraphicsFamily",
                   "com.apple.iokit.IOMobileGraphicsFamily-DCP"],
    "AppleM2ScalerCSCDriver": ["com.apple.driver.AppleM2ScalerCSCDriver"],
    "AppleJPEGDriver": ["com.apple.driver.AppleJPEGDriver"],
}
# Services with no dispatch table: the type-2 generic fallback client answers
# only sels 0..2 (STATUS §132), so they get a small generated grid with input
# patterns, not the exact-shape treatment.
NO_TABLE = [
    "AppleKeyStore", "AppleMesaShim",
    "AppleSPUHIDDriver", "AppleSPUButtonDriver", "AppleProxHIDEventDriver",
    "AppleM68Buttons", "IOHIDEventDriver", "AppleSPUCT709", "AppleSPUMesaDriver",
    "AppleICA60", "AppleEmbeddedNVMeTemperatureSensor",
    "AHSTemperatureReporter", "AppleARMPMUTempSensor", "AppleARMPMUPowerSensor",
    # Added 2026-11-16: the two classes `svcscan all` reports OPENABLE that were
    # absent from every wired list.  Device evidence: both real captures
    # (results/svcscan_openable_24A446.txt 392 classes, 2026-11-07;
    # results/toolfix_live_svcscan_2026-11-10.txt 312 classes) list
    # `AppleARMPMUTempSensor` (with the PMU "U") and `AppleUserHIDEventService`,
    # and neither ever lists `AppleARMPMTempSensor` — the previous NO_TABLE
    # literal was a phantom spelling, so it is replaced (the tool's --svcscan
    # path flagged exactly these two as un-wired).
    "AppleUserHIDEventService",
]
# Selector-ceiling overrides where a kext holds two contiguous tables for two
# user-client variants.  IOSurface: 60-entry table A (live, device-verified
# STATUS §131) at 0x8077620 immediately followed by 60-entry table B at
# 0x8077f80, selected by [self+0x127]&1; only sel 0..59 exist on this client.
MAXSEL = {"IOSurfaceRoot": 59}


def var(v):
    return VAR if v >= 0xffffffff else v


def parse_svcscan_openable(path):
    """Extract the OPENABLE class names from a `svcscan all` capture.

    The harness prints a block:
        svcscan: scanned N nodes, M unique classes (attempts K)
        OPENABLE (P):
          ClassName  types=[0,1]
          ...
        all classes (M):            # only with `svcscan all`
          ...
    We take the first whitespace token of each line in the OPENABLE block.
    """
    names = []
    in_open = False
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if line.startswith("OPENABLE"):
                in_open = True
                continue
            if not in_open:
                continue
            if line.startswith("all classes") or line.startswith("svcscan:"):
                break
            s = line.strip()
            if not s:
                continue
            name = s.split()[0]
            if name[:1].isalpha():
                names.append(name)
    return names


def main():
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("tri", help="kctriage inventory JSON (e.g. validated 0x18)")
    ap.add_argument("out", help="output Swift path (JBApp/SvcSweepTable.swift)")
    ap.add_argument("--svcscan", metavar="CAPTURE",
                    help="a `svcscan all` device capture; report how its OPENABLE "
                         "classes line up with CLASS2KEXTS/NO_TABLE")
    ap.add_argument("--add", action="append", default=[], metavar="CLASS=KEXT[,KEXT]",
                    help="inject a confirmed app-openable service class and its "
                         "backing kext(s) before generating (repeatable).  This is "
                         "the G12 close-out step: run `svcscan all`, then --add the "
                         "classes it reports openable.")
    ap.add_argument("--generic", action="append", default=[], metavar="CLASS",
                    help="route a confirmed app-openable service class to the "
                         "generic probe grid (repeatable).  Needed for the "
                         "selector-map family (`getTargetAndTrapForIndex` stride "
                         "0x18 / `getTargetAndMethodForIndex` stride 0x30), whose "
                         "entries are NOT IOExternalMethodDispatch records, so no "
                         "exact (si,st,so,sos) can be emitted and CLASS2KEXTS is a "
                         "no-op for them.")
    a = ap.parse_args()

    for cls in a.generic:
        cls = cls.strip()
        if cls and cls not in NO_TABLE:
            NO_TABLE.append(cls)

    for spec in a.add:
        cls, sep, kexts = spec.partition("=")
        cls = cls.strip()
        if not sep or not cls or not kexts.strip():
            ap.error(f"--add expects CLASS=KEXT[,KEXT], got {spec!r}")
        dst = CLASS2KEXTS.setdefault(cls, [])
        for k in kexts.split(","):
            k = k.strip()
            if k and k not in dst:
                dst.append(k)

    if a.svcscan:
        openable = parse_svcscan_openable(a.svcscan)
        known = set(CLASS2KEXTS) | set(NO_TABLE)
        cov = [n for n in openable if n in known]
        cand = [n for n in openable if n not in known]
        print(f"svcscan openable classes: {len(openable)} "
              f"({len(cov)} already wired, {len(cand)} un-wired)")
        if cand:
            print("un-wired app-openable classes — decide and re-run with "
                  "--add CLASS=KEXT:")
            for n in cand:
                print("   ", n)

    tri = json.load(open(a.tri))
    out = a.out

    svc_shapes = collections.defaultdict(set)          # class -> {(sel,si,st,so,sos)}
    for cls, kexts in CLASS2KEXTS.items():
        cap = MAXSEL.get(cls, 0x7fffffff)
        for t in tri["tables"]:
            if t["kext"] not in kexts:
                continue
            for e in t["entries"]:
                if e["sel"] > cap:
                    continue
                svc_shapes[cls].add((e["sel"], var(e["scalarIn"]), var(e["structIn"]),
                                     var(e["scalarOut"]), var(e["structOut"])))

    lines = [
        "// Generated by lab/kc/gen_svc_sweep.py - do not hand-edit",
        "// Exact per-selector IOExternalMethodDispatch shapes for the app-openable",
        "// IOKit user clients (union of that service's backing kext tables).",
        "// st/sos == -1 means kIOUCVariableStructureSize: the caller sweeps a",
        "// size ladder because the dispatcher passes any size through to the",
        "// handler, which must bound itself.",
        "enum SvcSweepTable {",
        "    struct Shape {",
        "        let sel: Int, si: Int, st: Int, so: Int, sos: Int",
        "    }",
        "    static let varSize = -1",
        "",
        "    static let services: [(name: String, shapes: [Shape])] = ["]

    for cls in sorted(svc_shapes):
        shapes = sorted(svc_shapes[cls])

        def w(x):
            return VARW if x == VAR else x
        lines.append('        ("%s", [' % cls)
        toks = ["Shape(sel:%d, si:%d, st:%d, so:%d, sos:%d)"
                % (s, w(si), w(st), w(so), w(sos))
                for (s, si, st, so, sos) in shapes]
        for i in range(0, len(toks), 4):
            lines.append("            " + ", ".join(toks[i:i + 4]) + ",")
        lines.append("        ]),")
    lines.append("    ]")
    lines.append("")
    lines.append("    // Generic-surface services (no class-specific dispatch table).")
    lines.append("    static let genericServices = [")
    for cls in NO_TABLE:
        lines.append('        "%s",' % cls)
    lines.append("    ]")
    lines.append("    static let genericShapes: [Shape] = {")
    lines.append("        var out: [Shape] = []")
    lines.append("        let scal = [0, 1, 2, 3, 4, 8]")
    lines.append("        let str  = [0, 8, 12, 16, 24, 0x58, 0x100, 0x408, varSize]")
    lines.append("        for sel in 0...9 {")
    lines.append("            for v in scal { out.append(Shape(sel: sel, si: v, st: 0, so: 0, sos: 0)) }")
    lines.append("            for v in str {")
    lines.append("                out.append(Shape(sel: sel, si: 0, st: v, so: 0, sos: 0))")
    lines.append("                out.append(Shape(sel: sel, si: 0, st: 0, so: 0, sos: v))")
    lines.append("            }")
    lines.append("            out.append(Shape(sel: sel, si: 1, st: 8, so: 1, sos: 8))")
    lines.append("            out.append(Shape(sel: sel, si: 2, st: 0x10, so: 1, sos: 0x10))")
    lines.append("            out.append(Shape(sel: sel, si: 0, st: 0x58, so: 0, sos: 0x58))")
    lines.append("        }")
    lines.append("        return out")
    lines.append("    }()")
    lines.append("}")
    open(out, "w").write("\n".join(lines) + "\n")

    total = sum(len(v) for v in svc_shapes.values())
    print("wrote %s: %d exact-shape services, %d shapes (+%d generic services)"
          % (out, len(svc_shapes), total, len(NO_TABLE)))
    for cls in sorted(svc_shapes):
        nvar = sum(1 for s in svc_shapes[cls] if VAR in s)
        maxsel = max(s[0] for s in svc_shapes[cls])
        print("   %-30s shapes=%-4d (var=%-3d) maxsel=%d"
              % (cls, len(svc_shapes[cls]), nvar, maxsel))


if __name__ == "__main__":
    main()
