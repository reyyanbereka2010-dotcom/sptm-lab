#!/usr/bin/env python3
"""Regression tests for the corrected ipc request-table index-consumer scanner.

Pins the behaviour that the shipped ``ipc_port_request_table_scan.py`` got
wrong: the stride-16 predicate must accept all three equal-semantics
encodings, the request-table fingerprint must be the
``ldr xN,[xM,#0x68]!`` + ``movk #0xb9dc`` + ``autda`` triple (not a bare
``movk``), and the enumerated consumer set on the bootable 24A446 kernel must
be exactly the four attacker-indexed sites plus the grow path.

The scanner under test lives in ``lab/kc/ipc_idx_consumers.py``.  There is no
``lab/kc/__init__.py``, so the module is loaded by path.  Capstone is only
available in the project venv, so run these with::

    ./venv/bin/python -m unittest -q test_ipc_idx_consumers.py
"""

import importlib.util
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent
KC = REPO / "lab" / "kc"
KERNEL = KC / "kernel-24A446.decompressed"

# 24A446 ground truth (see results/krw_probe_2026-11-10e/).
SITE1_READ = 0xFFFFFFF00A214FE4   # ubfiz stride-16
SITE2 = 0xFFFFFFF00A21475C        # add-lsl stride-16
WALK_INDEX = 0xFFFFFFF00A21482C   # add-lsl index, consumed via tag/bound use
SITE3 = 0xFFFFFFF00A214EAC        # add-uxtw stride-16
SITE4 = 0xFFFFFFF00A215050        # add-lsl + ubfiz
GROW = 0xFFFFFFF00A21493C         # add-lsl stride-16 (table grow)
KALLOC_HELPER = 0xFFFFFFF00A215638  # movk #0xb9dc, but NOT a request-table fn
WALK1 = 0xFFFFFFF00A215E24        # fingerprint only (walk/teardown)
WALK2 = 0xFFFFFFF00A22323C        # fingerprint only (walk/teardown)
EXPECTED_CONSUMERS = sorted([SITE1_READ, SITE2, WALK_INDEX, SITE3, SITE4, GROW])
EXPECTED_FN_COUNT = 10
SITE2_RT_LOAD = 0xFFFFFFF00A214770


def _load_module():
    for p in (str(KC), str(REPO / "lab")):
        if p not in sys.path:
            sys.path.insert(0, p)
    spec = importlib.util.spec_from_file_location(
        "ipc_idx_consumers", KC / "ipc_idx_consumers.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ipc = _load_module()


class _KernelScan:
    """Decode every core-kernel function once and cache the results."""

    def __init__(self):
        data = KERNEL.read_bytes()
        _n, sections, _r = ipc.kext_sections(data, "com.apple.kernel")
        self.tva, self.text = ipc.get_section(data, sections,
                                              "__TEXT_EXEC", "__text")
        if not self.text:
            self.tva, self.text = ipc.get_section(data, sections,
                                                  "__TEXT", "__text")
        self.starts = sorted(ipc.funcstarts.decode(data, "com.apple.kernel")[2])
        self.md = ipc.capstone.Cs(ipc.capstone.CS_ARCH_ARM64,
                                  ipc.capstone.CS_MODE_LITTLE_ENDIAN)
        self.fp_fns, self.consumers, self._by_addr = [], [], {}
        for i, f in enumerate(self.starts):
            nxt = (self.starts[i + 1] if i + 1 < len(self.starts)
                   else self.tva + len(self.text))
            insns = list(ipc.disasm_all(self.md, self.text[f - self.tva:nxt - self.tva], f))
            if len(insns) >= 8:
                self._by_addr[f] = insns
            a = ipc.analyze(insns) if len(insns) >= 8 else None
            if a is None:
                continue
            _fp, _scales, deref = a
            self.fp_fns.append(f)
            if deref:
                self.consumers.append(f)
        self.fp_fns.sort()
        self.consumers.sort()

    def insns(self, addr):
        return self._by_addr[addr]


_scan = None


def scan():
    global _scan
    if _scan is None:
        if not KERNEL.exists():
            raise unittest.SkipTest(f"missing {KERNEL}")
        _scan = _KernelScan()
    return _scan


class Stride16PredicateTests(unittest.TestCase):
    """All three scale-by-16 encodings are equivalent and must be accepted.

    Instruction words are taken from the real kernel so the decoded mnemonic
    and operand string are authentic rather than hand-assembled.
    """

    def _encodings(self, addr):
        found = {}
        for ins in scan().insns(addr):
            s = ipc.stride16(ins)
            if s:
                found[s[1]] = ins
        return found

    def test_site1_read_uses_ubfiz(self):
        self.assertIn("ubfiz", self._encodings(SITE1_READ))

    def test_site3_uses_add_uxtw(self):
        self.assertIn("add-uxtw", self._encodings(SITE3))

    def test_site2_uses_add_lsl(self):
        self.assertIn("add-lsl", self._encodings(SITE2))

    def test_non_scale16_add_rejected(self):
        # UBFM with lsb=0 is not a stride-16 index scale.
        md = scan().md
        # mov x0, x0 -> definitely not a stride-16 add/ubfiz
        for ins in md.disasm(bytes.fromhex("e00300aa"), 0x1000):
            self.assertIsNone(ipc.stride16(ins))


class FingerprintTests(unittest.TestCase):
    """The fingerprint is the writeback table-pointer load, not a bare movk."""

    def test_site2_reports_writeback_load(self):
        self.assertEqual(ipc.rt_fingerprint(scan().insns(SITE2)), SITE2_RT_LOAD)

    def test_writeback_load_is_required(self):
        # Drop the `ldr xN,[xM,#0x68]!` from an otherwise complete function:
        # the movk #0xb9dc + autda remain, but the fingerprint must go away.
        insns = [i for i in scan().insns(SITE2) if "#0x68]!" not in i.op_str]
        self.assertIsNone(ipc.rt_fingerprint(insns))

    def test_kalloc_zone_helper_has_no_fingerprint(self):
        insns = scan().insns(KALLOC_HELPER)
        self.assertIsNotNone(insns)
        self.assertIsNone(ipc.rt_fingerprint(insns))


class KernelEnumerationTests(unittest.TestCase):
    """End-to-end scan of the bootable 24A446 kernel pins the consumer set."""

    def test_ten_request_table_functions(self):
        self.assertEqual(len(scan().fp_fns), EXPECTED_FN_COUNT)

    def test_six_index_consumers(self):
        # Site-1 read (0xa214fe4), Site-2 (0xa21475c), the free-list walk
        # (0xa21482c), Site-3 (0xa214eac), Site-4 (0xa215050) and the grow path
        # (0xa21493c).  The walk at 0xa21482c is included because its scaled
        # address is consumed via the tag/bound use even though the relink
        # leaves it without a direct in-window dereference.
        self.assertEqual(scan().consumers, EXPECTED_CONSUMERS)

    def test_kalloc_zone_helper_is_not_a_consumer(self):
        # First widened-predicate draft false-positived here (loop-bounded
        # index in a kalloc-zone helper that merely mentions movk #0xb9dc).
        self.assertNotIn(KALLOC_HELPER, scan().consumers)
        self.assertNotIn(KALLOC_HELPER, scan().fp_fns)

    def test_walk_teardown_functions_touch_table_but_do_not_index(self):
        for addr in (WALK1, WALK2):
            self.assertIn(addr, scan().fp_fns)
            self.assertNotIn(addr, scan().consumers)


if __name__ == "__main__":
    unittest.main()
