#!/usr/bin/env python3
"""Regression tests pinning two shipped-scanner defects that were fixed.

Defect A (lab/kc/kext_delta_scan.py, lab/kc/ane_fix_diff.py):
    the "added guard" regex omitted ``tbz``/``tbnz``, so a fix that adds a
    single-bit test-and-branch guard was dropped from every candidate list
    (and from blinded_scan / guard_store_scan / crisp_fixes / guard_classify /
    kext_delta_3way, which read kext_delta_scan's JSON).

Defect B (lab/kc/ipc_port_request_table_scan.py):
    the stride-16 index predicate accepted only ``ubfiz #4,#0x20`` and the
    "table" marker was a bare ``movk #0xb9dc``.  Equal-semantics
    ``add Wd, Wn, Wm, uxtw #4`` / ``add Xd, Xn, Xm, lsl #4`` scalings were
    missed, and non-table functions that merely mention ``0xb9dc`` were
    false-positived.

Run with the project venv (capstone):
    ./venv/bin/python -m unittest -q test_scanner_tooling.py
"""

import importlib.util
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent
KC = REPO / "lab" / "kc"
KERNEL = KC / "kernel-24A446.decompressed"

SITE2 = 0xFFFFFFF00A21475C
SITE3 = 0xFFFFFFF00A214EAC
SITE1_READ = 0xFFFFFFF00A214FE4
KALLOC_HELPER = 0xFFFFFFF00A215638  # movk #0xb9dc but NOT a request-table fn
OTHER_PAC_AUTH = 0xFFFFFFF00A42B350   # movk #0xd6ef @ #0xd8! — different pointer


def _load(name):
    for p in (str(KC), str(REPO / "lab")):
        if p not in sys.path:
            sys.path.insert(0, p)
    spec = importlib.util.spec_from_file_location(name, KC / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


class GuardRegexFixTests(unittest.TestCase):
    """Defect A: tbz/tbnz must count as added control-flow guards."""

    def test_kext_delta_scan_anyguard_accepts_tbz_tbnz(self):
        m = _load("kext_delta_scan")
        for s in ("tbz w9, #0, 0xA", "tbnz w9, #6, 0xA",
                  "cbz x0, 0xA", "cbnz x0, 0xA", "b.hi 0xA", "brk #0"):
            self.assertTrue(m.ANYGUARD.match(s), s)
        for s in ("mov x0, x1", "cmp w0, w1", "ldr x0, [x1]"):
            self.assertFalse(m.ANYGUARD.match(s), s)

    def test_ane_fix_diff_guard_accepts_tbz_tbnz(self):
        m = _load("ane_fix_diff")
        for s in ("tbz w9, #0, 0xA", "tbnz w9, #6, 0xA", "b.lo 0xA"):
            self.assertTrue(m.GUARD.match(s), s)
        self.assertFalse(m.GUARD.match("mov x0, x1"))

    def test_other_guard_detectors_accept_tbz_tbnz(self):
        # Same defect class as ANYGUARD in the sibling detectors.
        m = _load("kext_fix_diff")
        for s in ("tbz w9, #0, 0xA", "tbnz w9, #6, 0xA", "cbz x0, 0xA"):
            self.assertTrue(m.GUARD.match(s), s)
        b = _load("kext_bounds_diff")
        for s in ("tbz w9, #0, 0xA", "b.hi 0xA", "cbnz x0, 0xA"):
            self.assertTrue(b.GUARD.search(s), s)
        g = _load("memcmp_guards")
        for s in ("tbz w9, #0, 0xA", "tbnz w9, #6, 0xA", "b.ls 0xA"):
            self.assertTrue(g.BR.match(s), s)


class IpcScannerFixTests(unittest.TestCase):
    """Defect B: all stride-16 encodings + the writeback fingerprint."""

    @classmethod
    def setUpClass(cls):
        if not KERNEL.exists():
            raise unittest.SkipTest(f"missing {KERNEL}")
        cls.ipc = _load("ipc_port_request_table_scan")
        # Reuse the decoder setup from the scanner itself.
        data, text_va = cls.ipc.load_kernel_text(KERNEL)
        _n, sections, _r = cls.ipc.kext_sections(data, "com.apple.kernel")
        _, text = cls.ipc.get_section(data, sections, "__TEXT_EXEC", "__text")
        if not text:
            _, text = cls.ipc.get_section(data, sections, "__TEXT", "__text")
        _nm, _base, starts = cls.ipc.funcstarts.decode(data, "com.apple.kernel")
        starts = sorted(starts)
        md = cls.ipc.Cs(cls.ipc.CS_ARCH_ARM64, cls.ipc.CS_MODE_LITTLE_ENDIAN)
        md.detail = True
        cls._by = {}
        for i, va in enumerate(starts):
            nxt = starts[i + 1] if i + 1 < len(starts) else text_va + len(text)
            insns = cls.ipc.disasm_fn(md, text, text_va, va, nxt)
            if len(insns) >= 8:
                cls._by[va] = insns

    def test_ubfiz_encoding_detected(self):
        self.assertIn("ubfiz", self.ipc.fn_stride16_index(self._by[SITE1_READ]))

    def test_add_uxtw_encoding_detected(self):
        self.assertIn("add-uxtw", self.ipc.fn_stride16_index(self._by[SITE3]))

    def test_add_lsl_encoding_detected(self):
        self.assertIn("add-lsl", self.ipc.fn_stride16_index(self._by[SITE2]))

    def test_fingerprint_true_for_table_function(self):
        self.assertTrue(self.ipc.fn_rt_fingerprint(self._by[SITE2]))

    def test_bare_movk_is_not_a_fingerprint(self):
        # 0xa215638 carries movk #0xb9dc (+ lsl stride) but no table load; the
        # original scanner admitted it, the fingerprint must reject it.
        insns = self._by[KALLOC_HELPER]
        self.assertTrue(self.ipc.fn_has_b9dc_table(insns))   # weak marker present
        self.assertFalse(self.ipc.fn_rt_fingerprint(insns))  # strong marker absent

    def test_fingerprint_drops_when_writeback_load_removed(self):
        insns = [i for i in self._by[SITE2] if "#0x68]!" not in i.op_str]
        self.assertFalse(self.ipc.fn_rt_fingerprint(insns))

    def test_other_pac_diversifier_is_not_rt_fingerprint(self):
        # 0xa42b350 loads `ldr x16,[x17,#0xd8]!` and authenticates with
        # movk #0xd6ef — a *different* PAC-diversified pointer.  Requiring the
        # #0x68 offset AND the 0xb9dc diversifier must reject it; a bare
        # `autda`/`movk` test would wrongly admit it as a request-table fn.
        self.assertFalse(self.ipc.fn_rt_fingerprint(self._by[OTHER_PAC_AUTH]))


class BitGuardTriageTests(unittest.TestCase):
    """tbz/tbnz-only added guards must be told apart from bounds guards.

    Widening ANYGUARD recovered real control-flow guards, but a single-bit
    test-and-branch whose operand is a *loaded struct field* or a *call return*
    is a flag/state gate, not a bounds check.  triage_bitguards.classify_added
    must say so, or a tbz/tbnz-only candidate would be mistaken for a recovered
    bounds fix.
    """

    def test_struct_field_bit_test_is_bit_gate(self):
        t = _load("triage_bitguards")
        verdict, kinds = t.classify_added(
            KC / "kernel-24A446.decompressed", KC / "kernel-24B119.decompressed",
            0xFFFFFFF00A392A7C, 0xFFFFFFF00A3D3674, ["tbz w8, #0, #0xA"])
        self.assertEqual(verdict, "bit-gate")
        self.assertTrue(kinds and kinds[0][2].startswith("bit-gate"))

    def test_call_return_bit_test_is_bit_gate(self):
        t = _load("triage_bitguards")
        verdict, kinds = t.classify_added(
            KC / "kernel-24A446.decompressed", KC / "kernel-24B119.decompressed",
            0xFFFFFFF00A5214CC, 0xFFFFFFF00A562BD8, ["tbz w0, #0, #0xA"])
        self.assertEqual(verdict, "bit-gate")


if __name__ == "__main__":
    unittest.main()
