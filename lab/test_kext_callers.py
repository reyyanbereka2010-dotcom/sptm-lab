#!/usr/bin/env python3
"""Host-only regression tests for lab/kext_callers.py.

[INPUT]: uses a synthetic fileset section map and encoded arm64e pointer words.
[OUTPUT]: proves stub bytes do not become table references and that a pointer
          slot is reported with the VA from its own section.
[POS]: focused validation for the host-side app-reachability evidence path.

Run from the repository root:

    python3 -m unittest lab.test_kext_callers -v
"""

import importlib.util
import struct
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / "lab" / "kext_callers.py"
SPEC = importlib.util.spec_from_file_location("kext_callers_under_test", PATH)
KEXT_CALLERS = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(KEXT_CALLERS)


class PointerReferenceTests(unittest.TestCase):
    """Only mapped data sections can create an indirect/table edge."""

    def test_stub_words_are_not_reported_as_table_references(self):
        data = bytearray(0x140)
        base = 0x1000
        target = 0x1010
        encoded = (0x80110000 << 32) | (target - base)
        struct.pack_into("<Q", data, 0x100, encoded)
        struct.pack_into("<Q", data, 0x120, encoded)

        regions = [
            (0x00, 0x40, 0x1000, "com.apple.test", "__text"),
            (0x100, 0x108, 0x3000, "com.apple.test", "__const"),
            (0x120, 0x128, 0x3200, "com.apple.test", "__auth_stubs"),
        ]

        refs = KEXT_CALLERS.pointer_refs(data, regions, target, base)

        self.assertEqual(
            refs,
            [(0x100, 0x3000, "com.apple.test", "__const", 0x80110000)],
        )
        self.assertEqual(KEXT_CALLERS.va_of(regions, 0x100),
                         (0x3000, "com.apple.test", "__const"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
