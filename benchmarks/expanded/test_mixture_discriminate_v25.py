"""Focused tests for the binding v25 mixture-ladder discrimination."""
import unittest

from .mixture_discriminate_v25 import (
    BOUNDARY,
    K_MIN,
    aggregate,
    decide,
    stratum_copies,
    symmetric_spans,
    union,
)


def span(category="INCONCLUSIVE", abundance=0.0, pair_abundance=0.0,
         ladder=0, sparse=False, ind_ladder=False, direction="OFF-ONLY"):
    return {"category": category, "abundance": abundance,
            "pair_abundance": pair_abundance, "ladder_support": ladder,
            "amp_support": ladder >= 1, "sparse_amp_label": sparse,
            "ind_with_ladder": ind_ladder, "direction": direction}


VALID = {"V": True}


class StratumTest(unittest.TestCase):
    def test_ladder_indices_follow_declared_schedule(self):
        ladder, per = [800, 80, 40], 13
        self.assertEqual(stratum_copies(0, ladder, per), 800)
        self.assertEqual(stratum_copies(12, ladder, per), 800)
        self.assertEqual(stratum_copies(13, ladder, per), 80)
        self.assertEqual(stratum_copies(26, ladder, per), 40)
        self.assertEqual(stratum_copies(38, ladder, per), 40)
        self.assertEqual(stratum_copies(39, ladder, per), 1)
        self.assertEqual(stratum_copies(519, ladder, per), 1)
        self.assertEqual(stratum_copies(0, [], 0), 1)


class UnionTest(unittest.TestCase):
    def test_union_merges_overlaps_and_drops_empty(self):
        self.assertEqual(union([(5, 10), (8, 12), (20, 20), (20, 25)]),
                         [(5, 12), (20, 25)])


class SymmetricSpanTest(unittest.TestCase):
    def test_direction_and_minimum_length(self):
        left = [(0, 100)]
        right = [(20, 30), (40, 200)]
        # [0,20) and [30,40) are left-only but separated by the shared
        # [20,30) block, so they stay distinct; [40,100) is shared and
        # [100,200) is right-only.
        spans = symmetric_spans(left, right, minimum=5)
        self.assertEqual(spans, [(0, 20, "OFF-ONLY"),
                                 (30, 40, "OFF-ONLY"),
                                 (100, 200, "MOLECULE-ONLY")])
        self.assertEqual(symmetric_spans([(0, 100)], [(100, 200)], minimum=50),
                         [(0, 100, "OFF-ONLY"), (100, 200, "MOLECULE-ONLY")])


class AggregateTest(unittest.TestCase):
    def test_counts_and_boundary_maxima(self):
        summary = aggregate([
            span("AMPLIFICATION", ladder=2),
            span("INDEPENDENT", abundance=0.1, pair_abundance=0.01,
                 direction="MOLECULE-ONLY"),
            span("INDEPENDENT", abundance=0.2, pair_abundance=0.02),
            span("INCONCLUSIVE", ladder=1, ind_ladder=True),
        ])
        self.assertEqual(summary["K"], 4)
        self.assertEqual((summary["kA"], summary["kI"], summary["kX"]),
                         (1, 2, 1))
        self.assertAlmostEqual(summary["A_max"], 0.2)
        self.assertAlmostEqual(summary["PA_max"], 0.02)
        self.assertEqual(summary["kL"], 2)
        self.assertEqual(summary["kPureI"], 2)
        self.assertEqual(summary["k_off_only"], 3)
        self.assertEqual(summary["k_molecule_only"], 1)


class DecideTest(unittest.TestCase):
    def test_invalid_first(self):
        self.assertEqual(decide({"V": False}, aggregate([]))[0], "INVALID")

    def test_sparse_label_beats_boundary_and_low_k(self):
        summary = aggregate([
            span("AMPLIFICATION", ladder=1, sparse=True),
            span("INDEPENDENT", abundance=BOUNDARY),
        ])
        verdict, flags = decide(VALID, summary)
        self.assertEqual(verdict, "SPARSE-AMPLIFICATION-LABEL")
        self.assertIn("BOUNDARY-CHALLENGED", flags)
        self.assertIn("LOW-K", flags)

    def test_boundary_fires_at_one_span(self):
        summary = aggregate([span("INDEPENDENT", abundance=BOUNDARY)])
        self.assertEqual(decide(VALID, summary)[0], "BOUNDARY-CHALLENGED")

    def test_low_k_without_specific_signal(self):
        summary = aggregate([span("INDEPENDENT", abundance=0.1)])
        self.assertEqual(decide(VALID, summary)[0], "LOW-K")

    def test_amplification_confirmed_needs_ladder_and_five(self):
        spans = [span("AMPLIFICATION", ladder=1) for _ in range(K_MIN)]
        self.assertEqual(decide(VALID, aggregate(spans))[0],
                         "AMPLIFICATION-CONFIRMED")

    def test_independent_confirmed(self):
        spans = [span("INDEPENDENT", abundance=0.05) for _ in range(4)]
        spans.append(span("INCONCLUSIVE"))
        self.assertEqual(decide(VALID, aggregate(spans))[0],
                         "INDEPENDENT-CONFIRMED")

    def test_mixed(self):
        spans = [span("INDEPENDENT", abundance=0.05),
                 span("INCONCLUSIVE"), span("INCONCLUSIVE"),
                 span("INCONCLUSIVE"), span("INCONCLUSIVE")]
        self.assertEqual(decide(VALID, aggregate(spans))[0], "MIXED")


if __name__ == "__main__":
    unittest.main()
