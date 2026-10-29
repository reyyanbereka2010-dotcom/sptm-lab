#!/usr/bin/env python3
"""Regression tests for the lab's byte parsers (2026-10-28 bug sweep).

Every test here pins a REAL defect reproduced against the artifacts on disk,
not a hypothetical:

  1. `parse_devicetree.parse_node` labelled each child with its **parent's**
     `name` property, so every child of a node reported the same `__path` and
     each path described the level above the node it named. A follow-on bug:
     `decode_value` maps exactly-4-byte and exactly-8-byte values to integers,
     so a genuine node name of that width ("i2c0", "uart") decoded to a dict.
  2. `macho_metadata.analyze` appended **section** records into the `segments`
     array — 8 real segments plus 14 sections in one 22-entry list for each
     SPTM image — although the module docstring promises them separately.
  3. `lzfse_decompress.main` accepted any file carrying the `bvx2` magic
     anywhere in its first 16 bytes, and rejected the 24A446 container
     (`lab/kc/kernel-24A446.bvx2`, magic at offset 55) with a message that
     never named the required `im4p_extract.py` step.
  4. `im4p_extract.read_tlv` indexed the buffer unchecked, so a truncated
     container raised IndexError instead of a clean error.
  5. `dapf_dump.decode_blob` documented a 32-byte reserved field for a struct
     that reserves 28 bytes (SLICE is 8+8+4+28+4 = 52).

Run from the repository root:

    python3 -m unittest lab.test_parser_robustness -v

The two subprocess tests exercise the CLIs as an operator would; everything
else is imported directly. Stdlib only.
"""

import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))

from lab import dapf_dump, macho_metadata, parse_devicetree  # noqa: E402


# ---------------------------------------------------------------------------
# DeviceTree: a synthetic blob with distinct child names
# ---------------------------------------------------------------------------

def dt_prop(name, value):
    """Serialize one DT property: char name[32], u32 length, value (4-padded)."""
    pad = (4 - (len(value) % 4)) % 4
    return (name.encode().ljust(parse_devicetree.PROP_NAME_LEN, b"\x00")
            + struct.pack("<I", len(value)) + value + b"\x00" * pad)


def dt_node(props, children):
    out = struct.pack("<II", len(props), len(children))
    for prop in props:
        out += prop
    for child in children:
        out += child
    return out


class TestDeviceTreePaths(unittest.TestCase):
    """A node's `__path` must come from its own `name`, at every depth."""

    def _blob(self):
        # "cpu0" is deliberately 4 bytes: decode_value turns that into an
        # integer, and real DT node names ("i2c0", "uart") are that width.
        cpu0 = dt_node([dt_prop("name", b"cpu0")], [])
        cpus = dt_node([dt_prop("name", b"cpuset")], [cpu0])
        chosen = dt_node([dt_prop("name", b"chosen")], [])
        root = dt_node([dt_prop("name", b"device-tree")], [chosen, cpus])
        return root

    def test_paths_come_from_each_nodes_own_name(self):
        blob = self._blob()
        root, end = parse_devicetree.parse_node(blob, 0, "")
        self.assertEqual(end, len(blob), "parser must consume the whole blob")
        # The root's own `name` labels the root; children hang below it.
        self.assertEqual(root["__path"], "/device-tree")
        self.assertEqual([c["__path"] for c in root["children"]],
                         ["/device-tree/chosen", "/device-tree/cpuset"])
        cpus = root["children"][1]
        self.assertEqual([c["__path"] for c in cpus["children"]],
                         ["/device-tree/cpuset/cpu0"])

    def test_four_byte_node_name_is_not_decoded_as_an_integer(self):
        blob = self._blob()
        root, _ = parse_devicetree.parse_node(blob, 0, "")
        cpu0 = root["children"][1]["children"][0]
        # The raw bytes are the name; the decoded `props["name"]` is a dict
        # for a 4-byte value, which is exactly why the path cannot use it.
        self.assertIsInstance(cpu0["props"]["name"], dict)
        self.assertEqual(cpu0["__path"], "/device-tree/cpuset/cpu0")

    def test_sibling_paths_are_distinct(self):
        """The old code gave every sibling the same (parent-derived) path."""
        root, _ = parse_devicetree.parse_node(self._blob(), 0, "")
        paths = [c["__path"] for c in root["children"]]
        self.assertEqual(len(set(paths)), len(paths), paths)
        self.assertNotIn("/device-tree", paths)

    def test_nameless_node_falls_back_to_positional_name(self):
        child = dt_node([], [])
        blob = dt_node([dt_prop("name", b"device-tree")], [child])
        root, _ = parse_devicetree.parse_node(blob, 0, "")
        self.assertEqual(root["__path"], "/device-tree")
        self.assertEqual(root["children"][0]["__path"], "/device-tree/child0")


# ---------------------------------------------------------------------------
# Mach-O: segments and sections are recorded separately
# ---------------------------------------------------------------------------

SEC_64 = 80
SEG_64 = 72


def macho_section(sectname, addr, size, offset, segname=b"__TEXT"):
    out = sectname.encode().ljust(16, b"\x00")
    out += segname.ljust(16, b"\x00")
    out += struct.pack("<QQ", addr, size)
    out += struct.pack("<I", offset)          # offset
    out += struct.pack("<7I", 0, 0, 0, 0, 0, 0, 0)   # align..reserved3
    assert len(out) == SEC_64, len(out)
    return out


def macho_one_segment(nsects, sections):
    seg = struct.pack("<II", macho_metadata.LC_SEGMENT_64, SEG_64 + SEC_64 * nsects)
    seg += b"__TEXT".ljust(16, b"\x00")
    seg += struct.pack("<QQQQ", 0x100000000, 0x4000, 0, 0x4000)
    seg += struct.pack("<II", 5, 5)           # maxprot, initprot
    seg += struct.pack("<I", nsects)
    seg += struct.pack("<I", 0)               # flags
    assert len(seg) == SEG_64, len(seg)
    body = seg + b"".join(sections)
    header = struct.pack("<7I", macho_metadata.MAGIC_LE64, 0x0100000C,
                         0x80000002, 2, 1, len(seg) + SEC_64 * nsects, 0)
    header += b"\x00" * 4                     # reserved
    assert len(header) == 32, len(header)
    return header + body


class TestMachoMetadataShape(unittest.TestCase):
    def _analyze(self, data):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "synthetic.macho"
            path.write_bytes(data)
            return macho_metadata.analyze(str(path))

    def test_sections_do_not_land_in_the_segments_array(self):
        sections = [
            macho_section("__text", 0x100001000, 0x100, 0x1000),
            macho_section("__cstring", 0x100002000, 0x40, 0x2000),
        ]
        info = self._analyze(macho_one_segment(len(sections), sections))

        self.assertIn("sections", info, "analyze() must emit a sections list")
        self.assertEqual([s["name"] for s in info["segments"]], ["__TEXT"])
        self.assertEqual([s["name"] for s in info["sections"]],
                         ["__TEXT/__text", "__TEXT/__cstring"])

    def test_segment_records_carry_vm_range_and_protections(self):
        info = self._analyze(macho_one_segment(0, []))
        seg = info["segments"][0]
        self.assertEqual(seg["vmaddr"], 0x100000000)
        self.assertEqual(seg["vmsize"], 0x4000)
        self.assertEqual(seg["initprot"], 5)
        self.assertEqual(seg["maxprot"], 5)

    def test_section_records_carry_file_offset_not_vm_range(self):
        sections = [macho_section("__text", 0x100001000, 0x100, 0x1234)]
        info = self._analyze(macho_one_segment(1, sections))
        sec = info["sections"][0]
        self.assertEqual(sec["offset"], 0x1234)
        self.assertEqual(sec["addr"], 0x100001000)
        self.assertEqual(sec["size"], 0x100)
        self.assertNotIn("vmaddr", sec)


# ---------------------------------------------------------------------------
# DAPF: the 52-byte slice layout
# ---------------------------------------------------------------------------

class TestDapfBlobLayout(unittest.TestCase):
    def test_slice_struct_is_52_bytes(self):
        self.assertEqual(dapf_dump.SLICE.size, 52)
        self.assertEqual(dapf_dump.SLICE_SIZE, 52)

    def test_decode_reads_start_end_and_clears_reserved(self):
        entry = struct.pack("<QQI28sI", 0x20001c000, 0x20001ffff, 1,
                            b"\x00" * 28, 0x10300)
        decoded = dapf_dump.decode_blob(entry)
        self.assertTrue(decoded["ok"])
        self.assertEqual(decoded["n_slices"], 1)
        self.assertEqual(decoded["slices"], [(0x20001c000, 0x20001ffff)])
        self.assertEqual(decoded["flags"], [1])
        self.assertEqual(decoded["perms"], [0x10300])

    def test_non_zero_reserved_is_reported_not_hidden(self):
        entry = struct.pack("<QQI28sI", 0, 0, 1, b"\x01" + b"\x00" * 27, 0)
        self.assertFalse(dapf_dump.decode_blob(entry)["ok"])

    def test_length_must_be_a_multiple_of_the_slice_size(self):
        with self.assertRaises(ValueError):
            dapf_dump.decode_blob(b"\x00" * 51)


# ---------------------------------------------------------------------------
# CLI gates: IM4P extraction and the LZFSE magic check
# ---------------------------------------------------------------------------

def asn1(tag, value):
    if len(value) < 0x80:
        return bytes([tag, len(value)]) + value
    raw = len(value).to_bytes((len(value).bit_length() + 7) // 8, "big")
    return bytes([tag, 0x80 | len(raw)]) + raw + value


def im4p_container(payload):
    body = (asn1(0x16, b"IM4P") + asn1(0x16, b"krnl")
            + asn1(0x16, b"KernelManagement_test") + asn1(0x04, payload))
    return asn1(0x30, body)


class TestIm4pExtractCli(unittest.TestCase):
    def _run(self, data, name="in.bin"):
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / name
            dst = Path(td) / "out.blob"
            src.write_bytes(data)
            proc = subprocess.run(
                [sys.executable, str(HERE / "im4p_extract.py"),
                 str(src), str(dst)],
                capture_output=True, text=True)
            extracted = dst.read_bytes() if dst.exists() else None
            return proc, extracted

    def test_round_trip_extracts_the_octet_string(self):
        payload = bytes(range(256)) * 4
        proc, extracted = self._run(im4p_container(payload))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(extracted, payload)

    def test_truncated_container_fails_cleanly(self):
        good = im4p_container(b"payload" * 40)
        proc, _ = self._run(good[:len(good) // 2])
        self.assertNotEqual(proc.returncode, 0)
        combined = proc.stdout + proc.stderr
        self.assertIn("malformed IM4P container", combined)
        self.assertNotIn("Traceback", combined)

    def test_empty_input_fails_cleanly(self):
        proc, _ = self._run(b"")
        self.assertNotEqual(proc.returncode, 0)
        self.assertNotIn("Traceback", proc.stdout + proc.stderr)


class TestLzfseMagicGate(unittest.TestCase):
    def _run(self, data):
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "in.bin"
            dst = Path(td) / "out.bin"
            src.write_bytes(data)
            return subprocess.run(
                [sys.executable, str(HERE / "lzfse_decompress.py"),
                 str(src), str(dst)],
                capture_output=True, text=True)

    def test_container_with_magic_at_offset_55_names_the_missing_step(self):
        # Mirrors lab/kc/kernel-24A446.bvx2: ASN.1 header, `bvx2` at 55.
        data = bytearray(b"\x30\x84\x01\x43\xc3\xd4\x16\x04")
        data += b"\x00" * (55 - len(data))
        data += b"bvx2" + b"\x00" * 32
        self.assertEqual(bytes(data).find(b"bvx2"), 55)
        proc = self._run(bytes(data))
        self.assertNotEqual(proc.returncode, 0)
        combined = proc.stdout + proc.stderr
        self.assertIn("offset 55", combined)
        self.assertIn("im4p_extract.py", combined)

    def test_magic_at_offset_zero_but_invalid_stream_fails_cleanly(self):
        proc = self._run(b"bvx2" + b"\xaf" * 64)
        self.assertNotEqual(proc.returncode, 0)
        combined = proc.stdout + proc.stderr
        self.assertIn("decompression failed", combined)
        self.assertNotIn("Traceback", combined)

    def test_missing_magic_is_refused(self):
        proc = self._run(b"not a compressed stream at all")
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("not an LZFSE", proc.stdout + proc.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)