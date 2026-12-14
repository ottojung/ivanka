"""In-memory tests for the width-ladder design and decision logic."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import width_ladder as design  # noqa: E402


class SeedsTest(unittest.TestCase):
    def test_blocks_are_disjoint_and_complete(self):
        seeds = design.all_width_seeds()
        self.assertEqual(len(seeds), len(set(seeds)))
        self.assertEqual(len(seeds), len(design.M_VALUES) * design.SEEDS_PER_M)
        self.assertFalse(set(seeds) & set(design.IDENTITY_SEEDS))

    def test_case_name_matches_generator_convention(self):
        self.assertEqual(design.case_name(620, 18112),
                         "pcr_jackpot-independent-m620-s18112")


class KmerTest(unittest.TestCase):
    def test_reverse_complement_is_one_canonical_word(self):
        forward = design.canonical_kmers("ACGT" * 10)
        reverse = design.canonical_kmers(
            "ACGT" * 10).copy()
        self.assertEqual(forward, reverse)
        rc = ("ACGT" * 10).translate(str.maketrans("ACGT", "TGCA"))[::-1]
        self.assertEqual(design.canonical_kmers(rc), forward)

    def test_truth_recovery_bounds(self):
        truth = "ACGT" * 20
        self.assertEqual(design.truth_recovery(truth, []), 0.0)
        self.assertEqual(design.truth_recovery(truth, [truth]), 1.0)


class ClassifyTest(unittest.TestCase):
    def test_headroom(self):
        self.assertEqual(design.classify([9000] * 10, [0.05] * 10,
                                         [0.95] * 10), design.HEADROOM)

    def test_saturated(self):
        self.assertEqual(design.classify([0] * 10, [0.99] * 10,
                                         [0.99] * 10), design.SATURATED)

    def test_mixed_when_score_moves_but_truth_does_not(self):
        self.assertEqual(design.classify([9000] * 10, [0.99] * 10,
                                         [0.99] * 10), design.MIXED)

    def test_mixed_when_noise_sized_delta(self):
        self.assertEqual(design.classify([11] * 10, [0.90] * 10,
                                         [0.90] * 10), design.MIXED)


class LadderTest(unittest.TestCase):
    def test_monotone_with_tolerance(self):
        rising = {520: 0.05, 620: 0.30, 720: 0.60, 820: 0.85, 1040: 0.99}
        self.assertTrue(design.monotone_off_truth(rising))
        falling = {520: 0.90, 620: 0.30, 720: 0.60, 820: 0.85, 1040: 0.99}
        self.assertFalse(design.monotone_off_truth(falling))

    def test_no_reversal(self):
        good = {520: design.HEADROOM, 620: design.MIXED,
                720: design.SATURATED, 820: design.SATURATED,
                1040: design.SATURATED}
        self.assertTrue(design.no_reversal(good))
        bad = dict(good)
        bad[820] = design.HEADROOM
        self.assertFalse(design.no_reversal(bad))

    def test_boundary_bracket(self):
        classes = {520: design.HEADROOM, 620: design.HEADROOM,
                   720: design.MIXED, 820: design.SATURATED,
                   1040: design.SATURATED}
        self.assertEqual(design.boundary_bracket(classes), (620, 820))
        self.assertIsNone(design.boundary_bracket(
            {m: design.HEADROOM for m in design.M_VALUES}))

    def test_decide(self):
        classes = {520: design.HEADROOM, 620: design.HEADROOM,
                   720: design.MIXED, 820: design.SATURATED,
                   1040: design.SATURATED}
        truth = {520: 0.05, 620: 0.30, 720: 0.70, 820: 0.95, 1040: 0.99}
        self.assertEqual(design.decide(True, classes, truth), (True, []))
        go, reasons = design.decide(
            False, {**classes, 520: design.MIXED}, truth)
        self.assertFalse(go)
        self.assertIn("G1-integrity-failed", reasons)
        self.assertIn("G2-m520-not-headroom", reasons)


if __name__ == "__main__":
    unittest.main()
