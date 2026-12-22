"""Focused tests for the binding v26 sparse-label and boundary design."""
import unittest

from .mixture_discriminate_v26 import (
    BOUNDARY,
    aggregate,
    category_v26,
    decide,
    split_span,
    stratum_copies,
)


def span(category="INCONCLUSIVE", abundance=0.0, pair_abundance=0.0,
         ladder=0, kind="ALL", direction="OFF-ONLY", seed=1,
         start=0, end=100):
    return {"category": category, "abundance": abundance,
            "pair_abundance": pair_abundance, "ladder_support": ladder,
            "amp_support": ladder >= 1, "sparse_label": category == "SPARSE",
            "amp_without_ladder": category == "AMPLIFICATION" and ladder == 0,
            "ind_with_ladder": category == "INDEPENDENT" and ladder >= 1,
            "boundary_hit": category == "INDEPENDENT" and abundance >= BOUNDARY,
            "kind": kind, "direction": direction, "seed": seed,
            "start": start, "end": end, "molecules": 0}


VALID = {"V": True}


class CategoryTest(unittest.TestCase):
    def test_sparse_branch_precedes_amplification(self):
        self.assertEqual(category_v26(1, 1.0, 0, False, 1, 0), "SPARSE")
        self.assertEqual(category_v26(3, 0.5, 0, False, 1, 0), "SPARSE")
        self.assertEqual(category_v26(1, 1.0, 0, False, 1, 1), "AMPLIFICATION")
        self.assertEqual(category_v26(3, 0.4, 0, False, 1, 2),
                         "AMPLIFICATION")

    def test_unchanged_independent_and_inconclusive(self):
        self.assertEqual(category_v26(520, 0.0019, 39, True, 10, 0),
                         "INDEPENDENT")
        self.assertEqual(category_v26(51, 0.0248, 6, True, 1, 0),
                         "INDEPENDENT")
        self.assertEqual(category_v26(10, 0.2, 5, True, 1, 0),
                         "INCONCLUSIVE")
        self.assertEqual(category_v26(10, 0.05, 2, True, 1, 0),
                         "INCONCLUSIVE")
        self.assertEqual(category_v26(10, 0.05, 5, False, 1, 0),
                         "INCONCLUSIVE")
        self.assertEqual(category_v26(10, 0.05, 5, True, 0, 0),
                         "INCONCLUSIVE")


class SplitTest(unittest.TestCase):
    def test_no_region_is_one_all_row(self):
        self.assertEqual(split_span((10, 100, "OFF-ONLY"), None),
                         [("ALL", 10, 100, "OFF-ONLY")])

    def test_span_crossing_region_splits_into_free_zone_free(self):
        self.assertEqual(
            split_span((0, 1000, "MOLECULE-ONLY"), (300, 700)),
            [("FREE", 0, 300, "MOLECULE-ONLY"),
             ("ZONE", 300, 700, "MOLECULE-ONLY"),
             ("FREE", 700, 1000, "MOLECULE-ONLY")])

    def test_short_intersections_are_dropped(self):
        self.assertEqual(
            split_span((260, 350, "OFF-ONLY"), (300, 700)),
            [("ZONE", 300, 350, "OFF-ONLY")])

    def test_span_inside_or_outside_region(self):
        self.assertEqual(split_span((320, 680, "OFF-ONLY"), (300, 700)),
                         [("ZONE", 320, 680, "OFF-ONLY")])
        self.assertEqual(split_span((10, 200, "OFF-ONLY"), (300, 700)),
                         [("FREE", 10, 200, "OFF-ONLY")])
        self.assertEqual(split_span((800, 900, "OFF-ONLY"), (300, 700)),
                         [("FREE", 800, 900, "OFF-ONLY")])


class StratumTest(unittest.TestCase):
    def test_ladder_indices_follow_declared_schedule(self):
        ladder, per = [800, 80, 40], 13
        self.assertEqual(stratum_copies(0, ladder, per), 800)
        self.assertEqual(stratum_copies(12, ladder, per), 800)
        self.assertEqual(stratum_copies(13, ladder, per), 80)
        self.assertEqual(stratum_copies(26, ladder, per), 40)
        self.assertEqual(stratum_copies(38, ladder, per), 40)
        self.assertEqual(stratum_copies(39, ladder, per), 1)
        self.assertEqual(stratum_copies(0, [], 0), 1)


class AggregateTest(unittest.TestCase):
    def test_counts_and_free_boundary_maxima(self):
        summary = aggregate([
            span("AMPLIFICATION", ladder=2),
            span("AMPLIFICATION", ladder=0),
            span("SPARSE", ladder=0),
            span("INDEPENDENT", abundance=0.1, pair_abundance=0.01,
                 kind="FREE", direction="MOLECULE-ONLY"),
            span("INDEPENDENT", abundance=0.2, pair_abundance=0.02,
                 kind="FREE"),
            span("INCONCLUSIVE", ladder=1, kind="ZONE"),
        ])
        self.assertEqual(summary["K"], 6)
        self.assertEqual((summary["kA"], summary["kI"], summary["kX"],
                          summary["kSP"]), (2, 2, 1, 1))
        self.assertEqual(summary["kA_bad"], 1)
        self.assertEqual(summary["free"]["K"], 2)
        self.assertAlmostEqual(summary["A_max_free"], 0.2)
        self.assertAlmostEqual(summary["PA_max_free"], 0.02)
        self.assertEqual(summary["zone"]["K"], 1)


class DecideTest(unittest.TestCase):
    def test_invalid_first(self):
        self.assertEqual(decide({"V": False}, aggregate([]))[0], "INVALID")

    def test_sparse_mislabel(self):
        summary = aggregate([span("AMPLIFICATION", ladder=0)])
        self.assertEqual(decide(VALID, summary)[0],
                         "SPARSE-MISLABEL/NO-INDEPENDENT-SPAN")

    def test_sparse_fixed(self):
        summary = aggregate([span("SPARSE", ladder=0)])
        self.assertEqual(decide(VALID, summary)[0],
                         "SPARSE-FIXED/NO-INDEPENDENT-SPAN")

    def test_sparse_not_exercised(self):
        summary = aggregate([span("INCONCLUSIVE", ladder=1)])
        self.assertEqual(decide(VALID, summary)[0],
                         "SPARSE-NOT-EXERCISED/NO-INDEPENDENT-SPAN")

    def test_boundary_challenged(self):
        summary = aggregate([span("SPARSE", ladder=0),
                             span("INDEPENDENT", abundance=BOUNDARY,
                                  kind="FREE")])
        verdict, flags = decide(VALID, summary)
        self.assertEqual(verdict, "SPARSE-FIXED/BOUNDARY-CHALLENGED")
        self.assertIn("BOUNDARY-CHALLENGED", flags)

    def test_independent_below_boundary(self):
        summary = aggregate([span("INDEPENDENT", abundance=0.1,
                                  kind="FREE")])
        self.assertEqual(decide(VALID, summary)[0],
                         "SPARSE-NOT-EXERCISED/INDEPENDENT-BELOW-BOUNDARY")


if __name__ == "__main__":
    unittest.main()
