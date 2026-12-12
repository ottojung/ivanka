"""Focused tests for the v6 dense-jackpot recurrence decision rule."""
import unittest

from benchmarks.expanded.pcr_jackpot_umi_cap_power import (
    cap_attribution, case_name, classify)


class DecisionTests(unittest.TestCase):
    def test_case_name_matches_the_generator(self):
        self.assertEqual(case_name(1082), "pcr_jackpot-jackpot-m520-s1082")
        self.assertEqual(case_name(1116), "pcr_jackpot-jackpot-m520-s1116")

    def test_primary_counts(self):
        self.assertEqual(classify(0), "one-seed-artifact")
        self.assertEqual(classify(1), "one-seed-artifact")
        self.assertEqual(classify(2), "inconclusive")
        self.assertEqual(classify(3), "recurring-mechanism")
        self.assertEqual(classify(10), "recurring-mechanism")

    def test_attribution(self):
        self.assertEqual(cap_attribution([], {}), "rule-level")
        self.assertEqual(
            cap_attribution([7], {7: {"on64": 100.0, "on96": 100.0}}),
            "cap-64-binding")
        self.assertEqual(
            cap_attribution([7], {7: {"on64": 100.0, "on96": 300.0}}),
            "cap-64-specific-recurrence")


if __name__ == "__main__":
    unittest.main()
