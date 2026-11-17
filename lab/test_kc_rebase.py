#!/usr/bin/env python3
"""Regression tests for kc_rebase.py — the chained-fixup decoder.

Pins the corrected constants and validates decode() against known fixup words
from the 24A446 kernelcache.
"""
import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kc_rebase import decode, find_kc_base, walk_fixups, KC_PATH, \
    IODART_FAMILY_TEXT_EXEC, MOD_INIT, METACLASS_VTABLE, CONST_OFF, CONST_VM

KC = Path(KC_PATH)
HAVE_KC = KC.exists()


class DecodeBitfieldTests(unittest.TestCase):
    """Verify decode() against the dyld_chained_ptr_64_kernel_cache_rebase layout."""

    def test_zero(self):
        t, cl, d, ad, k, n, a = decode(0)
        self.assertEqual((t, cl, d, ad, k, n, a), (0, 0, 0, 0, 0, 0, 0))

    def test_all_ones(self):
        t, cl, d, ad, k, n, a = decode(0xFFFFFFFFFFFFFFFF)
        self.assertEqual(t, 0x3FFFFFFF)
        self.assertEqual(cl, 3)
        self.assertEqual(d, 0xFFFF)
        self.assertEqual(ad, 1)
        self.assertEqual(k, 3)
        self.assertEqual(n, 0xFFF)
        self.assertEqual(a, 1)

    def test_target_30bit_mask(self):
        """Bits 30-31 (cacheLevel) must not leak into the target field."""
        word = 0xC0000000  # bits 30-31 set, target should be 0
        t, cl, *_ = decode(word)
        self.assertEqual(t, 0)
        self.assertEqual(cl, 3)

    def test_known_fixup_word(self):
        """A real fixup word from IODARTFamily __mod_init_func."""
        word = 0x00100000028F43AC
        t, cl, d, ad, k, n, a = decode(word)
        self.assertEqual(t, 0x028F43AC)
        self.assertEqual(cl, 0)
        self.assertEqual(n, 2)
        self.assertEqual(a, 0)


class ConstantCorrectnessTests(unittest.TestCase):
    """Pin the corrected constants so a regression is caught immediately."""

    def test_mod_init_offset(self):
        self.assertEqual(MOD_INIT, (0xFDD5B0, 0x38))

    def test_text_exec_range(self):
        self.assertEqual(IODART_FAMILY_TEXT_EXEC, (0xFFFFFFF0098F50A0, 0x13FA8))

    def test_metaclass_vtable(self):
        self.assertEqual(METACLASS_VTABLE, 0xFFFFFFF007FE29A8)

    def test_const_section(self):
        self.assertEqual(CONST_OFF, 0xFDD620)
        self.assertEqual(CONST_VM, 0xFFFFFFF007FE1620)


@unittest.skipUnless(HAVE_KC, "kernelcache not on disk")
class KernelcacheValidationTests(unittest.TestCase):
    """Validate decode() against the real 24A446 kernelcache."""

    @classmethod
    def setUpClass(cls):
        cls.data = open(KC_PATH, "rb").read()
        cls.kc_base = find_kc_base(cls.data)
        cls.locations, cls.n_entries = walk_fixups(cls.data)

    def test_kc_base(self):
        self.assertEqual(self.kc_base, 0xFFFFFFF007004000)

    def test_mod_init_all_in_chain(self):
        off, sz = MOD_INIT
        for i in range(0, sz, 8):
            fo = off + i
            self.assertIn(fo, self.locations, f"entry [{i//8}] not in fixup chain")

    def test_mod_init_all_in_text_exec(self):
        lo, sz = IODART_FAMILY_TEXT_EXEC
        hi = lo + sz
        off, msz = MOD_INIT
        for i in range(0, msz, 8):
            raw = struct.unpack_from("<Q", self.data, off + i)[0]
            t, cl, *_ = decode(raw)
            vm = self.kc_base + t
            self.assertTrue(lo <= vm < hi,
                            f"entry [{i//8}] vm={vm:#x} outside [{lo:#x}, {hi:#x})")

    def test_no_nonzero_cachelevel_in_mod_init(self):
        off, sz = MOD_INIT
        for i in range(0, sz, 8):
            raw = struct.unpack_from("<Q", self.data, off + i)[0]
            _, cl, *_ = decode(raw)
            self.assertEqual(cl, 0, f"entry [{i//8}] has cacheLevel={cl}")


if __name__ == "__main__":
    unittest.main()
