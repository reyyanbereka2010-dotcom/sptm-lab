#!/usr/bin/env python3
"""Regression tests for lab/kc_offsets.py.

Validates the LC_FILESET_ENTRY handling fix (constant was 0x1B, correct
value is 0x80000035) and the fileset_entry_command field offsets:
  cmd @+0, cmdsize @+4, vmaddr @+8, fileoff @+16, entry_id @+24.

Run:  python3 lab/test_kc_offsets.py
"""
import importlib.util
import os
import struct
import sys
import tempfile
import unittest

PATH = os.path.join(os.path.dirname(__file__), "kc_offsets.py")
spec = importlib.util.spec_from_file_location("kc_offsets", PATH)
ko = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ko)


def build_macho(load_commands):
    """Assemble a Mach-O header (little endian, 64-bit) + raw LC bytes."""
    return struct.pack("<IIIIIIII",
                       0xFEEDFACF, 0x01000000, 0, 0,
                       len(load_commands),
                       sum(len(lc) for lc in load_commands),
                       0, 0) + b"".join(load_commands)


class ParseTests(unittest.TestCase):
    def test_fileset_entry_constant(self):
        """LC_FILESET_ENTRY must be 0x80000035, not 0x1B."""
        self.assertEqual(ko.LC_FILESET_ENTRY, 0x80000035)

    def test_fileset_entry_fields(self):
        """vmaddr@+8, fileoff@+16, entry_id@+24; fileoff used as sub-Mach-O offset."""
        name = b"com.apple.kernel\x00"
        lc = struct.pack("<IIQQII", ko.LC_FILESET_ENTRY, 32 + len(name),
                         0xAA000000, 0x1000, 32, 0) + name
        data = build_macho([lc])
        _segs, _syms, fileset = ko.parse_macho(data, 0)
        self.assertEqual(len(fileset), 1)
        self.assertEqual(fileset[0][0], "com.apple.kernel")
        self.assertEqual(fileset[0][1], 0x1000)

    def test_unterminated_entry_name_skipped(self):
        name = b"com.apple.kernel"  # no NUL inside the command
        lc = struct.pack("<IIQQII", ko.LC_FILESET_ENTRY, 32 + len(name),
                         0xAA000000, 0x1000, 32, 0) + name
        data = build_macho([lc])
        _segs, _syms, fileset = ko.parse_macho(data, 0)
        self.assertEqual(fileset, [])

    def test_bad_cmdsize_rejected(self):
        lc = struct.pack("<IIQQII", ko.LC_FILESET_ENTRY, 4, 0, 0, 8, 0)
        with self.assertRaises(ValueError):
            ko.parse_macho(build_macho([lc]), 0)

    def test_ncmds_out_of_range_rejected(self):
        header = struct.pack("<IIIIIIII",
                             0xFEEDFACF, 0x01000000, 0, 0, 0x38,
                             0xFFFFFFF, 0, 0)
        with self.assertRaises(ValueError):
            ko.parse_macho(header, 0)

    def test_magic_required(self):
        with self.assertRaises(ValueError):
            ko.parse_macho(b"\x00" * 64, 0)

    def test_ldr_x0_imm_decode(self):
        # ldr x0, [x0, #0x160]  (unsigned offset, 64-bit)
        insn = 0xF9400000 | (0x160 // 8 << 10)
        self.assertEqual(ko.scan_ldr_x0_imm(struct.pack("<I", insn)), 0x160)


if __name__ == "__main__":
    unittest.main(verbosity=2)
