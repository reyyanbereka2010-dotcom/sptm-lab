#!/usr/bin/env python3
"""
test_swift_core_parity.py — Swift/Python parity for the on-device core.

Compiles JBApp/ExploitCore.swift + lab/swift_core_harness.swift with
swiftc (macOS host, no device needed), runs the harness, and asserts:

  1. every fixed-vector check in the harness passes (the same vectors as
     test_sptm_core.py, so ExploitCore.swift can be shown to behave
     identically to sptm_core.py), and
  2. the harness' stub campaign report matches sptm_core.run_campaign()
     key-for-key: schema_version, experiment, honesty flags, the whole
     configuration except the rng-derived seed fields, and every
     per-delta verdict / hit statistic and per-trial row.

Any drift between the Swift port and sptm_core.py is a bug in one of
them; this test is what catches it. Skips (exit 0) if swiftc is missing.

    python3 lab/test_swift_core_parity.py
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

sys.path.insert(0, ROOT)

try:
    import sptm_core as sc  # noqa: E402
except ImportError:
    sc = None

if sc is None:
    import unittest

    class TestSwiftCoreParitySkipped(unittest.TestCase):
        @unittest.skip("sptm_core.py not present on this branch")
        def test_parity(self):
            pass

ITERATIONS = 40
ROUNDS = 4
DELTAS = [0.0, 0.05, 0.1]
SEED = 0x20261022


def find_swiftc():
    for path in ("/usr/bin/swiftc", "/usr/local/bin/swiftc",
                 "/opt/homebrew/bin/swiftc"):
        if os.path.exists(path):
            return path
    return shutil.which("swiftc")


def assert_same_keys(path, a, b):
    ka, kb = set(a.keys()), set(b.keys())
    assert ka == kb, f"{path}: key drift {ka ^ kb} (swift-only {ka - kb}, python-only {kb - ka})"


def main():
    if sc is None:
        print("[!] sptm_core.py not present on this branch — skipping Swift parity test")
        return 0
    swiftc = find_swiftc()
    if not swiftc:
        print("[!] swiftc not found — skipping Swift parity test")
        return 0

    harness = os.path.join(HERE, "swift_core_harness", "main.swift")
    # host_shim.swift supplies os_proc_available_memory() for the macOS host;
    # the SDK marks it unavailable there. It is never part of the app build.
    shim = os.path.join(HERE, "swift_core_harness", "host_shim.swift")
    core = os.path.join(ROOT, "JBApp", "ExploitCore.swift")
    with tempfile.TemporaryDirectory() as td:
        bin_path = os.path.join(td, "swift_core_harness")
        proc = subprocess.run([swiftc, core, harness, shim, "-o", bin_path],
                              capture_output=True, text=True)
        if proc.returncode != 0:
            print(proc.stdout + proc.stderr)
            raise SystemExit(f"swiftc failed ({proc.returncode})")
        out = subprocess.run([bin_path], check=True,
                            capture_output=True, text=True).stdout

    lines = out.strip().splitlines()
    bad = [ln for ln in lines if ln.startswith("FAIL:")]
    assert not bad, f"harness failures: {bad}"

    assert lines[0].startswith("ok: "), lines[0]
    n_checks = sum(1 for ln in lines if ln.startswith(("ok:", "FAIL:")))
    assert not any(ln.startswith("FAIL") for ln in lines), lines

    payload = json.loads(lines[-1])
    swift = payload["report"]
    assert payload["vectors_ok"] is True

    py = sc.run_campaign(iterations=ITERATIONS, rounds=ROUNDS, seed=SEED,
                         deltas=DELTAS, client=sc.StubDmaClient())

    # 1. top-level report shape
    assert_same_keys("report", swift, py)
    for key in ("schema_version", "experiment", "trigger",
                "security_property", "separate_primitive_required"):
        assert swift[key] == py[key], f"{key} drift"
    for key in ("synthetic", "hardware_measurement"):
        assert swift[key] == py[key] is False, f"{key} drift"
    print(f"top-level report parity: OK ({n_checks} harness checks)")

    # 2. configuration: everything except the rng-derived seed fields
    assert_same_keys("configuration", swift["configuration"], py["configuration"])
    for key in ("iterations", "iterations_per_round", "rounds",
                "protect_access_delays", "variant", "dart_id", "sid",
                "client"):
        assert swift["configuration"][key] == py["configuration"][key], \
            f"configuration.{key} drift"
    assert swift["configuration"]["client"] == "stub"
    print("configuration parity: OK (seeds excluded — splitmix64 vs MT19937)")

    # 3. per-delta results: every statistic a stub can produce
    assert_same_keys("results", swift["results"], py["results"])
    for delta_key, r_swift in sorted(swift["results"].items()):
        r_py = py["results"][delta_key]
        # Swift's device-facing core also records any physical addresses it
        # classified as PTEs. The Python model deliberately has no PA source,
        # so this diagnostic is Swift-only; keep its shape checked while
        # requiring all shared report fields to remain exactly in parity.
        swift_only = set(r_swift) - set(r_py)
        assert swift_only == {"observed_pas"}, \
            f"{delta_key}: unexpected Swift-only fields {swift_only}"
        assert set(r_py) - set(r_swift) == set(), \
            f"{delta_key}: Python-only fields {set(r_py) - set(r_swift)}"
        assert isinstance(r_swift["observed_pas"], list)
        assert r_swift["observed_pas"] == [], \
            f"{delta_key}: deterministic stub unexpectedly reported physical addresses"
        for key in ("iterations", "hits", "pte_verdicts", "hit_rate",
                    "iterations_to_first_hit", "verdict_counts",
                    "round_hit_rates", "round_spread"):
            assert r_swift[key] == r_py[key], f"{delta_key}.{key} drift"
        assert r_swift["hits"] == 0 and r_swift["pte_verdicts"] == 0
        print(f"results parity: OK ({delta_key}: "
              f"hits={r_swift['hits']}/{r_swift['iterations']})")

    # 4. per-trial rows: shape and verdict stream
    for delta_key, rows_swift in sorted(swift["trials"].items()):
        rows_py = py["trials"][delta_key]
        assert len(rows_swift) == len(rows_py), f"{delta_key} row count drift"
        for i, (row_swift, row_py) in enumerate(zip(rows_swift, rows_py)):
            assert_same_keys(f"{delta_key}[{i}]", row_swift, row_py)
            for key in ("trial", "round", "trial_in_round", "verdict",
                        "pte_structured", "content_len"):
                assert row_swift[key] == row_py[key], \
                    f"{delta_key}[{i}].{key} drift"
            assert row_swift["verdict"] == "canary"
            assert row_swift["pte_structured"] is False
        print(f"trials parity: OK ({delta_key}: {len(rows_swift)} rows)")

    print("Swift/Python core parity: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
