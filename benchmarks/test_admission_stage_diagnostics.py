import unittest
from benchmarks.expanded.admission_stage_diagnostics import classify, STAGES


class StageDiagnosticsTests(unittest.TestCase):
    def test_missing_is_not_failure(self):
        row = dict.fromkeys((*STAGES, "covered", "uncovered"), None)
        row["covered"] = row["uncovered"] = False
        row["stitched_contigs.csv"] = True
        self.assertEqual(classify(row), "unlocalized")
        row["contigs.csv"] = False
        self.assertEqual(classify(row), "reference_stitching_deficit")
        row["uncovered"] = True
        self.assertEqual(classify(row), "covered_depth_deficit")
        row["covered"] = True
        self.assertEqual(classify(row), "covered_witness")
