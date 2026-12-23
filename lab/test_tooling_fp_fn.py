#!/usr/bin/env python3
"""Pin that known tooling defects do not produce false positives/negatives.

Each test names the defect class it guards:
  FN = would miss a real finding
  FP = would invent a finding that is not there
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "lab"))

from kext_names import KextNameError, resolve_kext_name  # noqa: E402
from lab import parse_devicetree  # noqa: E402


@unittest.skipUnless(
    (ROOT / "lab/dt/27.0.1/dtree.raw").is_file()
    and (ROOT / "lab/dt/27.2/dtree.dtree.json").is_file(),
    "DeviceTree fixtures not present on this branch",
)
class TestDeviceTreeNoFN(unittest.TestCase):
    """F3: 4-byte node name `sgx` must not be missed (FN for GPU knobs)."""

    def test_sgx_is_target_in_27_0_1(self):
        raw = (ROOT / "lab/dt/27.0.1/dtree.raw").read_bytes()
        root, _end = parse_devicetree.parse_node(raw, 0, "")
        nodes = []
        parse_devicetree.walk(root, nodes)
        sgx = [n for n in nodes if n.get("__name") == "sgx"]
        self.assertEqual(len(sgx), 1, "sgx node must exist [FN if 0]")
        self.assertTrue(
            parse_devicetree.is_target(sgx[0]),
            "sgx must match is_target via __name, not decoded props['name']",
        )
        # props['name'] stays decoded (int/dict) — shape tests depend on it
        self.assertNotIsInstance(sgx[0]["props"]["name"], str)

    def test_dart_count_stable(self):
        for ver in ("27.0.1", "27.2"):
            tree = json.loads(
                (ROOT / f"lab/dt/{ver}/dtree.dtree.json").read_text()
            )
            darts = [n for n in tree if str(n.get("__name", "")).startswith("dart")]
            self.assertEqual(
                len(darts), 19,
                f"{ver}: dart-* count must stay 19 (FN/FP if drift)",
            )


@unittest.skipUnless(
    (ROOT / "lab/dt/27.0.1/dtree.dtree.json").is_file(),
    "DeviceTree JSON fixtures not present on this branch",
)
class TestDtVerifyNoCwdFN(unittest.TestCase):
    """F4: dt_verify must work from a non-repo cwd (else silent skip / crash)."""

    def test_runs_from_tmp(self):
        proc = subprocess.run(
            [sys.executable, str(ROOT / "lab/dt_verify.py")],
            cwd="/tmp",
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("GPU node 'sgx'", proc.stdout)
        self.assertIn("verify-gmmu-tlbis-at-sync: nodes=['sgx']", proc.stdout)
        # 27.0.1 must show empty verify knob (not a FP claiming the 27.2 property)
        block_2701 = proc.stdout.split("=== 27.2 ===", 1)[0]
        self.assertIn("verify-gmmu-tlbis-at-sync: nodes=[]", block_2701)


@unittest.skipUnless(
    (ROOT / "sptm_27.0.1.bin").is_file(),
    "sptm_27.0.1.bin not present on this branch",
)
class TestSptmStringsNoFpFn(unittest.TestCase):
    """F1/F2: zerofill must not decode as header bytes (FP); real strings work (FN)."""

    def test_real_cstring_still_resolves(self):
        proc = subprocess.run(
            [sys.executable, str(ROOT / "lab/sptm_strings.py"),
             str(ROOT / "sptm_27.0.1.bin"), "0xfffffff027005b25"],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("issue-gmmu-tlbis-at-retype", proc.stdout)


class TestKextNameResolutionNoSilentFN(unittest.TestCase):
    """F13/F14: short names resolve uniquely; ambiguity errors (no wrong pick)."""

    KNOWN = [
        "com.apple.driver.AppleJPEGDriver",
        "com.apple.iokit.IOSurface",
        "com.apple.kec.Compression",
        "com.apple.AppleFSCompression.AppleFSCompressionTypeZlib",
    ]

    def test_short_jpeg_resolves(self):
        self.assertEqual(
            resolve_kext_name("AppleJPEGDriver", self.KNOWN),
            "com.apple.driver.AppleJPEGDriver",
        )

    def test_exact_unchanged(self):
        self.assertEqual(
            resolve_kext_name("com.apple.iokit.IOSurface", self.KNOWN),
            "com.apple.iokit.IOSurface",
        )

    def test_ambiguous_substring_raises(self):
        # "Compression" uniquely matches last-component com.apple.kec.Compression
        # (by design — see TOOLING_FIXES F7). Ambiguity is a multi-match substring
        # with no unique last-component, e.g. "Apple" against this set.
        self.assertEqual(
            resolve_kext_name("Compression", self.KNOWN),
            "com.apple.kec.Compression",
        )
        with self.assertRaises(KextNameError):
            resolve_kext_name("Apple", self.KNOWN)

    def test_unknown_raises(self):
        with self.assertRaises(KextNameError):
            resolve_kext_name("NotARealKext", self.KNOWN)


@unittest.skipUnless(
    (ROOT / ".analysis/27.2.1_24B156/kernel-24B156.decompressed").is_file(),
    "24B156 decompressed kernelcache not present",
)
class TestMethodTableShortNameNoFN(unittest.TestCase):
    """F13 [O]: short AppleJPEGDriver must find the same table as the full id."""

    KC = ROOT / ".analysis/27.2.1_24B156/kernel-24B156.decompressed"
    SCRIPT = ROOT / "lab/kc/method_table.py"

    def _run(self, kext: str) -> str:
        pwn = Path.home() / "pwnenv/bin/python"
        py = str(pwn) if pwn.is_file() else sys.executable
        proc = subprocess.run(
            [py, str(self.SCRIPT), str(self.KC), kext, "--style", "2022"],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
        return proc.stdout

    def test_short_equals_full(self):
        short = self._run("AppleJPEGDriver")
        full = self._run("com.apple.driver.AppleJPEGDriver")
        self.assertRegex(short, r"tables found: [1-9]")
        self.assertRegex(full, r"tables found: [1-9]")
        # Same entry count line must appear in both (no silent zero on short).
        self.assertIn("entries=10", short)
        self.assertIn("entries=10", full)


if __name__ == "__main__":
    unittest.main()
