import unittest

from benchmarks.reconstruction_regret import covered_arm, regrets, utility
from benchmarks.expanded.gate_metrics import regret_bounds, compare_cohort
from benchmarks.uncovered_consensus import COVERED_PHYSICAL_ORIGIN, PHYSICAL_ORIGIN


class ReconstructionRegretTests(unittest.TestCase):
    def arm(self, score, ram=100):
        return {"status": "success", "score": score, "score_origin": COVERED_PHYSICAL_ORIGIN,
                "peak_sampled_rss_bytes": ram, "ram_origin": "whole_container_sampled_rss_bytes"}

    def test_zero_and_fixed_scale(self):
        self.assertEqual(utility(0), 0)
        self.assertEqual(utility(10000), 1)
        self.assertAlmostEqual(regrets({"ivanka": 0, "iva": 200})["ivanka"], .02**5)
        self.assertAlmostEqual(regrets({"ivanka": 9000, "iva": 9900})["ivanka"], .99**5-.9**5)
        self.assertEqual(regrets({"ivanka": 10000, "iva": 9000, "spades": None})["ivanka"], 0)
        self.assertNotIn("spades", regrets({"ivanka": 10000, "spades": None}))

    def test_low_ceiling_small_loss_and_large_ceiling_large_loss(self):
        self.assertEqual(regret_bounds("hard", self.arm(0), {"iva": self.arm(2000)},
                                       multi=False, competitors=("iva",)), [])
        self.assertIn("easy:useful_reconstruction_regret_above_0.10",
                      regret_bounds("easy", self.arm(9000), {"iva": self.arm(9900)},
                                    multi=False, competitors=("iva",)))
        self.assertIn("ram:ivanka_below_70pct_best_ram_efficiency",
                      regret_bounds("ram", self.arm(9000, 200), {"iva": self.arm(9000)},
                                    multi=False, competitors=("iva",)))

    def test_covered_provenance(self):
        a = self.arm(7000)
        self.assertEqual(covered_arm(a, "real"), a)
        a.update(score=9900, score_origin=PHYSICAL_ORIGIN, covered_alignment_score=7000)
        self.assertIsNone(covered_arm(a, "real")["score"])
        a["final_alignment_rescore"] = {"covered": {"score": 7000,
             "score_origin": COVERED_PHYSICAL_ORIGIN, "output_sha256": "a"*64}}
        self.assertEqual(covered_arm(a, "real")["score"], 7000)
        a["covered_alignment_score"] = 8000
        with self.assertRaises(ValueError):
            covered_arm(a, "real")

    def test_pairwise_regret_dominance_uses_signed_utility(self):
        rows = [{"id": "1", "results": {"ivanka": self.arm(9900, 90),
                 "iva": self.arm(9000)}},
                {"id": "2", "results": {"ivanka": self.arm(0, 90),
                 "iva": self.arm(200)}}]
        r = compare_cohort(rows, ("iva",), regret=True)
        self.assertEqual(r["comparisons"]["iva"]["regret_pairs"], 2)
        self.assertEqual(r["per_case"][0]["useful_reconstruction_regret"]["ivanka"], 0)
        self.assertAlmostEqual(r["per_case"][1]["useful_reconstruction_regret"]["ivanka"], .02**5)

    def test_public_regret_recomputed_from_covered_only(self):
        from benchmarks.assembler_bench.public_validation import check_regret
        from benchmarks.reconstruction_regret import METHOD
        run = {"tools": ["ivanka", "iva", "spades"],
               "reconstruction_regret_revision": METHOD,
               "reconstruction_regret_roster": ["ivanka", "iva", "spades"],
               "samples": [{"failures": ["spades"], "score": {"ivanka": 9900, "iva": 8000},
                            "diagnostics": {"ivanka": {"covered_alignment_score": 1000},
                                            "iva": {"covered_alignment_score": 2000}}}]}
        row = run["samples"][0]
        for t, r in regrets({"ivanka": 1000, "iva": 2000}).items():
            row["diagnostics"][t]["useful_reconstruction_regret"] = r
        check_regret(run)
        row["diagnostics"]["ivanka"]["useful_reconstruction_regret"] = 0
        with self.assertRaisesRegex(ValueError, "regret differs"):
            check_regret(run)

    def test_missing_and_unknown_origins_not_interchangeable(self):
        a = self.arm(9000)
        a["score_origin"] = "unknown"
        with self.assertRaises(ValueError):
            covered_arm(a, "real")
        self.assertEqual(regrets({"ivanka": 0, "iva": None}), {"ivanka": 0})
        self.assertEqual(regrets({"ivanka": 100, "other": 10000}), {"ivanka": 0})
