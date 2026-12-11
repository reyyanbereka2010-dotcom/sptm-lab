#!/usr/bin/env python3
"""
[INPUT]: depends on the pure target-selection and alignment helpers from
         lab/kc/kext_semdiff.py.
[OUTPUT]: verifies address/range parsing, function selection, and the bounded
          targeted diff path without opening a device or modifying an image.
[POS]: host-only regression coverage for the mmap-backed kext semantic diff.
"""
import struct
import sys
import unittest
from pathlib import Path


REPO = Path(__file__).resolve().parents[1]
KC = REPO / "lab" / "kc"
for path in (str(KC), str(REPO / "lab")):
    if path not in sys.path:
        sys.path.insert(0, path)

import kext_semdiff as K  # noqa: E402


class FakeView:
    def __init__(self, data, va, spans):
        self.data = data
        self.va = va
        self.spans = spans

    def body(self, index):
        start, end = self.spans[index]
        return self.data[start:end]

    def function_va(self, index):
        return self.va + self.spans[index][0]


def _insn(*words):
    return b"".join(struct.pack("<I", word) for word in words)


class TargetedSemanticDiffTests(unittest.TestCase):
    def test_target_options_parse_repeatable_addresses_and_ranges(self):
        self.assertEqual(
            K._parse_target_options(
                ["old", "new", "k", "--address", "0x1004",
                 "--range=0x2000:0x2100", "--compact"]),
            ([0x1004], [(0x2000, 0x2100)], True, True))

    def test_selection_matches_body_and_half_open_overlap(self):
        view = FakeView(b"\0" * 20, 0x1000, [(0, 4), (4, 12), (12, 20)])
        self.assertEqual(K._selected_indices(view, [0x1006], []), {1})
        self.assertEqual(
            K._selected_indices(view, [], [(0x100b, 0x100d)]), {1, 2})

    def test_targeted_rows_keep_only_selected_changed_function(self):
        mov1 = 0x52800020
        mov2 = 0x52800040
        ret = 0xD65F03C0
        nop = 0xD503201F
        old = FakeView(
            _insn(mov1, ret, mov2, ret), 0x1000, [(0, 8), (8, 16)])
        new = FakeView(
            _insn(mov1, nop, ret, mov2, ret), 0x1000, [(0, 12), (12, 20)])
        old_selected = K._selected_indices(old, [0x1004], [])
        new_selected = K._selected_indices(new, [0x1004], [])
        rows = list(K._targeted_rows(old, new, old_selected, new_selected))
        self.assertEqual(K._row_counts(rows), {"pair": 1, "del": 0, "ins": 0})
        self.assertEqual((rows[0][0], rows[0][1], rows[0][2]), ("pair", 0, 0))


if __name__ == "__main__":
    unittest.main()
