import unittest

from benchmarks.low_coverage_bound import suppressed_by_seed
from benchmarks.uncovered_consensus import low_coverage


class LowCoverageBoundTests(unittest.TestCase):
    def test_whole_seed_absent_from_covered_is_fully_suppressed(self):
        # A seed missing from the covered report retained nothing, so every
        # call is below the 100x threshold: this is the conservative bound.
        u = {"rows": {("s", "1-HCV", "15"): (0, "ACGT"),
                      ("s", "2-HIV", "15"): (0, "AAAA")}}
        c = {"rows": {("s", "1-HCV", "15"): (0, "AC")}}
        by_seed = suppressed_by_seed(u, c)
        self.assertEqual(by_seed[("s", "2-HIV", "15")],
                         {"uncovered_acgt_bases": 4, "covered_acgt_bases": 0,
                          "low_coverage_acgt_bases": 4})
        self.assertEqual(by_seed[("s", "1-HCV", "15")],
                         {"uncovered_acgt_bases": 4, "covered_acgt_bases": 2,
                          "low_coverage_acgt_bases": 2})
        aggregate = low_coverage(u, c)
        self.assertEqual(sum(r["low_coverage_acgt_bases"] for r in by_seed.values()),
                         aggregate["low_coverage_acgt_bases"])
        self.assertEqual(sum(r["uncovered_acgt_bases"] for r in by_seed.values()),
                         aggregate["uncovered_final_acgt_bases"])

    def test_ambiguity_is_excluded_from_the_denominator(self):
        u = {"rows": {("s", "a", "15"): (0, "ACGTXN")}}
        c = {"rows": {}}
        self.assertEqual(suppressed_by_seed(u, c)[("s", "a", "15")],
                         {"uncovered_acgt_bases": 4, "covered_acgt_bases": 0,
                          "low_coverage_acgt_bases": 4})

    def test_impossible_retention_is_rejected(self):
        u = {"rows": {("s", "a", "15"): (0, "AA")}}
        with self.assertRaisesRegex(ValueError, "covered seed absent"):
            suppressed_by_seed(u, {"rows": {("s", "b", "15"): (0, "AA")}})
        with self.assertRaisesRegex(ValueError, "not a subset"):
            suppressed_by_seed(u, {"rows": {("s", "a", "15"): (0, "AAA")}})
