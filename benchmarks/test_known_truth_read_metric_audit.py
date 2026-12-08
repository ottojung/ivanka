"""Known truth panels compare identical final stages, not hybrid raw scores."""
from copy import deepcopy
import unittest
from unittest.mock import patch

from benchmarks.assembler_bench import known_truth_read_metric_audit as audit


def row():
    return {"alias": "H001", "family": "clonal",
            "truth_reference": {"truth_0": {"length": 100, "nominal_abundance": 1}},
            "score": {"ivanka": 9000, "iva": 8000},
            "truth_recovery": {"ivanka": {"truth_0": .9}, "iva": {"truth_0": .8}},
            "covered_truth_recovery": {"ivanka": {"truth_0": .5}, "iva": {"truth_0": .6}},
            "diagnostics": {"ivanka": {"covered_alignment_score": 5000},
                            "iva": {"covered_alignment_score": 6000}}}


class KnownTruthAuditTests(unittest.TestCase):
    def test_exclude_raw_multi_and_unknown_family(self):
        r = row()
        self.assertEqual(audit.truth_name(r), "truth_0")
        for family in ("equal_strains", "hcv_hiv_15pct", "unknown", None):
            self.assertIsNone(audit.truth_name({**r, "family": family}))
        r["truth_reference"]["truth_1"] = {"length": 100, "nominal_abundance": .5}
        self.assertIsNone(audit.truth_name(r))

    def test_final_stage_truth_consistency(self):
        r = row()
        self.assertEqual(audit.final_truth_score(r, "ivanka", "uncovered", "truth_0"), 9000)
        self.assertEqual(audit.final_truth_score(r, "ivanka", "covered", "truth_0"), 5000)
        self.assertIsNone(audit.final_truth_score(r, "spades", "covered", "truth_0"))
        r["covered_truth_recovery"]["ivanka"]["truth_0"] = .9
        with self.assertRaisesRegex(ValueError, "differs from stage"):
            audit.final_truth_score(r, "ivanka", "covered", "truth_0")

    def test_complete_panel_high_and_low_directions(self):
        a = {"sample": "x", "alignment": 10, "fixed": 2, "molecule_kmer_recall": .9}
        b = {"sample": "x", "alignment": 9, "fixed": 1, "molecule_kmer_recall": .8}
        cases = {"case": {"ivanka": a, "iva": b, "spades": {**a, "sample": "y"},
                          "velvet": {"sample": "x", "alignment": 1, "fixed": 0}}}
        result = audit.summarize_panel(cases, ("fixed", "molecule_kmer_recall"))
        self.assertEqual(result["complete_arms"], 3)
        self.assertEqual(result["eligible_pairs"], 3)
        self.assertEqual(result["comparable_pairs"], 1)
        self.assertEqual(result["incompatible_pairs"], 2)
        self.assertEqual(result["comparisons"]["fixed"]["outcomes"]["reversed"], 1)
        self.assertEqual(result["comparisons"]["molecule_kmer_recall"]["outcomes"]["same"], 1)

    def test_canonical_selection_and_no_mutation(self):
        r = row()
        run = {"cohort": "synthetic", "expected_sample_count": 464,
               "alignment_revision": "uncovered_whole_seed_max_v1", "samples": [r]}
        report = {"runs": [run, {**run, "cohort": "combined"}]}
        before = deepcopy(report)
        data = {"synthetic": {s: {"H001": {"ivanka": {"sample": "x", "fixed": 3},
                                           "iva": {"sample": "x", "fixed": 2}}}
                              for s in audit.exact.STAGES}}
        with patch.object(audit.lc, "stages", return_value=data):
            patches = [patch.object(m, "validate_report") for m, _ in audit.FAMILIES]
            for p in patches:
                self.enterContext(p)
            result = audit.summarize(report)
        self.assertEqual(result["eligible_single_scoring_truth_cases"], 1)
        self.assertFalse(result["qualification_claim"])
        self.assertEqual(result["stages"]["covered"]["individual_panels"]["fixed"]
                         ["comparisons"]["fixed"]["outcomes"]["same"], 1)
        self.assertEqual(result["stages"]["uncovered"]["individual_panels"]["fixed"]
                         ["comparisons"]["fixed"]["outcomes"]["reversed"], 1)
        self.assertEqual(report, before)


class SelectionRegretTests(unittest.TestCase):
    def test_tie_bounds_and_sample_exclusion(self):
        panel={
            "tie":{"a":{"sample":"x","alignment":100,"fixed":1},
                   "b":{"sample":"x","alignment":90,"fixed":1},
                   "c":{"sample":"x","alignment":50,"fixed":2}},
            "loss":{"a":{"sample":"x","alignment":100,"fixed":2},
                    "b":{"sample":"x","alignment":60,"fixed":1}},
            "flat":{"a":{"sample":"x","alignment":10,"fixed":1},
                    "b":{"sample":"x","alignment":10,"fixed":2}},
            "incompatible":{"a":{"sample":"x","alignment":100,"fixed":1},
                            "b":{"sample":"y","alignment":0,"fixed":2}},
            "single":{"a":{"sample":"x","alignment":100,"fixed":1}}}
        r=audit.selection_regret(panel,"fixed")
        self.assertEqual(r["eligible_cases"],4)
        self.assertEqual(r["incompatible_cases"],1)
        self.assertEqual(r["comparable_cases"],3)
        self.assertEqual(r["cases_with_alignment_spread"],2)
        self.assertEqual(r["tied_metric_best_cases"],1)
        self.assertEqual(r["any_best_alignment_cases"],2)
        self.assertEqual(r["all_best_alignment_cases"],1)
        self.assertEqual(r["best_tie_resolution_regret"]["mean"],40/3)
        self.assertEqual(r["worst_tie_resolution_regret"]["mean"],50/3)
        empty=audit.selection_regret({},"fixed")
        self.assertIsNone(empty["best_tie_resolution_regret"]["mean"])

    def test_support_direction_and_same_complete_panel(self):
        arms={"a":{"sample":"x","alignment":100,"fixed":1,"molecule_kmer_recall":.3},
              "b":{"sample":"x","alignment":80,"fixed":2,"molecule_kmer_recall":.9},
              "c":{"sample":"x","alignment":200,"fixed":0}}
        r=audit.summarize_panel({"case":arms},("fixed","molecule_kmer_recall"))
        self.assertEqual(r["complete_arms"],2)
        self.assertEqual(r["selection_regret"]["fixed"]["worst_tie_resolution_regret"]["mean"],0)
        self.assertEqual(r["selection_regret"]["molecule_kmer_recall"]
                         ["worst_tie_resolution_regret"]["mean"],20)
