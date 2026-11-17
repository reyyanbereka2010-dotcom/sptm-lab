#!/usr/bin/env python3
"""Regression tests for lab/sptm_strings.py (zerofill + OOB)."""
from __future__ import annotations

import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = Path(__file__).resolve().parent / "sptm_strings.py"

# Minimal Mach-O 64 with one __DATA,__bss zerofill section and one
# __TEXT,__cstring file-backed section containing a C string.
MH_MAGIC_64 = 0xFEEDFACF
CPU_TYPE_ARM64 = 0x0100000C
MH_EXECUTE = 0x2
LC_SEGMENT_64 = 0x19
S_ZEROFILL = 0x1


def _build_synthetic() -> bytes:
    cstring = b"hello-sptm\x00"
    # Layout: header(32) + one LC_SEGMENT_64 with 2 sections + cstring payload.
    nsects = 2
    seg_cmdsize = 72 + nsects * 80
    # file offset of cstring payload: after header + load command
    payload_off = 32 + seg_cmdsize

    header = struct.pack(
        "<IIIIIIII",
        MH_MAGIC_64,
        CPU_TYPE_ARM64,
        0,  # cpusubtype
        MH_EXECUTE,
        1,  # ncmds
        seg_cmdsize,  # sizeofcmds
        0,  # flags
        0,  # reserved
    )

    # segment __DATA covering both sections' VM ranges for simplicity
    # cstring VA 0x1000, bss VA 0x2000 size 0x1000
    seg = bytearray(72)
    struct.pack_into("<II", seg, 0, LC_SEGMENT_64, seg_cmdsize)
    seg[8:8 + 6] = b"__DATA"
    struct.pack_into("<QQQQ", seg, 24, 0x1000, 0x2000, payload_off, len(cstring))
    struct.pack_into("<II", seg, 56, 0x7, 0x7)  # maxprot/initprot
    struct.pack_into("<II", seg, 64, nsects, 0)

    def section(sect: bytes, segname: bytes, addr: int, size: int,
                offset: int, flags: int) -> bytes:
        s = bytearray(80)
        s[0:len(sect)] = sect
        s[16:16 + len(segname)] = segname
        struct.pack_into("<QQ", s, 32, addr, size)
        struct.pack_into("<IIII", s, 48, offset, 0, 0, 0)  # offset,align,reloff,nreloc
        struct.pack_into("<I", s, 64, flags)
        return bytes(s)

    cstr_sec = section(b"__cstring", b"__DATA", 0x1000, len(cstring),
                       payload_off, 0)
    bss_sec = section(b"__bss", b"__DATA", 0x2000, 0x1000, 0, S_ZEROFILL)
    return bytes(header) + bytes(seg) + cstr_sec + bss_sec + cstring


class TestSptmStrings(unittest.TestCase):
    def _run(self, image: Path, *vmas: str) -> str:
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), str(image), *vmas],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return proc.stdout

    def test_zerofill_not_decoded_as_header(self):
        raw = _build_synthetic()
        with tempfile.NamedTemporaryFile(suffix=".bin", delete=False) as tmp:
            tmp.write(raw)
            path = Path(tmp.name)
        try:
            out = self._run(path, "0x2000")
            self.assertIn("zerofill (no file bytes)", out)
            # Must not print Mach-O header bytes as a string.
            self.assertNotIn("feedfacf", out.lower())
            self.assertNotIn("\\x", out)
        finally:
            path.unlink(missing_ok=True)

    def test_out_of_section_reported(self):
        raw = _build_synthetic()
        with tempfile.NamedTemporaryFile(suffix=".bin", delete=False) as tmp:
            tmp.write(raw)
            path = Path(tmp.name)
        try:
            out = self._run(path, "0xdeadbeef")
            self.assertIn("not in any section", out)
            # File-backed string still works.
            out2 = self._run(path, "0x1000")
            self.assertIn("hello-sptm", out2)
        finally:
            path.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
