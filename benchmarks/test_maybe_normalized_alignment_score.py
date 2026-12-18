import unittest
from fractions import Fraction

from benchmarks.maybe_normalized_alignment_score import report
from benchmarks.qualification_dsl import CANDIDATE, ROSTER, Panel
from benchmarks.qualifications import VAR, MaybeNormalizedAlignment


def arms(**overrides):
    result = {tool: {"status": "success", "metrics": {"hybrid_alignment": 5000,
                                                        "covered_alignment": 800}}
              for tool in ROSTER}
    result.update(overrides)
    return result


def panel(synthetic_arms, physical_arms):
    return Panel.parse({"physical": ["P1"], "synthetic": ["S1"],
                        "rows": [{"id": "P1", "arms": physical_arms},
                                 {"id": "S1", "arms": synthetic_arms}]})


class MaybeNormalizedAlignmentScoreTests(unittest.TestCase):
    def test_synthetic_is_hybrid_over_ten_thousand_and_physical_is_zero(self):
        p = panel(arms(**{CANDIDATE: {"status": "success",
                                      "metrics": {"hybrid_alignment": 9600}}}),
                  arms())
        physical, synthetic = p.rows
        self.assertEqual(MaybeNormalizedAlignment.get(synthetic, CANDIDATE), Fraction(96, 100))
        self.assertEqual(MaybeNormalizedAlignment.get(synthetic, ROSTER[1]), Fraction(1, 2))
        for tool in ROSTER:
            self.assertEqual(MaybeNormalizedAlignment.get(physical, tool), 0)

    def test_failed_and_unmeasured_arms_are_unavailable_not_zero(self):
        p = panel(arms(**{CANDIDATE: {"status": "success", "metrics": {}},
                          ROSTER[1]: {"status": "failed"}}),
                  arms(**{ROSTER[2]: {"status": "missing"}}))
        physical, synthetic = p.rows
        self.assertIsNone(MaybeNormalizedAlignment.get(synthetic, CANDIDATE))
        self.assertIsNone(MaybeNormalizedAlignment.get(synthetic, ROSTER[1]))
        self.assertIsNone(MaybeNormalizedAlignment.get(physical, ROSTER[2]))

    def test_out_of_domain_hybrid_alignment_is_rejected(self):
        p = panel(arms(**{CANDIDATE: {"status": "success",
                                      "metrics": {"hybrid_alignment": 10001}}}), arms())
        with self.assertRaises(ValueError):
            MaybeNormalizedAlignment.get(p.rows[1], CANDIDATE)

    def test_scored_in_var_but_never_stored(self):
        self.assertEqual(sum("maybe_normalized" in a.name for a in VAR), 1)
        self.assertEqual(len(VAR), 6)
        with self.assertRaises(ValueError):
            panel(arms(**{CANDIDATE: {"status": "success", "metrics": {
                "maybe_normalized_alignment_score": 1}}}), arms())

    def test_report_marks_known_truth_and_physical_zero(self):
        doc = report(panel(arms(), arms()))
        self.assertTrue(doc["scored"])
        self.assertEqual(doc["rows_by_scope"], {"physical": 1, "synthetic": 1})
        by_id = {r["id"]: r for r in doc["rows"]}
        self.assertFalse(by_id["P1"]["known_truth"])
        self.assertEqual(by_id["P1"]["values"][CANDIDATE]["exact"], "0")
        self.assertTrue(by_id["S1"]["known_truth"])
        self.assertEqual(by_id["S1"]["values"][CANDIDATE]["exact"], "1/2")


if __name__ == "__main__":
    unittest.main()
