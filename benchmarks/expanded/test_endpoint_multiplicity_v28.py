"""Focused tests for the v28 endpoint-multiplicity measurement and decision."""
import unittest

from .endpoint_multiplicity_v28 import (
    D_HI,
    MIXTURE_SEEDS,
    REGIONS,
    decide,
    endpoint_stats,
)


def row(amplified):
    return {"endpoint_amplified": amplified}


PASS = {"V": True}
FAIL = {"V": False}


class EndpointStats(unittest.TestCase):
    def keys(self, pairs):
        return [(min(left, right), max(left, right)) for left, right in pairs]

    def test_single_copy_each_is_all_distinct(self):
        keys = self.keys([("AAAA", "CCCC"), ("GGGG", "TTTT")])
        stats = endpoint_stats({20: keys}, [0, 1], 20)
        self.assertEqual(stats["max_multiplicity"], 1)
        self.assertEqual(stats["distinct_keys"], 2)
        self.assertEqual(stats["dup5_fraction"], 0.0)

    def test_repeated_fragment_is_one_key(self):
        keys = self.keys([("AAAA", "CCCC")] * 8)
        stats = endpoint_stats({20: keys}, list(range(8)), 20)
        self.assertEqual(stats["max_multiplicity"], 8)
        self.assertEqual(stats["distinct_keys"], 1)
        self.assertEqual(stats["dup5_fraction"], 1.0)
        self.assertEqual(stats["top_key_share"], 1.0)

    def test_mate_swap_shares_the_key(self):
        keys = self.keys([("AAAA", "CCCC"), ("CCCC", "AAAA")])
        stats = endpoint_stats({20: keys}, [0, 1], 20)
        self.assertEqual(stats["max_multiplicity"], 2)

    def test_dup5_needs_five_copies(self):
        keys = self.keys([("AAAA", "CCCC")] * 4 + [("GGGG", "TTTT")])
        stats = endpoint_stats({20: keys}, list(range(5)), 20)
        self.assertEqual(stats["dup5_fraction"], 0.0)
        self.assertEqual(stats["max_multiplicity"], 4)

    def test_empty_support(self):
        stats = endpoint_stats({20: []}, [], 20)
        self.assertEqual(stats["max_multiplicity"], 0)
        self.assertEqual(stats["dup5_fraction"], 0.0)


class Decide(unittest.TestCase):
    def test_invalid_wins(self):
        self.assertEqual(decide(FAIL, [row(False)], [row(True)])[0],
                         "INVALID")

    def test_separates_when_all_z_and_no_f(self):
        verdict, scores = decide(PASS, [row(False)] * 3, [row(True)] * 4)
        self.assertEqual(verdict, "ENDPOINT-SEPARATES")
        self.assertEqual(scores, {"fE": 0.0, "zE": 1.0, "sepE": 1.0})

    def test_partial_at_half(self):
        self.assertEqual(
            decide(PASS, [row(False), row(True)], [row(True), row(True)])[0],
            "ENDPOINT-PARTIAL")

    def test_not_separates_when_inverted(self):
        self.assertEqual(
            decide(PASS, [row(True)] * 3, [row(False)] * 3)[0],
            "ENDPOINT-NOT-SEPARATES")

    def test_mixed_between(self):
        self.assertEqual(
            decide(PASS, [row(False)] * 4, [row(True)] + [row(False)] * 3)[0],
            "ENDPOINT-MIXED")


class Panel(unittest.TestCase):
    def test_declared_panel_shape(self):
        self.assertEqual(len(MIXTURE_SEEDS), 10)
        self.assertEqual(sorted(REGIONS), sorted(MIXTURE_SEEDS))
        for start, end in REGIONS.values():
            self.assertGreaterEqual(end - start, 270)

    def test_threshold_is_positive(self):
        self.assertGreater(D_HI, 0)


if __name__ == "__main__":
    unittest.main()
