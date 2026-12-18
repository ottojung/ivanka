"""Exact ordering, partial common panels and stage/identity boundaries."""
from fractions import Fraction
import unittest

from benchmarks.performance_tag import DIAGNOSTICS
from benchmarks.qualification_dsl import Panel
from benchmarks.work_diagnostic_validation import compare, measured_cases, stage_scores, summarize


def arm(score, **metrics):
    return {"alignment": Fraction(score), **{k: metrics.get(k) for k in DIAGNOSTICS}}


def item(arms, family="substitutions"):
    return {"family": family, "arms": arms}


def source_row(alias, family="adapter_tails", **updates):
    return {
        "alias": alias, "family": family, "truth_reference": {
            "truth_0": {"length": 1000, "nominal_abundance": 1.0}},
        "failures": [], "score": {"iva": 9000, "ivanka": 10000, "skesa": 10000},
        "truth_recovery": {"iva": {"truth_0": 0.9}},
        "diagnostics": {"iva": {"covered_alignment_score": 8000}},
        **updates,
    }


class DiagnosticValidation(unittest.TestCase):
    def test_exact_order_ties_and_regret(self):
        data = {
            "a": item({"ivanka": arm(100, likelihood=Fraction(1)),
                       "iva": arm(90, likelihood=Fraction(1)),
                       "abyss": arm(80, likelihood=Fraction(2))}),
            "b": item({"ivanka": arm(100, likelihood=Fraction(2)),
                       "iva": arm(50, likelihood=Fraction(1)),
                       "spades": arm(100, likelihood=Fraction(1))}),
            "c": item({"iva": arm(80, likelihood=Fraction(1)),
                       "abyss": arm(80, likelihood=Fraction(1))}),
            "d": item({"ivanka": arm(70, likelihood=Fraction(1)),
                       "spades": arm(100)}),
            "e": item({}),
        }
        result = compare(data, "likelihood")
        self.assertEqual(result["outcomes"], {
            "concordant": 2, "discordant": 1, "truth_tie": 1,
            "metric_tie": 2, "both_tied": 1})
        self.assertEqual(result["pairs"], 7)
        self.assertEqual(result["strict_agreement"], 2/3)
        self.assertEqual(result["measured_arms"], 9)
        self.assertEqual(result["comparable_cases"], 3)
        self.assertEqual(result["any_best_alignment_cases"], 3)
        self.assertEqual(result["all_best_alignment_cases"], 1)
        self.assertEqual(result["worst_case"]["sample"], "b")
        self.assertEqual(result["worst_case"]["worst_tie_regret"], 50)
        self.assertEqual(result["best_tie_regret"]["mean"], 0)
        self.assertEqual(result["worst_tie_regret"]["mean"], 20)

    def test_individual_and_common_six_have_distinct_coverage(self):
        all_metrics = {k: Fraction(1) for k in DIAGNOSTICS}
        data = {"a": item({"ivanka": arm(100, **all_metrics),
                           "iva": arm(90, **all_metrics),
                           "abyss": arm(80, exact_coverage=Fraction(1))}),
                "b": item({"spades": arm(50, likelihood=Fraction(1))}, "low_depth")}
        result = summarize(data)
        self.assertEqual(result["individual"]["exact_coverage"]["pairs"], 3)
        self.assertEqual(result["common_six"]["exact_coverage"]["pairs"], 1)
        self.assertEqual(result["common_six"]["likelihood"]["measured_by_tool"]["spades"], 0)
        self.assertEqual(result["by_family"]["low_depth"]["likelihood"]["comparable_cases"], 0)
        self.assertIsNone(result["by_family"]["low_depth"]["likelihood"]["strict_agreement"])

    def test_exact_small_difference_is_not_a_float_tie(self):
        tiny = Fraction(1, 10**20)
        data = {"a": item({"ivanka": arm(100, exact_coverage=1),
                           "iva": arm(90, exact_coverage=1-tiny)})}
        self.assertEqual(compare(data, "exact_coverage")["outcomes"]["concordant"], 1)

    def test_single_truth_stage_and_candidate_identity_only(self):
        run = {"alignment_revision": "uncovered_whole_seed_max_v1",
               "samples": [source_row("H001"), source_row("H002"),
                           source_row("H003", family="complex_mixture"),
                           source_row("H004", failures=["iva"])]}
        version = {"cases": [
            {"cohort": "synthetic", "canonical_alias": "H001", "outcome": "success",
             "covered_score": 8000, "uncovered_score": 9500},
            {"cohort": "synthetic", "canonical_alias": "H002", "outcome": "success",
             "uncovered_score": 10000, "input_variant": "replacement"},
            {"cohort": "synthetic", "canonical_alias": "H004", "outcome": "success",
             "covered_score": 8000},  # no uncovered fallback
        ]}
        scores = stage_scores(run, version)
        self.assertEqual(set(scores), {"H001", "H002", "H004"})
        self.assertEqual(scores["H001"]["scores"], {"ivanka": 9500, "iva": 9000})
        self.assertEqual(scores["H002"]["scores"], {"iva": 9000})
        self.assertEqual(scores["H004"]["scores"], {})
        panel = Panel.parse({"physical": [], "synthetic": list(scores), "rows": [
            {"id": "H001", "arms": {
                "ivanka": {"status": "success", "metrics": {"continuity": 900}},
                "iva": {"status": "success", "metrics": {"continuity": 800}}}},
            {"id": "H002", "arms": {"iva": {"status": "success"}}}]})
        data = measured_cases(scores, panel)
        self.assertEqual(data["H001"]["arms"]["ivanka"]["alignment"], 9500)
        self.assertIsNone(data["H001"]["arms"]["iva"]["likelihood"])
        self.assertEqual(data["H002"]["arms"]["iva"]["alignment"], 9000)
        self.assertEqual(data["H004"]["arms"], {})
        # A replaced intent 024 parent leaves the panel; it is excluded, not
        # mapped to its replacement input.
        reduced = Panel.parse({"physical": [], "synthetic": ["H001", "H004"], "rows": [
            {"id": "H001", "arms": {"iva": {"status": "success"},
                                    "ivanka": {"status": "success"}}}]})
        with self.assertRaisesRegex(ValueError, "roster differs"):
            measured_cases(scores, reduced)
        self.assertEqual(set(measured_cases(scores, reduced, frozenset({"H002"}))),
                         {"H001", "H004"})
        run["alignment_revision"] = "legacy"
        with self.assertRaisesRegex(ValueError, "canonical uncovered"):
            stage_scores(run, version)

    def test_missing_or_conflicting_truth_evidence(self):
        run = {"alignment_revision": "uncovered_whole_seed_max_v1",
               "samples": [source_row("H001", truth_recovery={})]}
        self.assertEqual(stage_scores(run, {"cases": []})["H001"]["scores"], {})
        run["samples"][0]["truth_recovery"] = {"iva": {"truth_0": 0.1}}
        with self.assertRaisesRegex(ValueError, "known-truth final alignment"):
            stage_scores(run, {"cases": []})
