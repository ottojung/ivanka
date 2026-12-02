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
        self.assertAlmostEqual(regrets({"ivanka": 10000, "iva": 9000, "spades": None})["ivanka"], .9**5 - 1)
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

    def test_pairwise_dominance_uses_actual_signed_regrets(self):
        rows = [{"id": "1", "results": {"ivanka": self.arm(9900, 90),
                 "iva": self.arm(9000)}},
                {"id": "2", "results": {"ivanka": self.arm(0, 90),
                 "iva": self.arm(200)}}]
        r = compare_cohort(rows, ("iva",), regret=True)
        self.assertEqual(r["comparisons"]["iva"]["regret_pairs"], 2)
        self.assertAlmostEqual(r["per_case"][0]["useful_reconstruction_regret"]["ivanka"], .9**5-.99**5)
        expected = (.99**5-.9**5) - .02**5
        self.assertAlmostEqual(r["comparisons"]["iva"]["regret_psi"]["psi1"], expected)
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
        self.assertEqual(regrets({"ivanka": 0, "iva": None}), {})
        self.assertEqual(regrets({"ivanka": 100, "other": 10000}), {})

    def test_unique_winner_runner_up_and_ties(self):
        scores = {"ivanka": 10000, "iva": 9000, "spades": 8000}
        result = regrets(scores)
        self.assertAlmostEqual(result["ivanka"], .9**5-1)
        self.assertAlmostEqual(result["iva"], 1-.9**5)
        self.assertAlmostEqual(result["spades"], 1-.8**5)
        self.assertEqual(regrets(dict(scores, iva=10000))["ivanka"], 0)
        self.assertEqual(regrets(dict(scores, iva=10000))["iva"], 0)
        self.assertEqual(regrets({"ivanka": 0, "iva": 0}), {"ivanka": 0, "iva": 0})
        self.assertEqual(regrets({}), {})
        self.assertEqual(regrets(scores, roster=("iva", "spades")),
                         {"iva": .8**5-.9**5, "spades": .9**5-.8**5})

    def test_winning_margin_is_continuous_optimization_target(self):
        margins = [regrets({"ivanka": q, "iva": 9000, "spades": 8000})["ivanka"]
                   for q in (8000, 9000, 9100, 9900, 10000)]
        self.assertTrue(all(a > b for a, b in zip(margins, margins[1:])))
        self.assertEqual(margins[1], 0)
        self.assertLess(margins[-1], 0)

    def test_only_two_observed_arms_double_pairwise_margin(self):
        rows = [{"id": "a", "results": {"ivanka": self.arm(10000),
                 "iva": self.arm(9000), "spades": self.arm(8000)}},
                {"id": "b", "results": {"ivanka": self.arm(8000),
                 "iva": self.arm(9000), "spades": self.arm(10000)}}]
        r = compare_cohort(rows, ("iva", "spades"), regret=True)
        # First case Ivanka is the winner; second both are below SPAdes.
        expected = (2*(1-.9**5) + .8**5-.9**5)/2
        self.assertAlmostEqual(r["comparisons"]["iva"]["regret_psi"]["psi1"], expected)

    def test_no_other_observation_does_not_create_zero_regret(self):
        self.assertEqual(regret_bounds("solo", self.arm(10000), {},
                                       multi=False, competitors=("iva",)), [])
        r = compare_cohort([{"id": "solo", "results": {"ivanka": self.arm(10000)}}],
                           ("iva",), regret=True)
        self.assertEqual(r["per_case"][0]["useful_reconstruction_regret"], {})
        self.assertEqual(r["comparisons"]["iva"]["regret_pairs"], 0)

    def test_public_refresh_removes_stale_v1_and_failed_scores(self):
        from benchmarks.assembler_bench.uncovered_publication import refresh_regret
        from benchmarks.assembler_bench.public_validation import check_regret
        from benchmarks.assembler_bench.public_case_metrics import validate_sample
        tools = ["ivanka", "iva", "spades"]
        row = {"failures": ["spades"], "diagnostics": {
            "ivanka": {"covered_alignment_score": 10000, "useful_reconstruction_regret": 0},
            "iva": {"covered_alignment_score": 9000},
            "spades": {"covered_alignment_score": 11000, "useful_reconstruction_regret": 0}},
            "exact_profiles": {}}
        run = {"tools": tools, "samples": [row]}
        refresh_regret(run)
        self.assertAlmostEqual(row["diagnostics"]["ivanka"]["useful_reconstruction_regret"], .9**5-1)
        self.assertNotIn("useful_reconstruction_regret", row["diagnostics"]["spades"])
        check_regret(run)
        validate_sample(row, tools)
        row["diagnostics"]["ivanka"]["covered_alignment_score"] = -1
        with self.assertRaises(ValueError):
            validate_sample(row, tools)
        row["diagnostics"]["ivanka"]["covered_alignment_score"] = 10000
        row["failures"].append("iva")
        refresh_regret(run)
        check_regret(run)
        self.assertNotIn("useful_reconstruction_regret", row["diagnostics"]["ivanka"])


    def test_optimization_summary_keeps_negative_and_missing_separate(self):
        from benchmarks.reconstruction_regret import summarize_candidate, METHOD
        report = summarize_candidate([
            {"useful_reconstruction_regret": {"ivanka": -.25}},
            {"useful_reconstruction_regret": {"ivanka": 0}},
            {"useful_reconstruction_regret": {"ivanka": .125}},
            {"useful_reconstruction_regret": {}}])
        self.assertEqual(report, {"revision": METHOD, "observed": 3, "cases": 4,
                                  "mean": -.125/3, "negative": 1, "zero": 1, "positive": 1})
        self.assertIsNone(summarize_candidate([{}])["mean"])
