"""Focused tests for the bounded v17 multi-seed empty-frequency decision."""
import unittest

from benchmarks.expanded.multiseed_empty_v17 import (DENSE_SEEDS, MIN_BINDING_SEEDS,
                                                     classify, decide, wilson)


def arm(score, truth, contigs, sha):
    return {"score": score, "truth31_union_recovery": truth,
            "contig_count": contigs, "sha256": sha}


def trace(maxcopies=100, over=90, cap=5):
    return {"copydist": [{"entries": 100, "cap": 64,
                          "maxcopies": maxcopies, "over": over}],
            "copydist_count": 1,
            "reason_counts": {"cap": cap},
            "ext_maxcopies": maxcopies}


def per_seed(seeds, *, on64_truth=0.0, on64_contigs=0, on128_sha="relief",
             maxcopies=100, cap=5):
    return {seed: {"off": arm(9900.0, 0.99, 1, f"off-{seed}"),
                   "on64": arm(0.0, on64_truth, on64_contigs, f"on64-{seed}"),
                   "on128": arm(9900.0, 0.99, 1, on128_sha),
                   "trace": arm(0.0, on64_truth, on64_contigs, f"on64-{seed}")}
            for seed in seeds}


def trace_info(seeds, **kwargs):
    return {seed: trace(**kwargs) for seed in seeds}


def summary(**overrides):
    base = {
        "validity_ok": True,
        "validity_failures": [],
        "binding_seeds": MIN_BINDING_SEEDS,
        "empty_count": 0,
    }
    base.update(overrides)
    return base


class WilsonTests(unittest.TestCase):
    def test_reference_values(self):
        expected = {
            0: (0.0, 0.242494006655),
            1: (0.014865094405, 0.353879911141),
            3: (0.088941668394, 0.532305334934),
            6: (0.253781597634, 0.746218402366),
            12: (0.757505993345, 1.0),
        }
        for k, (low, high) in expected.items():
            got = wilson(k, 12)
            self.assertAlmostEqual(got[0], low, places=10)
            self.assertAlmostEqual(got[1], high, places=10)

    def test_contains_point_estimate_and_is_ordered(self):
        for k in range(13):
            low, high = wilson(k, 12)
            self.assertLessEqual(0.0, low)
            self.assertLessEqual(low, k / 12 + 1e-12)
            self.assertLessEqual(k / 12, high + 1e-12)
            self.assertLessEqual(high, 1.0)


class ClassifyTests(unittest.TestCase):
    def test_empty_and_catastrophic_and_binding(self):
        seeds = (24120, 24121)
        rows = classify(per_seed(seeds), trace_info(seeds))
        for seed in seeds:
            self.assertTrue(rows[seed]["informative"])
            self.assertTrue(rows[seed]["binding"])
            self.assertTrue(rows[seed]["empty"])
            self.assertTrue(rows[seed]["catastrophic"])
            self.assertTrue(rows[seed]["on128_nonempty_when_empty"])
            self.assertEqual(rows[seed]["maxcopies"], 100)

    def test_nonempty_recovered_is_not_catastrophic(self):
        seeds = (24122,)
        rows = classify(per_seed(seeds, on64_truth=0.95, on64_contigs=1,
                                 on128_sha=f"on64-{seeds[0]}"),
                        trace_info(seeds, maxcopies=50, over=0, cap=0))
        for seed in seeds:
            self.assertFalse(rows[seed]["binding"])
            self.assertFalse(rows[seed]["empty"])
            self.assertFalse(rows[seed]["catastrophic"])

    def test_truncated_nonempty_is_catastrophic_not_empty(self):
        seeds = (24123,)
        rows = classify(per_seed(seeds, on64_truth=0.2, on64_contigs=1),
                        trace_info(seeds))
        self.assertFalse(rows[seeds[0]]["empty"])
        self.assertTrue(rows[seeds[0]]["catastrophic"])

    def test_relief_digest_difference_binds(self):
        seeds = (24124,)
        rows = classify(per_seed(seeds, on64_truth=0.9, on64_contigs=1,
                                 on128_sha="different"),
                        trace_info(seeds, maxcopies=50, over=0, cap=0))
        self.assertTrue(rows[seeds[0]]["binding"])


class DecideTests(unittest.TestCase):
    def test_invalid_first(self):
        self.assertEqual(decide(summary(validity_ok=False,
                                        validity_failures=["V3-determinism"])),
                         ("INVALID", ["V3-determinism"]))

    def test_inconclusive_regime(self):
        self.assertEqual(decide(summary(binding_seeds=MIN_BINDING_SEEDS - 1)),
                         ("INCONCLUSIVE-REGIME",
                          [f"fewer-than-{MIN_BINDING_SEEDS}-binding-seeds"]))

    def test_not_observed(self):
        self.assertEqual(decide(summary(empty_count=0)),
                         ("V6-EMPTY-NOT-OBSERVED", []))

    def test_replicated(self):
        self.assertEqual(decide(summary(empty_count=3)),
                         ("V6-EMPTY-REPLICATED", []))

    def test_universal(self):
        self.assertEqual(decide(summary(empty_count=len(DENSE_SEEDS))),
                         ("V6-EMPTY-UNIVERSAL", []))


if __name__ == "__main__":
    unittest.main()
