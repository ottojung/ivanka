import unittest

from benchmarks.uncovered_persistence import (
    COVERED_ONLY, DEPTH1_ONLY, PERSISTENT, UNDETERMINED, classify,
    persistent_bounds)

TOOLS = ("iva", "abyss", "haploflow", "megahit", "spades", "velvet")


def arm(score):
    return {"score": score, "status": "success"}


def rivals(**scores):
    return {tool: arm(score) for tool, score in scores.items()}


class UncoveredPersistenceTests(unittest.TestCase):
    def check(self, candidate, rival_scores, *, candidate_covered,
              rival_scores_covered):
        return classify("R000", arm(candidate), rivals(**rival_scores),
                        candidate_covered=arm(candidate_covered),
                        rivals_covered=rivals(**rival_scores_covered),
                        multi=False, competitors=TOOLS)

    def test_low_depth_reference_hop_is_not_a_violation(self):
        record = self.check(65, {"iva": 5288}, candidate_covered=33,
                            rival_scores_covered={"iva": 33})
        self.assertEqual(record["label"], DEPTH1_ONLY)
        self.assertTrue(record["depth1_errors"])
        self.assertFalse(record["depth100_errors"])
        self.assertEqual(persistent_bounds(
            "R000", arm(65), rivals(iva=5288), candidate_covered=arm(33),
            rivals_covered=rivals(iva=33), multi=False,
            competitors=TOOLS)[0], [])

    def test_short_amplicon_deficit_persists(self):
        record = self.check(188, {"iva": 191}, candidate_covered=188,
                            rival_scores_covered={"iva": 191})
        self.assertEqual(record["label"], PERSISTENT)
        self.assertEqual(record["depth100_errors"],
                         ["R000:ivanka_below_worst_competitor"])

    def test_covered_only_failure_is_reported_separately(self):
        record = self.check(208, {"spades": 208}, candidate_covered=102,
                            rival_scores_covered={"spades": 179})
        self.assertEqual(record["label"], COVERED_ONLY)
        self.assertFalse(record["depth1_errors"])
        self.assertTrue(record["depth100_errors"])

    def test_missing_depth100_rival_is_undetermined_not_cleared(self):
        record = self.check(100, {"iva": 120}, candidate_covered=100,
                            rival_scores_covered={})
        self.assertEqual(record["label"], UNDETERMINED)
        self.assertEqual(record["missing_covered_rivals"], ["iva"])
        errors, _ = persistent_bounds(
            "R000", arm(100), rivals(iva=120), candidate_covered=arm(100),
            rivals_covered={}, multi=False, competitors=TOOLS)
        self.assertEqual(errors, [])

    def test_exact_production_boundaries(self):
        worst = self.check(95, {"iva": 100}, candidate_covered=95,
                           rival_scores_covered={"iva": 100})
        self.assertEqual(worst["label"], PERSISTENT)
        self.assertIn("R000:ivanka_below_worst_competitor",
                      worst["depth1_errors"])
        self.assertNotIn("R000:ivanka_below_90pct_best_competitor",
                         worst["depth1_errors"])
        floor = self.check(89, {"iva": 100}, candidate_covered=89,
                           rival_scores_covered={"iva": 100})
        self.assertIn("R000:ivanka_below_90pct_best_competitor",
                      floor["depth1_errors"])

    def test_ram_is_not_part_of_the_alignment_classification(self):
        record = self.check(100, {"iva": 100}, candidate_covered=100,
                            rival_scores_covered={"iva": 100})
        self.assertEqual(record["label"], "pass")
        self.assertEqual(record["depth1_errors"], [])


if __name__ == "__main__":
    unittest.main()
