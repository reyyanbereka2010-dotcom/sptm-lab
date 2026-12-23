#!/usr/bin/env python3
"""Host-side tests for lab/krw_repeat.py — statistics, grading, and parsing.

These run without a device: they pin the math the device also implements
(JBApp/KRWRepeat.swift) and the verdict gates in `kern rw/krw_pin.json`.

  python3 -m unittest lab.test_krw_repeat -v
"""
import json
import os
import unittest

from lab import krw_repeat as K

KERNEL = 0xFFFF_FFF0_1234_5678


def words(*values):
    return list(values)


class AnalyzeTests(unittest.TestCase):
    def test_stable_pair_is_found(self):
        samples = [[0] * 128 for _ in range(3)]
        for s in samples:
            s[0x100 // 8] = KERNEL
        out = K.analyze(samples)
        self.assertEqual(len(out["stable"]), 1)
        self.assertEqual(out["stable"][0], {"off": 0x100, "val": KERNEL})
        self.assertAlmostEqual(out["jaccard_min"], 1.0)

    def test_drifting_value_is_not_stable(self):
        samples = []
        for i in range(3):
            s = [0] * 128
            s[0x100 // 8] = KERNEL + i
            samples.append(s)
        out = K.analyze(samples)
        self.assertEqual(out["stable"], [])
        self.assertEqual(out["unique_kernel_offsets"], 1)
        self.assertEqual(out["kernel_words"], 3)

    def test_moving_offset_is_not_stable(self):
        samples = []
        for i in range(3):
            s = [0] * 128
            s[(0x40 * (i + 1)) // 8] = 0xFFFF_FFE0_DEAD_BEEF
            samples.append(s)
        out = K.analyze(samples)
        self.assertEqual(out["stable"], [])
        self.assertLess(out["jaccard_min"], 0.5)

    def test_no_kernel_words(self):
        out = K.analyze([[1, 2, 3]])
        self.assertEqual(out["kernel_words"], 0)
        self.assertEqual(out["stable"], [])

    def test_empty_input(self):
        out = K.analyze([])
        self.assertEqual(out["samples"], 0)

    def test_sub_threshold_value_is_not_kernel(self):
        out = K.analyze([[0x0000_00FF_FFFF_FFFF]])
        self.assertEqual(out["kernel_words"], 0)

    def test_sentinel_is_not_a_pointer(self):
        out = K.analyze([[K.SENTINEL, 0xFFFF_FFF0_0700_4000]])
        self.assertEqual(out["kernel_words"], 2)
        self.assertEqual(out["sentinel_words"], 1)
        self.assertEqual(out["pointer_like"], 1)

    def test_heap_pointer_is_pointer_like(self):
        out = K.analyze([[0xFFFF_FFE0_DEAD_BEEF]])
        self.assertEqual(out["pointer_like"], 1)
        self.assertEqual(out["sentinel_words"], 0)

    def test_sign_extended_data_is_not_a_pointer(self):
        # Observed in the 2026-11-27 samples: top word 0xffffffff is data, not
        # a kernel address.
        out = K.analyze([[0xFFFF_FFFF_91C4_3290, 0xFFFF_FFFF_FFFF_FBFD]])
        self.assertEqual(out["kernel_words"], 2)
        self.assertEqual(out["pointer_like"], 0)
        self.assertEqual(out["high_fill"], 2)

    def test_bytes_are_little_endian(self):
        raw = KERNEL.to_bytes(8, "little") + (0).to_bytes(8, "little")
        w = K.words_from_bytes(raw)
        self.assertEqual(w[0], KERNEL)
        self.assertEqual(len(w), 2)

    def test_unaligned_tail_is_dropped(self):
        self.assertEqual(len(K.words_from_bytes(b"\x01" * 11)), 1)


class JaccardTests(unittest.TestCase):
    def test_identical_sets(self):
        a = {(0, KERNEL)}
        self.assertEqual(K.jaccard(a, a), 1.0)

    def test_disjoint_sets(self):
        self.assertEqual(K.jaccard({(0, KERNEL)}, {(8, KERNEL)}), 0.0)

    def test_both_empty(self):
        self.assertEqual(K.jaccard(set(), set()), 1.0)


class GradeTests(unittest.TestCase):
    PIN = {
        "gates": {
            "promote_to_kread_requires": ["address_select_backend"],
            "repeatable_requires": {"stable_count_min": 1,
                                    "cross_run_matches_min": 1},
        }
    }

    def test_no_stable_offset(self):
        verdict, extra = K.grade({"stable": []}, self.PIN)
        self.assertEqual(verdict, "NO_STABLE_OFFSET")
        self.assertEqual(extra["kread"], "NONE")

    def test_stable_without_history_is_unstable(self):
        rep = {"stable": [{"off": 0x100, "val": KERNEL}]}
        verdict, _ = K.grade(rep, self.PIN, previous_record=None)
        self.assertEqual(verdict, "UNSTABLE_BOUNDED_READ")

    def test_stable_across_runs(self):
        rep = {"stable": [{"off": 0x100, "val": KERNEL}]}
        verdict, extra = K.grade(rep, self.PIN,
                                 previous_record={"stable": rep["stable"]})
        self.assertEqual(verdict, "REPEATABLE_BOUNDED_READ")
        self.assertEqual(extra["cross_run"], 1)

    def test_value_change_breaks_cross_run(self):
        rep = {"stable": [{"off": 0x100, "val": KERNEL}]}
        prev = {"stable": [{"off": 0x100, "val": KERNEL + 8}]}
        verdict, _ = K.grade(rep, self.PIN, previous_record=prev)
        self.assertEqual(verdict, "UNSTABLE_BOUNDED_READ")

    def test_never_promotes_to_kread(self):
        rep = {"stable": [{"off": 0x100, "val": KERNEL}]}
        for prev in (None, {"stable": rep["stable"]}):
            _, extra = K.grade(rep, self.PIN, previous_record=prev)
            self.assertEqual(extra["kread"], "NONE")


class ParseTests(unittest.TestCase):
    def test_parse_krw_json(self):
        text = ("krw repeat — x\n"
                'KRW_JSON {"schema":1,"build":"24A446","samples":4,'
                '"stable_count":0,"verdict":"NO_STABLE_OFFSET"}\n')
        rep = K.parse_krw_json(text)
        self.assertEqual(rep["build"], "24A446")
        self.assertEqual(rep["samples"], 4)

    def test_parse_ignores_banner(self):
        text = ("[spby] /bin/sh unavailable (posix_spawn EPERM)\n"
                "no json here\n")
        self.assertIsNone(K.parse_krw_json(text))

    def test_parse_kv_gate(self):
        text = "krw gate: build=24A446 pinned=24A446 MATCH\n"
        self.assertIn("MATCH", K.parse_kv(text, "krw gate:"))

    def test_strip_banner(self):
        text = "[spby] banner\nkrw status\n"
        self.assertEqual(K.strip_banner(text), "krw status")

    @unittest.skipUnless(
        os.path.isfile(os.path.join(os.path.dirname(os.path.dirname(__file__)), "kern rw", "krw_pin.json")),
        "kern rw/krw_pin.json not present on this branch",
    )
    def test_pin_config_is_complete(self):
        pin = K.load_pin()
        self.assertEqual(pin["build"], "24A446")
        self.assertEqual(pin["device"], "iPhone14,6")
        addrs = [b for b in pin["backends"] if b["capability"] == "address_select"]
        self.assertEqual(len(addrs), 1)
        self.assertFalse(addrs[0]["available"])


    def test_empty_capture_is_refused(self):
        """A zero-word capture must refuse, not grade as a negative."""
        self.assertIsNotNone(K.capture_problem([[], [], []]))
        self.assertIn("did not decompress", K.capture_problem([[], []]))
        self.assertIsNone(K.capture_problem([[1, 2], [3]]))


if __name__ == "__main__":
    unittest.main()
