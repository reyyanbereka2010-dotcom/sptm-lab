#!/usr/bin/env python3
"""T-DEVICE-MATRIX: join the statically-enumerated kernel surfaces to the
on-device test commands that exercise them, and flag the gaps.

Objective (part 2): "prep all surfaces/primitives for device side testing."
When the phone is offline (both A15 test units show `unavailable` in
`xcrun devicectl list devices`), the deliverable that still moves the work
forward is a *coverage matrix*: for every surface the host passes named, the
exact on-device command + argument vector + oracle, and -- just as important --
every surface with **no** device command, stated explicitly so it is a known
gap rather than an assumed hole.

Inputs (all read-only):
  * results/selmap_census_24A446_2026-11-15/selmap_dispatchers.json
        the 14 getTargetAnd*ForIndex selector maps across 10 kexts
        (T-CENSUS-SELMAP); their handlers are the roots of T-ACCEL-VCALL.
  * `git show HEAD:JBApp/SSHServer.swift`
        the on-device shell dispatch (`execute(_:)`) -- the authoritative
        command set.  The working tree has this file deleted (it is part of the
        pre-existing dirty set the operator asked not to touch), so it is read
        from HEAD, not from disk.
  * `git show HEAD:JBApp/SvcSweepTable.swift`
        the exact-shape `selsweep` service list.
  * lab/kc/gen_svc_sweep.py  (CLASS2KEXTS: service class -> backing kexts)
  * results/kctriage_0x18_2026-11-15/kctriage_all_24A446_0x18_validated.json

Besides the 14 census selector maps, the tool also states coverage for the
non-census *entry-class* surfaces the host passes named (T-INPUT-BASE method side,
the copy-from-user family, G17 the property path, G18 the MIG scalar entry) --
see ENTRY_CLASS_SURFACES.  A surface with an empty command list is printed as an
explicit gap.

Usage:
  device_surface_matrix.py [--repo ROOT] [--json OUT]
"""

import argparse
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_DEFAULT = os.path.dirname(os.path.dirname(HERE))

# ---------------------------------------------------------------------------
# Curated surface -> on-device command map.
#
# Each entry is grounded in the SPBYHelper help text / command bodies (read
# from HEAD by the tool; every token below is checked against the live dispatch
# set, so a stale name makes the run fail loudly).  Keys are the census kexts
# (T-CENSUS-SELMAP); values are the commands that exercise that kext's
# app-reachable surface.  An empty list is a *gap*: the kext owns a selector map
# but the harness has no command that reaches it.
# ---------------------------------------------------------------------------
CENSUS_KEXT_CMDS = {
    "com.apple.driver.AppleM2ScalerCSCDriver": {
        "cmds": ["scalerfuzz"],
        "note": "M2ScalerCSCDriver 12-selector map; scalerfuzz = legacy 12 "
                "pins (Agent-mode 'iosurfacc' is not an SSH command)",
    },
    "com.apple.iokit.IOSurface": {
        "cmds": ["ioscall", "iospin", "ioscensus", "iosclirace", "iosrace",
                 "f1test", "surfhunt"],
        "note": "IOSurfaceRootUserClient (table A @0x8077620, 60 sels); "
                "f1test = compressed-plane 32-bit-wrap F1OOB probe",
    },
    "com.apple.iokit.IOGPUFamily": {
        "cmds": ["metalfuzz", "metalblit", "agxfuzz", "race"],
        "note": "IOGPU reached indirectly through AGX/Metal, not by a direct "
                "IOGPUDeviceUserClient selector sweep",
    },
    "com.apple.driver.DiskImages": {
        "cmds": ["probe", "dirace"],
        "note": "DIDeviceIOUserClient sel6 0xc58-byte output (F1 info-leak "
                "candidate); 'probe -didevice'",
    },
    # ---- gaps: selector map present, no on-device command -------------------
    "com.apple.driver.AppleMultitouchDriver": {"cmds": [], "note": "gap"},
    "com.apple.driver.AppleActuatorDriver":   {"cmds": [], "note": "gap"},
    "com.apple.driver.AppleSMC":              {"cmds": [], "note": "gap"},
    "com.apple.driver.FairPlayIOKit":         {"cmds": [], "note": "gap"},
    "com.apple.iokit.IOAudio2Family":         {"cmds": [], "note": "gap"},
    "com.apple.iokit.IOStreamFamily":         {"cmds": [], "note": "gap"},
}

# Non-census surfaces the harness already covers (the wider app-openable set).
OTHER_SURFACES = [
    ("AGXAcceleratorG14P", ["agxfuzz", "metalfuzz", "metalblit", "race"],
     "GPU accelerator; G11 sibling of the M2Scaler map"),
    ("AppleCLCD2", ["clcdfuzz", "imfbringup"],
     "IMF table shapes; shares the IMF user client"),
    ("IOMobileFramebuffer", ["imffuzz", "imfbringup", "imfrace", "imfrace5",
                             "imfrace5b"],
     "IMF 112459 sel15/20 race"),
    ("AppleJPEGDriver", ["jpeg", "jrace", "bgrace", "madvprobe"],
     "DMA sels 1/3/4/5/6/7 (88/4096/3488); jrace = §4B/§4E campaign"),
    ("H1xANELoadBalancer", ["anefuzz", "anemap", "anetype", "aneasync",
                            "anecall", "anecseq", "aneprobe", "aneprog",
                            "anepdesc"],
     "ANE sels 0..10 exact-size (112509)"),
    ("IOSurfaceRoot", ["ioscall", "iospin", "ioscensus", "selsweep"],
     "selsweep service name for the IOSurface user client"),
    ("AppleSMC-fm", ["dupertest"], "fm10..fm21 SMC reads + DOVI RPU crosswalk"),
    ("IPC/mach-port", ["ipcfuzz", "ipclong", "ipc1race", "portcount"],
     "112507 ipc_port request-table OOB index"),
    ("NECP", ["necpfuzz"], "112507 NECP setsockopt reach"),
    ("VideoToolbox/AVC", ["avcfuzz", "avread", "avplay", "avthumb", "vtprobe",
                          "vtjpeg"],
     "out-of-process decode campaign"),
    ("ImageIO/CG", ["astcfuzz", "cfuzz", "lpheic", "qltest", "pdfdraw",
                    "pdfpreview", "fontprobe", "cgbias", "shading"],
     "content decoders"),
    ("sysctl", ["ksysfuzz", "sysctl"], "sysctl surface fuzz"),
    ("whole-IOKit-plane", ["svcscan", "selsweep", "fuzzsvc", "selftest"],
     "definitive app-openable service census"),
]

# ---------------------------------------------------------------------------
# Non-census *entry-class* surfaces: the app-reachable input classes the static
# passes named (T-INPUT-BASE method/trap ABI, the copy-from-user family, G17 the
# property path, G18 the MIG scalar entry).  These are NOT the 14 census selector
# maps, so they need their own coverage statement -- the objective asks to prep
# *all* surfaces, and the point is to name the ones with no device command so a
# session does not assume they are covered.  An empty command list is a gap: the
# class has a bounded-negative static resolution but no HEAD command reaches it.
# ---------------------------------------------------------------------------
ENTRY_CLASS_SURFACES = [
    ("method ABI (IOExternalMethodDispatch, T-INPUT-BASE method side)",
     ["ioscall", "iospin", "selsweep", "anecall", "scalerfuzz", "jpeg"],
     "reached by the per-service selector commands above; the typed "
     "`io_connect_method*` wrappers also bound scalar count (<=16) and struct "
     "size (<=0x1000) before dispatch (STATUS 375)"),
    ("copy-from-user family (copyin/copyout, G5/G13/G14/G15/G16)",
     ["decmpfs", "ksysfuzz"],
     "dynamic complement of the static read/write sweeps"),
    ("G17 property deserialization (io_connect_set_properties)", [],
     "GAP: no HEAD command calls IOConnectSetCFProperties -> "
     "needs a JBApp dispatch case"),
    ("G18 MIG io_connect_* scalar entry "
     "(set_notification_port/add_client/get_service)", [],
     "GAP: no HEAD command calls IOConnectSetNotificationPort/AddClient/"
     "GetService -> needs a JBApp dispatch case"),
    ("G19 external-method delegation (ApplePPMUserClient, F2 sel[30] / F3 sel[24])",
     ["probe"],
     "COVERED: `probe ApplePPMCPMS -types` runs IOServiceGetMatchingService + "
     "IOServiceOpen(type 0..7) on the provider -> expect NoDevice/NotPrivileged "
     "on every type (the class requires com.apple.private.ppm.client). A "
     "success-open is the OPEN branch; follow up with IOConnectCallMethod "
     "sel[30] and byte-count the output"),
]


def git_show(repo, path):
    return subprocess.run(["git", "show", f"HEAD:{path}"], cwd=repo,
                          capture_output=True, text=True, check=True).stdout


def parse_dispatch(ssh_src):
    # execute(_:) body -> command tokens
    m = re.search(r"private func execute\(_ line: String\).*?\n    private func cmd",
                  ssh_src, re.S)
    body = m.group(0) if m else ssh_src
    return sorted(set(re.findall(r'\bcase "([a-z0-9_]+)"', body)))


def parse_svc_sweep(swift_src):
    exact = re.findall(r'\("([A-Za-z0-9_]+)", \[', swift_src)
    generic = re.search(r"static let genericServices = \[(.*?)\]", swift_src, re.S)
    gen = re.findall(r'"([A-Za-z0-9_]+)"', generic.group(1)) if generic else []
    return exact, gen


def parse_class2kexts(path):
    src = open(path).read()
    m = re.search(r"CLASS2KEXTS = \{(.*?)\n\}", src, re.S)
    out = {}
    for name, lst in re.findall(r'"([^"]+)":\s*\[(.*?)\]', m.group(1), re.S):
        out[name] = re.findall(r'"([^"]+)"', lst)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=REPO_DEFAULT)
    ap.add_argument("--json", default=None)
    a = ap.parse_args()
    repo = a.repo

    maps = json.load(open(os.path.join(
        repo, "results/selmap_census_24A446_2026-11-15/selmap_dispatchers.json")))["maps"]
    ssh_src = git_show(repo, "JBApp/SSHServer.swift")
    svc_src = git_show(repo, "JBApp/SvcSweepTable.swift")
    c2k = parse_class2kexts(os.path.join(repo, "lab/kc/gen_svc_sweep.py"))

    cmds = parse_dispatch(ssh_src)
    cmd_set = set(cmds)
    exact_svcs, generic_svcs = parse_svc_sweep(svc_src)

    # kext -> exact-shape selsweep services (via CLASS2KEXTS)
    kext2svc = {}
    for svc, kexts in c2k.items():
        for k in kexts:
            kext2svc.setdefault(k, []).append(svc)

    # validate every curated command token against the live dispatch set
    bad = []
    for kext, rec in CENSUS_KEXT_CMDS.items():
        for c in rec["cmds"]:
            if c not in cmd_set:
                bad.append((kext, c))
    for name, cl, _ in OTHER_SURFACES:
        for c in cl:
            if c not in cmd_set:
                bad.append((name, c))
    for name, cl, _ in ENTRY_CLASS_SURFACES:
        for c in cl:
            if c not in cmd_set:
                bad.append((name, c))
    if bad:
        for kext, c in bad:
            sys.stderr.write(f"UNKNOWN COMMAND {c!r} for {kext!r}\n")
        return 2

    kexts = sorted({m["kext"] for m in maps})
    rows = []
    for m in maps:
        k = m["kext"]
        svcs = sorted(set(kext2svc.get(k, [])))
        cur = CENSUS_KEXT_CMDS.get(k, {"cmds": [], "note": "unmapped"})
        sweep = [f"selsweep svc={s}" for s in svcs
                 if s in exact_svcs or s in generic_svcs]
        covered = bool(cur["cmds"] or sweep)
        rows.append({
            "kext": k,
            "map_base": m["base"],
            "stride": m["stride"],
            "selectors": m["count"],
            "kind": m["kind"],
            "custsweep": svcs,
            "cmds": cur["cmds"],
            "selsweep": sweep,
            "covered": covered,
            "note": cur["note"],
        })

    report = {
        "dispatch_commands": cmds,
        "dispatch_command_count": len(cmds),
        "exact_shape_services": exact_svcs,
        "generic_services": generic_svcs,
        "class2kexts": c2k,
        "census_maps": len(maps),
        "census_kexts": len(kexts),
        "rows": rows,
        "other_surfaces": [{"surface": n, "cmds": c, "note": t}
                           for n, c, t in OTHER_SURFACES],
        "entry_class_surfaces": [{"surface": n, "cmds": c, "note": t}
                                 for n, c, t in ENTRY_CLASS_SURFACES],
        "gaps": [r["kext"] for r in rows if not r["covered"]],
    }

    print(f"on-device dispatch commands : {len(cmds)}")
    print(f"selsweep exact-shape svcs   : {len(exact_svcs)}  "
          f"(+{len(generic_svcs)} generic)")
    print(f"census maps / kexts         : {len(maps)} / {len(kexts)}")
    print(f"census kexts with a command : {sum(1 for r in rows if r['covered'])}")
    print(f"census kexts with NO command: {len(report['gaps'])}")
    print()
    print(f"{'census kext':44s} {'sels':>5s}  coverage")
    for r in rows:
        cov = ",".join(r["cmds"] + r["selsweep"]) or "-- GAP --"
        print(f"  {r['kext']:42s} {r['selectors']:>5d}  {cov}")
    print()
    print("=== gaps (selector map, no on-device command) ===")
    for g in report["gaps"]:
        print(f"  {g}")

    print()
    print("=== entry-class surfaces (static input classes, not census maps) ===")
    for n, cl, note in ENTRY_CLASS_SURFACES:
        cov = ",".join(cl) if cl else "-- GAP (no HEAD command) --"
        print(f"  {n}")
        print(f"      cmds : {cov}")
        print(f"      note : {note}")

    if a.json:
        json.dump(report, open(a.json, "w"), indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
