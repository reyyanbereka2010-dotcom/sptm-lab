#!/usr/bin/env python3
"""Synthetic oracle tests for the SSH helper's raw IOKit output scan.

These tests deliberately model the small classifier in SSHServer.swift rather
than pretending that a kernel-shaped value is a verified leak.  The fixture
matrix records both detections and known blind spots (partial, unaligned, and
encoded values) so scanner coverage is not overstated.
"""

import struct
import unittest


def is_kptr(value: int) -> bool:
    return (
        value & 0xFFFF_0000_0000_0000 == 0xFFFF_0000_0000_0000
        and value != 0xFFFF_FFFF_FFFF_FFFF
    )


def scan_scalars(values, returned_count):
    return [i for i, value in enumerate(values[:returned_count]) if is_kptr(value)]


def scan_struct(data: bytes, returned_size: int):
    data = data[: max(0, min(returned_size, len(data)))]
    return [
        off
        for off in range(0, max(0, len(data) - 7), 8)
        if is_kptr(int.from_bytes(data[off : off + 8], "little"))
    ]


class FuzzscanFixtureTests(unittest.TestCase):
    RAW = 0xFFFF_FFF0_1234_5678

    def test_scalar_raw_pointer(self):
        self.assertEqual(scan_scalars([0, self.RAW, 1], 3), [1])

    def test_lower_canonical_kernel_shaped_pointer(self):
        self.assertEqual(scan_scalars([0xFFFF_0000_0000_1234], 1), [0])

    def test_struct_raw_pointers_and_sentinel_exclusion(self):
        data = struct.pack("<QQQ", self.RAW, 0xFFFF_FFFF_FFFF_FFFF, 0)
        self.assertEqual(scan_struct(data, len(data)), [0])

    def test_non_pointer_values(self):
        values = [0, 1, 0x0000_7FFF_FFFF_F000, 0xFFFE_FFFF_FFFF_FFFF]
        self.assertEqual(scan_scalars(values, len(values)), [])

    def test_partial_pointer_is_not_claimed(self):
        # A four-byte low half is insufficient evidence and must not be
        # promoted to a kernel pointer.
        self.assertEqual(scan_struct(struct.pack("<I", self.RAW & 0xFFFF_FFFF), 4), [])

    def test_unaligned_pointer_is_explicit_known_blind_spot(self):
        # Production scan is qword-aligned by design; retain this as a fixture
        # documenting the limitation instead of silently calling it covered.
        data = b"\x00" * 7 + struct.pack("<Q", self.RAW) + b"\x00"
        self.assertEqual(scan_struct(data, len(data)), [])

    def test_encoded_pointer_is_explicit_known_blind_spot(self):
        # PAC/XOR/slot encodings require a scheme-specific decoder. Raw scan
        # must not guess one and manufacture a candidate.
        encoded = self.RAW ^ 0xA5A5_A5A5_A5A5_A5A5
        self.assertFalse(is_kptr(encoded))
        self.assertEqual(scan_scalars([encoded], 1), [])

    def test_reported_output_count_bounds_scan(self):
        data = struct.pack("<QQ", 0, self.RAW)
        self.assertEqual(scan_struct(data, 8), [])
        self.assertEqual(scan_struct(data, 16), [8])


if __name__ == "__main__":
    unittest.main()
