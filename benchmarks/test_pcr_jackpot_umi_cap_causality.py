"""Focused tests for the v7 cap-causality decision rule."""
import unittest

from benchmarks.expanded.pcr_jackpot_umi_cap_causality import (
    cap_outcome, case_name, fresh_outcome, material_cap)


def row(on64, on1024, d64, d1024):
    return {"on64": {"digest": on64}, "on1024": {"digest": on1024},
            "d64": d64, "d1024": d1024}


class DecisionTests(unittest.TestCase):
    def test_case_name_matches_the_generator(self):
        self.assertEqual(case_name(1082), "pcr_jackpot-jackpot-m520-s1082")
        self.assertEqual(case_name(1212), "pcr_jackpot-jackpot-m520-s1212")

    def test_material_cap_requires_both_difference_and_margin(self):
        self.assertFalse(material_cap("a", "a", 100.0, 100.0))
        self.assertFalse(material_cap("a", "b", 100.0, 149.9))
        self.assertTrue(material_cap("a", "b", 100.0, 150.0))

    def test_cap_outcome(self):
        self.assertEqual(cap_outcome({1: row("a", "a", 0.0, 0.0)}),
                         ("cap-independent", []))
        self.assertEqual(cap_outcome({1: row("a", "b", 0.0, 60.0)}),
                         ("cap-64-mechanism", [1]))
        self.assertEqual(cap_outcome({1: row("a", "b", 0.0, 10.0)}),
                         ("cap-effect-immaterial", []))

    def test_fresh_outcome(self):
        self.assertEqual(fresh_outcome({1: {"d64": -60.0}}),
                         ("fresh-effect-observed", 1))
        self.assertEqual(fresh_outcome({1: {"d64": -49.0}}),
                         ("fresh-effect-not-observed", 0))


if __name__ == "__main__":
    unittest.main()
