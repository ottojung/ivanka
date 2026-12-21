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


class V3JunctionPanelTests(unittest.TestCase):
    def _audit(self, continuity_values):
        r = row()
        r[audit.continuity.KEY] = continuity_values
        run = {"cohort": "synthetic", "expected_sample_count": 464,
               "alignment_revision": "uncovered_whole_seed_max_v1",
               "samples": [r]}
        report = {"runs": [run]}
        data = {"synthetic": {s: {"H001": {"ivanka": {"sample": "x", "fixed": 3},
                                           "iva": {"sample": "x", "fixed": 2}}}
                              for s in audit.exact.STAGES}}
        with patch.object(audit.lc, "stages", return_value=data):
            patches = [patch.object(m, "validate_report") for m, _ in audit.FAMILIES]
            for p in patches:
                self.enterContext(p)
            return audit.summarize(report)

    def test_v3_junction_panel_is_additive_and_missing_is_not_zero(self):
        # A retained version 2 proof has no junction key: it is missing from
        # the version 3 panel, never a measured zero, and the existing
        # version 2 panels keep both arms.
        result = self._audit({
            "ivanka": {"uncovered": {"values": {"junction_supported_fraction": .5}}},
            "iva": {"uncovered": {"values": {}}}})
        uncovered = result["stages"]["uncovered"]
        v3 = uncovered["individual_panels"]["junction_supported_fraction"]
        self.assertEqual(v3["complete_arms"], 1)
        self.assertEqual(v3["comparisons"]["junction_supported_fraction"]
                         ["outcomes"]["left_tie"], 0)
        self.assertEqual(uncovered["individual_panels"]["fixed"]["complete_arms"], 2)
        self.assertEqual(uncovered["common_all_panel"]["required_metrics"],
                         ["alignment", *audit.LIKELIHOOD, *audit.SUPPORT])
        self.assertNotIn("junction_supported_fraction",
                         uncovered["common_all_panel"]["required_metrics"])
        covered = result["stages"]["covered"]
        self.assertEqual(covered["individual_panels"]
                         ["junction_supported_fraction"]["complete_arms"], 0)

    def test_v3_junction_is_higher_better_in_regret(self):
        # Higher junction support is better even when it disagrees with the
        # truth alignment: the metric-optimal arm is the .9 arm at alignment
        # 80, so the worst tie-resolution regret is 20 points.
        result = self._audit({
            "ivanka": {"uncovered": {"values": {"junction_supported_fraction": .3}}},
            "iva": {"uncovered": {"values": {"junction_supported_fraction": .9}}}})
        arms = {"ivanka": {"sample": "x", "alignment": 100,
                           "junction_supported_fraction": .3},
                "iva": {"sample": "x", "alignment": 80,
                        "junction_supported_fraction": .9}}
        regret = audit.selection_regret({"case": arms}, "junction_supported_fraction")
        self.assertEqual(regret["worst_tie_resolution_regret"]["mean"], 20)
        reported = result["stages"]["uncovered"]["individual_panels"][
            "junction_supported_fraction"]["selection_regret"][
                "junction_supported_fraction"]
        # The signed final alignment differs by 1000 points in this fixture;
        # the single junction-optimal arm is the lower-alignment one.
        self.assertEqual(reported["best_tie_resolution_regret"]["mean"], 1000)


class V3PairedPanelTests(unittest.TestCase):
    def _audit(self, v2_values=None, v3_values=None):
        r = row()
        if v2_values is not None:
            r[audit.paired.KEY] = v2_values
        if v3_values is not None:
            r[audit.paired.V3_KEY] = v3_values
        run = {"cohort": "synthetic", "expected_sample_count": 464,
               "alignment_revision": "uncovered_whole_seed_max_v1",
               "samples": [r]}
        report = {"runs": [run]}
        data = {"synthetic": {s: {"H001": {"ivanka": {"sample": "x", "fixed": 3},
                                           "iva": {"sample": "x", "fixed": 2}}}
                              for s in audit.exact.STAGES}}
        with patch.object(audit.lc, "stages", return_value=data):
            patches = [patch.object(m, "validate_report") for m, _ in audit.FAMILIES]
            for p in patches:
                self.enterContext(p)
            return audit.summarize(report)

    def test_v3_paired_panel_is_additive_and_reads_its_own_slot(self):
        # The version 3 paired proof lives in its own evidence slot. Its
        # joint-placement value is audited under a distinct panel name and
        # never overwrites the version 2 joint-placement panel: the two
        # slots order the same arms in opposite directions here.
        result = self._audit(
            v2_values={"ivanka": {"uncovered": {"values": {"joint_placement_fraction": .25}}},
                       "iva": {"uncovered": {"values": {"joint_placement_fraction": .75}}}},
            v3_values={"ivanka": {"uncovered": {"values": {"joint_placement_fraction": .5}}},
                       "iva": {"uncovered": {"values": {"joint_placement_fraction": .25}}}})
        uncovered = result["stages"]["uncovered"]
        v2 = uncovered["individual_panels"]["joint_placement_fraction"]
        v3 = uncovered["individual_panels"]["v3_joint_placement_fraction"]
        self.assertEqual(v2["complete_arms"], 2)
        self.assertEqual(v2["comparisons"]["joint_placement_fraction"]
                         ["outcomes"]["reversed"], 1)
        self.assertEqual(v3["complete_arms"], 2)
        self.assertEqual(v3["comparisons"]["v3_joint_placement_fraction"]
                         ["outcomes"]["same"], 1)
        # Existing common panels keep their membership; the new slot gets its
        # own common panel instead of changing the junction panel.
        self.assertEqual(uncovered["common_v3_support_panel"]["required_metrics"],
                         ["alignment", "junction_supported_fraction"])
        self.assertEqual(uncovered["common_v3_paired_support_panel"]
                         ["required_metrics"], ["alignment", "v3_joint_placement_fraction"])
        covered = result["stages"]["covered"]
        self.assertEqual(covered["individual_panels"]
                         ["v3_joint_placement_fraction"]["complete_arms"], 0)

    def test_v3_paired_key_stays_out_of_common_support_panels(self):
        # The version 3 paired value is audited in its own common panel. It
        # must not join the version 2 or version 3 support tuples: that
        # one-line change would silently alter those panels' membership and
        # numbers. Both the declared tuples and the summarized panels are
        # pinned so the intent, not only today's data, is checked.
        key = audit.V3_PAIRED_SUPPORT[0]
        self.assertNotIn(key, audit.SUPPORT)
        self.assertNotIn(key, audit.V3_SUPPORT)
        result = self._audit(
            v2_values={"ivanka": {"uncovered": {"values": {"joint_placement_fraction": .25}}}},
            v3_values={"ivanka": {"uncovered": {"values": {"joint_placement_fraction": .5}}}})
        uncovered = result["stages"]["uncovered"]
        self.assertNotIn(key, uncovered["common_support_panel"]["required_metrics"])
        self.assertNotIn(key, uncovered["common_all_panel"]["required_metrics"])
        # The version 3 support panel keeps only its junction key; the
        # paired key lives in its own panel.
        self.assertEqual(uncovered["common_v3_support_panel"]["required_metrics"],
                         ["alignment", *audit.V3_SUPPORT])
        self.assertEqual(uncovered["common_v3_paired_support_panel"]["required_metrics"],
                         ["alignment", *audit.V3_PAIRED_SUPPORT])

    def test_v3_paired_absent_or_non_numeric_is_missing_not_zero(self):
        # No version 3 slot at all, a proof without the key, and a non-numeric
        # value are all missing evidence; none becomes a measured zero.
        absent = self._audit()
        self.assertEqual(absent["stages"]["uncovered"]["individual_panels"]
                         ["v3_joint_placement_fraction"]["complete_arms"], 0)
        for values in ({}, {"joint_placement_fraction": None},
                       {"joint_placement_fraction": "0"}):
            result = self._audit(
                v3_values={"ivanka": {"uncovered": {"values": values}}})
            self.assertEqual(result["stages"]["uncovered"]["individual_panels"]
                             ["v3_joint_placement_fraction"]["complete_arms"], 0)

    def test_v3_paired_measured_zero_is_not_missing(self):
        result = self._audit(
            v3_values={"ivanka": {"uncovered": {"values": {"joint_placement_fraction": 0.0}}}})
        panel = result["stages"]["uncovered"]["individual_panels"][
            "v3_joint_placement_fraction"]
        self.assertEqual(panel["complete_arms"], 1)

    def test_v3_paired_is_higher_better_in_regret(self):
        # Higher joint placement is better even when it disagrees with the
        # truth alignment: the metric-optimal arm is the .9 arm at alignment
        # 80, so the worst tie-resolution regret is 20 points.
        result = self._audit(
            v3_values={"ivanka": {"uncovered": {"values": {"joint_placement_fraction": .3}}},
                       "iva": {"uncovered": {"values": {"joint_placement_fraction": .9}}}})
        arms = {"ivanka": {"sample": "x", "alignment": 100,
                           "v3_joint_placement_fraction": .3},
                "iva": {"sample": "x", "alignment": 80,
                        "v3_joint_placement_fraction": .9}}
        regret = audit.selection_regret({"case": arms}, "v3_joint_placement_fraction")
        self.assertEqual(regret["worst_tie_resolution_regret"]["mean"], 20)
        reported = result["stages"]["uncovered"]["individual_panels"][
            "v3_joint_placement_fraction"]["selection_regret"][
                "v3_joint_placement_fraction"]
        self.assertEqual(reported["best_tie_resolution_regret"]["mean"], 1000)


class ComponentSupportPanelTests(unittest.TestCase):
    def _audit(self, continuity_values=None, paired_values=None):
        r = row()
        if continuity_values is not None:
            r[audit.continuity.KEY] = continuity_values
        if paired_values is not None:
            r[audit.paired.KEY] = paired_values
        run = {"cohort": "synthetic", "expected_sample_count": 464,
               "alignment_revision": "uncovered_whole_seed_max_v1",
               "samples": [r]}
        report = {"runs": [run]}
        data = {"synthetic": {s: {"H001": {"ivanka": {"sample": "x", "fixed": 3},
                                           "iva": {"sample": "x", "fixed": 2}}}
                              for s in audit.exact.STAGES}}
        with patch.object(audit.lc, "stages", return_value=data):
            patches = [patch.object(m, "validate_report") for m, _ in audit.FAMILIES]
            for p in patches:
                self.enterContext(p)
            return audit.summarize(report)

    def test_continuity_component_panels_are_additive(self):
        # The existing common support panel keeps exactly its version 2
        # membership; the component lengths get their own panel.
        result = self._audit(continuity_values={
            "ivanka": {"uncovered": {"values": {
                "assembly_supported_fraction": .5,
                "nonredundant_supported_nt": 40,
                "longest_supported_segment_nt": 20,
                "read_word_covered_fraction": .25}}},
            "iva": {"uncovered": {"values": {
                "assembly_supported_fraction": .75,
                "nonredundant_supported_nt": 80,
                "longest_supported_segment_nt": 60,
                "read_word_covered_fraction": .5}}}})
        uncovered = result["stages"]["uncovered"]
        self.assertEqual(uncovered["common_support_panel"]["required_metrics"],
                         ["alignment", *audit.SUPPORT])
        self.assertEqual(uncovered["common_continuity_support_panel"]
                         ["required_metrics"],
                         ["alignment", *audit.CONTINUITY_SUPPORT])
        for key in audit.CONTINUITY_SUPPORT:
            with self.subTest(key=key):
                self.assertEqual(uncovered["individual_panels"][key]
                                 ["complete_arms"], 2)
        # Covered stage has no retained continuity proof in this fixture.
        self.assertEqual(result["stages"]["covered"]["individual_panels"]
                         ["nonredundant_supported_nt"]["complete_arms"], 0)

    def test_continuity_component_missing_is_not_zero(self):
        result = self._audit(continuity_values={
            "ivanka": {"uncovered": {"values": {"assembly_supported_fraction": .5}}}})
        uncovered = result["stages"]["uncovered"]
        for key in audit.CONTINUITY_SUPPORT:
            with self.subTest(key=key):
                self.assertEqual(uncovered["individual_panels"][key]
                                 ["complete_arms"], 0)
        self.assertEqual(uncovered["individual_panels"]
                         ["assembly_supported_fraction"]["complete_arms"], 1)

    def test_paired_component_panels_are_additive(self):
        result = self._audit(paired_values={
            "ivanka": {"uncovered": {"values": {
                "joint_placement_fraction": .5, "unique_placement_fraction": .25,
                "ambiguous_placement_fraction": .25,
                "mate_concordant_fraction": .75}}},
            "iva": {"uncovered": {"values": {
                "joint_placement_fraction": .5, "unique_placement_fraction": .5,
                "ambiguous_placement_fraction": 0.0,
                "mate_concordant_fraction": .5}}}})
        uncovered = result["stages"]["uncovered"]
        self.assertEqual(uncovered["common_support_panel"]["required_metrics"],
                         ["alignment", *audit.SUPPORT])
        self.assertEqual(uncovered["common_paired_support_panel"]
                         ["required_metrics"],
                         ["alignment", *audit.PAIRED_SUPPORT])
        for key in audit.PAIRED_SUPPORT:
            with self.subTest(key=key):
                self.assertEqual(uncovered["individual_panels"][key]
                                 ["complete_arms"], 2)

    def test_ambiguous_placement_is_lower_better_in_regret(self):
        # Ambiguous placements are worse when higher, so the metric-optimal
        # arm is the low-ambiguity arm even though its alignment is lower.
        self.assertNotIn("ambiguous_placement_fraction", audit.HIGHER)
        arms = {"a": {"sample": "x", "alignment": 100,
                      "ambiguous_placement_fraction": .5},
                "b": {"sample": "x", "alignment": 80,
                      "ambiguous_placement_fraction": 0.0}}
        regret = audit.selection_regret({"case": arms}, "ambiguous_placement_fraction")
        self.assertEqual(regret["best_tie_resolution_regret"]["mean"], 20)
        self.assertEqual(regret["worst_tie_resolution_regret"]["mean"], 20)
        result = self._audit(paired_values={
            "ivanka": {"uncovered": {"values": {
                "joint_placement_fraction": .5, "unique_placement_fraction": 0.0,
                "ambiguous_placement_fraction": .5,
                "mate_concordant_fraction": .5}}},
            "iva": {"uncovered": {"values": {
                "joint_placement_fraction": .5, "unique_placement_fraction": .5,
                "ambiguous_placement_fraction": 0.0,
                "mate_concordant_fraction": .5}}}})
        reported = result["stages"]["uncovered"]["individual_panels"][
            "ambiguous_placement_fraction"]["selection_regret"][
                "ambiguous_placement_fraction"]
        # Iva has the lower ambiguity but the lower truth alignment.
        self.assertEqual(reported["best_tie_resolution_regret"]["mean"], 1000)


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
