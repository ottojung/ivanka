"""Focused tests for the v24 span selection, aggregation and decision rule."""
import unittest

from benchmarks.expanded import molecule_discriminate_v24 as v24


class UnionTests(unittest.TestCase):
    def test_merges_overlapping_and_adjacent_intervals(self):
        self.assertEqual(v24.union([(10, 20), (0, 10), (18, 30)]),
                         [(0, 30)])

    def test_drops_empty_and_orders(self):
        self.assertEqual(v24.union([(5, 5), (9, 12), (1, 3)]),
                         [(1, 3), (9, 12)])


class SymmetricSpanTests(unittest.TestCase):
    def test_one_sided_difference(self):
        self.assertEqual(v24.symmetric_spans([(0, 100)], []),
                         [(0, 100, "OFF-ONLY")])
        self.assertEqual(v24.symmetric_spans([], [(10, 80)]),
                         [(10, 80, "MOLECULE-ONLY")])

    def test_nested_interval_splits_in_two(self):
        self.assertEqual(v24.symmetric_spans([(0, 100)], [(50, 60)], minimum=10),
                         [(0, 50, "OFF-ONLY"), (60, 100, "OFF-ONLY")])

    def test_shared_region_removed(self):
        self.assertEqual(
            v24.symmetric_spans([(0, 100), (100, 200)], [(50, 150)]),
            [(0, 50, "OFF-ONLY"), (150, 200, "OFF-ONLY")])

    def test_minimum_length_filters(self):
        self.assertEqual(v24.symmetric_spans([(0, 40)], []), [])
        self.assertEqual(v24.symmetric_spans([(0, 40)], [], minimum=10),
                         [(0, 40, "OFF-ONLY")])


class AggregateTests(unittest.TestCase):
    def test_counts_and_abundance(self):
        spans = [{"category": "INDEPENDENT", "molecules": 52},
                 {"category": "INDEPENDENT", "molecules": 26},
                 {"category": "AMPLIFICATION", "molecules": 2},
                 {"category": "INCONCLUSIVE", "molecules": 100}]
        self.assertEqual(v24.aggregate(spans),
                         {"K": 4, "kI": 2, "kA": 1, "kX": 1,
                          "A_max": 0.1})

    def test_empty(self):
        self.assertEqual(v24.aggregate([]),
                         {"K": 0, "kI": 0, "kA": 0, "kX": 0, "A_max": 0.0})


class DecideTests(unittest.TestCase):
    def decide(self, summary, validity=None):
        return v24.decide({"V": True} if validity is None else validity,
                          summary)

    def test_invalid_wins(self):
        self.assertEqual(
            self.decide({"K": 10, "kI": 10, "kA": 0, "kX": 0, "A_max": 0.1},
                        {"V": False}), "INVALID")

    def test_too_few_components(self):
        self.assertEqual(
            self.decide({"K": 4, "kI": 4, "kA": 0, "kX": 0, "A_max": 0.1}),
            "INCONCLUSIVE-NO-COMPONENT")

    def test_twenty_percent_amplification(self):
        self.assertEqual(
            self.decide({"K": 10, "kI": 8, "kA": 2, "kX": 0, "A_max": 0.1}),
            "AMPLIFICATION-OBSERVED")

    def test_boundary_reached(self):
        self.assertEqual(
            self.decide({"K": 10, "kI": 10, "kA": 0, "kX": 0, "A_max": 0.15}),
            "BOUNDARY-CHALLENGED")

    def test_consistent(self):
        self.assertEqual(
            self.decide({"K": 10, "kI": 9, "kA": 0, "kX": 1, "A_max": 0.1}),
            "BOUNDARY-CONSISTENT")

    def test_one_amplification_is_mixed(self):
        self.assertEqual(
            self.decide({"K": 10, "kI": 9, "kA": 1, "kX": 0, "A_max": 0.1}),
            "MIXED")

    def test_below_eighty_percent_independent_is_mixed(self):
        self.assertEqual(
            self.decide({"K": 10, "kI": 7, "kA": 0, "kX": 3, "A_max": 0.1}),
            "MIXED")


if __name__ == "__main__":
    unittest.main()
