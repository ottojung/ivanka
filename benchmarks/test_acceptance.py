import os
from pathlib import Path
import subprocess
import sys
import unittest

from acceptance import accept_sample


class AcceptanceTests(unittest.TestCase):
    def test_objective_gate_imports_without_optional_aligner(self):
        code = (
            "import sys; sys.modules['mappy']=None; "
            "import acceptance; "
            "assert acceptance.accept_sample('SAMPLE', "
            "{'hxb2_score': 0}, {'hxb2_score': 0, 'stitched_count': 1})[0]"
        )
        env = dict(os.environ, PYTHONPATH=str(Path(__file__).resolve().parent))
        result = subprocess.run([sys.executable, "-c", code], env=env,
                                capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
    def test_ordinary_score_passes_at_95_percent(self):
        iva={"hxb2_score": 1000}
        ivanka={"hxb2_score": 950, "stitched_count": 1}
        self.assertEqual(accept_sample("ordinary", iva, ivanka), (True, []))
        ivanka["hxb2_score"]=949
        self.assertFalse(accept_sample("ordinary", iva, ivanka)[0])

    def test_negative_baseline_has_no_nonsensical_percentage(self):
        iva={"hxb2_score": -359}
        ivanka={"hxb2_score": -350, "stitched_count": 1}
        self.assertTrue(accept_sample("FRAGMENTED", iva, ivanka)[0])
        ivanka["hxb2_score"]=-500
        self.assertFalse(accept_sample("FRAGMENTED", iva, ivanka)[0])

    def test_structural_cases_require_independent_alignment(self):
        iva={"hxb2_score": 100}
        ivanka={"hxb2_score": 100, "stitched_count": 1}
        self.assertTrue(accept_sample("deletion", iva, ivanka)[0])
        self.assertTrue(accept_sample("deletion", iva, ivanka, {"pass": False})[0])
        self.assertTrue(accept_sample("deletion", iva, ivanka, {"pass": True})[0])
        self.assertTrue(accept_sample("fragmented", iva, ivanka)[0])

    def test_any_one_contig_may_pass_with_many_poor_contigs(self):
        iva={"hxb2_score": 1000}
        ivanka={"per_contig_scores": [12, -850, 957, 100],
              "hxb2_score": 957, "stitched_count": 4}
        self.assertTrue(accept_sample("mixed", iva, ivanka, {"pass": False})[0])
        ivanka["hxb2_score"] = 949
        self.assertFalse(accept_sample("mixed", iva, ivanka, {"pass": True})[0])

    def test_no_contigs_is_never_pass(self):
        self.assertFalse(accept_sample("SAMPLE",{"hxb2_score":0},{"hxb2_score":0,"stitched_count":0})[0])


if __name__ == "__main__":
    unittest.main()


class AlignmentRamGateTests(unittest.TestCase):
    @staticmethod
    def arm(score, ram):
        return {"status": "success", "score": score,
                "peak_sampled_rss_bytes": ram,
                "ram_origin": "whole_container_sampled_rss_bytes"}

    def test_dominance_with_missing_rival_and_no_timing(self):
        from expanded.gate_metrics import compare_cohort
        a = self.arm
        rows = [{"id": "1", "results": {"ivanka": a(100, 90),
                 "iva": a(90, 100), "spades": a(95, 110)}},
                {"id": "2", "results": {"ivanka": a(100, 90),
                 "iva": a(90, 100), "spades": {"status": "failed"}}}]
        report = compare_cohort(rows, ("iva", "spades"))
        self.assertTrue(report["pass"])
        self.assertFalse(report["completeness"]["complete"])
        self.assertEqual(report["comparisons"]["spades"]["ram_pairs"], 1)

    def test_worst_bounds_stronger_than_ratio(self):
        from expanded.gate_metrics import sample_bounds
        a = self.arm
        errors = sample_bounds("s", a(95, 107), {"iva": a(100, 100),
                               "spades": a(99, 101)}, multi=False, competitors=("iva", "spades"))
        self.assertEqual(set(errors), {"s:ivanka_below_worst_competitor",
                                      "s:ivanka_above_worst_competitor_ram"})

    def test_worst_ram_five_percent_inclusive_boundary(self):
        from expanded.gate_metrics import ram_bounds, p1_bounds, weighted_bounds
        a = self.arm
        rivals = {"iva": a(100, 900), "spades": a(100, 1000)}
        roster = ("iva", "spades")
        for memory in (1000, 1001, 1049, 1050):
            self.assertEqual(ram_bounds("s", a(100, memory), rivals, roster), [])
        for bound in (p1_bounds, weighted_bounds):
            self.assertEqual(bound("s", a(100, 1050), rivals, multi=False,
                                   competitors=roster), [])
            self.assertEqual(bound("s", a(100, 1051), rivals, multi=False,
                                   competitors=roster),
                             ["s:ivanka_above_worst_competitor_ram"])
        # The tolerance neither relaxes the best-rival floor nor creates RAM
        # evidence for an incomplete row.
        self.assertEqual(ram_bounds("s", a(100, 1050),
                                    {"iva": a(100, 700), "spades": a(100, 1000)},
                                    roster), ["s:ivanka_below_70pct_best_ram_efficiency"])
        self.assertEqual(ram_bounds("s", a(100, 9999), {"iva": a(100, 900)}, roster), [])

    def test_ram_ratio_and_missing_evidence(self):
        from expanded.gate_metrics import sample_bounds, compare_cohort
        a = self.arm
        rivals = {"iva": a(90, 98), "spades": a(90, 200)}
        self.assertEqual(sample_bounds("s", a(100, 112), rivals, multi=False, competitors=("iva", "spades")), [])
        self.assertEqual(sample_bounds("s", a(100, 140), rivals, multi=False, competitors=("iva", "spades")), [])
        self.assertEqual(sample_bounds("s", a(100, 141), rivals, multi=False, competitors=("iva", "spades")),
                         ["s:ivanka_below_70pct_best_ram_efficiency"])
        report = compare_cohort([{"id": "s", "results": {
            "ivanka": a(100, 90), "iva": {"status": "success", "score": 90}}}], ("iva",))
        self.assertTrue(report["pass"])
        self.assertFalse(report["completeness"]["complete"])
        self.assertIsNone(report["comparisons"]["iva"]["pass"])
        self.assertEqual(report["comparisons"]["iva"]["ram_pairs"], 0)

    def test_incomplete_ram_row_cannot_fail_but_complete_loss_blocks(self):
        from expanded.gate_metrics import compare_cohort
        a = self.arm
        row = {"id": "s", "results": {"ivanka": a(100, None), "iva": a(90, 100)}}
        report = compare_cohort([row], ("iva", "spades"))
        self.assertTrue(report["pass"])
        self.assertFalse(report["completeness"]["complete"])
        self.assertIsNone(report["comparisons"]["spades"]["pass"])
        row["results"]["ivanka"] = a(100, 200)
        report = compare_cohort([row], ("iva", "spades"))
        self.assertTrue(report["pass"])
        self.assertEqual(report["comparisons"]["iva"]["ram_pairs"], 0)
        self.assertIsNone(report["comparisons"]["iva"]["pass"])
        row["results"]["spades"] = a(95, None)
        report = compare_cohort([row], ("iva", "spades"))
        self.assertTrue(report["pass"])
        self.assertEqual(report["comparisons"]["iva"]["ram_pairs"], 0)
        row["results"]["spades"] = a(95, 110)
        report = compare_cohort([row], ("iva", "spades"))
        self.assertFalse(report["pass"])
        self.assertFalse(report["comparisons"]["iva"]["pass"])
