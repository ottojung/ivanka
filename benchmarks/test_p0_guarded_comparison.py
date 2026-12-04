import unittest
from unittest.mock import patch

from benchmarks.expanded import p0_candidate_comparison as c
from benchmarks.expanded import p0_guarded_comparison as g
from benchmarks.uncovered_consensus import COVERED_PHYSICAL_ORIGIN


def row(alias, score, digest="a"):
    arm = {"status": "success", "score": score,
           "score_origin": COVERED_PHYSICAL_ORIGIN,
           "output_sha256": {"conseq.csv": digest * 64}}
    return {"id": alias, "input_sha256": "b" * 64, "results": {"ivanka": arm}}


class GuardedComparisonTests(unittest.TestCase):
    def test_paired_common_scale(self):
        with patch.object(c, "row_weight", return_value=(.25, {"ivanka": .75})):
            report = g.compare([row("R001", 200)], [row("R001", 120, "c")])
        self.assertEqual(report["wins"], 1)
        self.assertEqual(report["rows"][0]["common_scale"], 200)
        self.assertAlmostEqual(report["rows"][0]["delta"], .3)
        self.assertFalse(report["cohort_complete"])
        self.assertFalse(report["qualification_claim"])

    def test_missing_and_failed_not_ties(self):
        failed = row("R002", 10)
        failed["results"]["ivanka"] = {"status": "failed"}
        report = g.compare([row("R001", 10), row("R002", 10)], [failed])
        self.assertEqual(report["paired"], 0)
        self.assertEqual(report["ties"], 0)
        self.assertEqual([r["status"] for r in report["rows"]],
                         ["incumbent_missing", "incumbent_not_success"])

    def test_duplicate_and_mismatched_inputs_rejected(self):
        a = row("R001", 10)
        with self.assertRaisesRegex(ValueError, "roster"):
            g.compare([a, a], [])
        with self.assertRaisesRegex(ValueError, "input or frozen rivals"):
            g.compare([a], [dict(a, input_sha256="c" * 64)])
        with self.assertRaisesRegex(ValueError, "input or frozen rivals"):
            g.compare([a], [dict(a, results={**a["results"], "iva": {}})])
