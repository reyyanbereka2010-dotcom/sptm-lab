#!/usr/bin/env python3
"""Unit test for lab/kc/gen_svc_sweep.py — the G12 census-map close-out generator.

Locks the 2026-11-16 coverage fix: the `NO_TABLE` generic list must contain every
class `svcscan all` reports OPENABLE, and must not carry a phantom spelling.
Host-only; no device.

  python3 lab/test_gen_svc_sweep.py

The real device captures live under results/ but are untracked, so the test uses an
embedded synthetic capture for the parser/coverage assertions and only *additionally*
checks the real captures when they happen to be present on disk (never a hard fail).
"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
KC = os.path.join(HERE, "kc")
GEN = os.path.join(KC, "gen_svc_sweep.py")
TRI = os.path.join(HERE, "..", "results", "kctriage_0x18_2026-11-15",
                   "kctriage_all_24A446_0x18_validated.json")

sys.path.insert(0, KC)
import gen_svc_sweep as G  # noqa: E402

# A minimal `svcscan all` OPENABLE block, shaped exactly like the harness prints it.
SYNTH = """\
svcscan: scanned 10 nodes, 4 unique classes (attempts 1)
OPENABLE (3):
  AppleCLCD2  types=[0,1]
  AppleARMPMUTempSensor  types=[2]
  AppleUserHIDEventService  types=[2]
all classes (4):
  AppleCLCD2
  AppleARMPMUTempSensor
  AppleUserHIDEventService
  SomethingElse
"""


def main():
    fails = []

    def expect(label, got, want):
        ok = got == want
        print(f"  [{'ok' if ok else 'FAIL'}] {label}: {got}")
        if not ok:
            fails.append(f"{label}: got {got!r} want {want!r}")

    # 1) the two device-openable classes are wired, the phantom is not
    expect("AppleARMPMUTempSensor in NO_TABLE", "AppleARMPMUTempSensor" in G.NO_TABLE, True)
    expect("AppleUserHIDEventService in NO_TABLE", "AppleUserHIDEventService" in G.NO_TABLE, True)
    expect("phantom AppleARMPMTempSensor absent", "AppleARMPMTempSensor" not in G.NO_TABLE, True)

    # 2) parser pulls exactly the OPENABLE block (not the all-classes tail)
    d = tempfile.mkdtemp(prefix="svcsweep.")
    cap = os.path.join(d, "cap.txt")
    with open(cap, "w") as fh:
        fh.write(SYNTH)
    got = G.parse_svcscan_openable(cap)
    expect("parse_svcscan_openable", got,
           ["AppleCLCD2", "AppleARMPMUTempSensor", "AppleUserHIDEventService"])

    # 3) every class in that synthetic OPENABLE set is covered by the wired lists
    known = set(G.CLASS2KEXTS) | set(G.NO_TABLE)
    un = [n for n in got if n not in known]
    expect("synthetic openable set fully wired", un, [])

    # 4) if a real capture is on disk, the CLI must report zero un-wired classes
    real = os.path.join(HERE, "..", "results", "svcscan_openable_24A446.txt")
    if os.path.exists(real) and os.path.exists(TRI):
        r = subprocess.run([sys.executable, GEN, TRI, os.path.join(d, "out.swift"),
                            "--svcscan", real], capture_output=True, text=True)
        line = next((l for l in r.stdout.splitlines()
                     if l.startswith("svcscan openable classes:")), "")
        expect("real capture un-wired == 0", line.endswith("0 un-wired)"), True)
    else:
        print("  [skip] real capture / triage JSON not present")

    print()
    if fails:
        print(f"FAILED ({len(fails)}):")
        for f in fails:
            print("  -", f)
        sys.exit(1)
    print("all gen_svc_sweep tests passed")


if __name__ == "__main__":
    main()
