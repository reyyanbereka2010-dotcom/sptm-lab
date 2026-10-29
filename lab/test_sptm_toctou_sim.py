#!/usr/bin/env python3
"""Unit tests for lab/sptm_toctou_sim.py.

Stdlib-only (unittest). Run from the repo root:

    python3 -m unittest lab.test_sptm_toctou_sim -v

Covers the schema v2 extensions (BYPASS_DESIGN §10 step 7): the explicit
protect->access delay (δ) parameter and the canary/PTE/fault verdict
classes shared with the hardware campaign.
"""

import unittest

from lab.sptm_toctou_sim import (
    ALL_VERDICTS,
    SCHEMA_VERSION,
    Samples,
    draw_samples,
    evaluate_fixed_reference,
    evaluate_vulnerable,
    run_experiment,
)


class TestSchema(unittest.TestCase):
    def test_schema_version_bumped(self):
        """v2 adds verdicts and the delta parameter."""
        self.assertEqual(SCHEMA_VERSION, 2)

    def test_verdict_classes_exist(self):
        self.assertIn("canary", ALL_VERDICTS)
        self.assertIn("pte", ALL_VERDICTS)
        self.assertIn("fault", ALL_VERDICTS)


class TestDrawSamples(unittest.TestCase):
    def test_delta_none_uses_uniform_access(self):
        rng = __import__("random").Random(1)
        s = draw_samples(rng)
        self.assertTrue(0.0 <= s.access < 1.0)

    def test_delta_pins_access_after_protect(self):
        import random
        for delta in (0.0, 0.05, 0.2):
            rng = random.Random(42)
            s = draw_samples(rng, delta=delta)
            protect = s.request + s.pre_protect_delay
            self.assertAlmostEqual(s.access, protect + delta, places=9)

    def test_dapf_pass_rate_zero_and_one(self):
        import random
        rng = random.Random(7)
        s = draw_samples(rng, dapf_pass_rate=0.0)
        self.assertFalse(s.dapf_pass)
        rng = random.Random(7)
        s = draw_samples(rng, dapf_pass_rate=1.0)
        self.assertTrue(s.dapf_pass)


class TestVulnerableVerdicts(unittest.TestCase):
    def test_pre_protect_access_is_canary(self):
        s = Samples(request=0.5, access=0.1, pre_protect_delay=0.01,
                    drain_gap=0.2, dapf_pass=True)
        t = evaluate_vulnerable(s)
        self.assertEqual(t.verdict, "canary")
        self.assertFalse(t.violation)
        self.assertTrue(t.canary_observed)

    def test_in_window_access_is_pte(self):
        s = Samples(request=0.5, access=0.55, pre_protect_delay=0.01,
                    drain_gap=0.2, dapf_pass=True)
        t = evaluate_vulnerable(s)
        self.assertEqual(t.verdict, "pte")
        self.assertTrue(t.violation)
        self.assertFalse(t.canary_observed)

    def test_in_window_access_dapf_blocked_is_fault(self):
        s = Samples(request=0.5, access=0.55, pre_protect_delay=0.01,
                    drain_gap=0.2, dapf_pass=False)
        t = evaluate_vulnerable(s)
        self.assertEqual(t.verdict, "fault")
        self.assertFalse(t.violation)

    def test_post_drain_access_is_fault(self):
        s = Samples(request=0.5, access=0.9, pre_protect_delay=0.01,
                    drain_gap=0.2, dapf_pass=True)
        t = evaluate_vulnerable(s)
        self.assertEqual(t.verdict, "fault")
        self.assertFalse(t.violation)


class TestReferenceModel(unittest.TestCase):
    def test_reference_never_violates_and_returns_canary(self):
        for access in (0.0, 0.2, 0.55, 0.9, 1.0):
            s = Samples(request=0.5, access=access, pre_protect_delay=0.01,
                        drain_gap=0.2, dapf_pass=True)
            t = evaluate_fixed_reference(s)
            self.assertFalse(t.violation)
            self.assertEqual(t.verdict, "canary")


class TestExperiment(unittest.TestCase):
    def test_legacy_run_matches_shape(self):
        report = run_experiment(
            iterations=200, rounds=5, seed=1, modes={"both"}
        )
        self.assertEqual(report["schema_version"], 2)
        vuln = report["models"]["vulnerable"]["delta=None"]
        self.assertIn("hits", vuln)
        counts = vuln["verdict_counts"]
        for verdict in ALL_VERDICTS:
            self.assertIn(verdict, counts)
        self.assertEqual(
            vuln["iterations"],
            sum(counts[v] for v in counts),
        )

    def test_delta_sweep_runs_each_delta(self):
        report = run_experiment(
            iterations=200, rounds=5, seed=1,
            modes={"vulnerable"}, deltas=[0.0, 0.1, 0.3],
        )
        self.assertEqual(
            sorted(report["models"]["vulnerable"].keys()),
            ["delta=0.0", "delta=0.1", "delta=0.3"],
        )

    def test_hit_rate_decays_with_delta(self):
        """delta=0.0 must outrate delta=0.3 in the vulnerable model."""
        report = run_experiment(
            iterations=500, rounds=5, seed=1,
            modes={"vulnerable"}, deltas=[0.0, 0.3],
        )
        vuln = report["models"]["vulnerable"]
        self.assertGreater(
            vuln["delta=0.0"]["hit_rate"],
            vuln["delta=0.3"]["hit_rate"],
        )

    def test_reference_stays_clean_under_deltas(self):
        report = run_experiment(
            iterations=200, rounds=5, seed=1,
            modes={"fixed-reference"}, deltas=[0.0, 0.1, 0.3],
        )
        for result in report["models"]["fixed-reference"].values():
            self.assertEqual(result["hits"], 0)


if __name__ == "__main__":
    unittest.main()
