#!/usr/bin/env python3
"""Focused tests for analyze_design's original-vs-revised check evaluation."""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import analyze_design as ad
import bounded_stitcher as bs

CURVE = json.loads((HERE / "inputs" / "stitcher-scaling.json").read_text())

# The failures established against the design's original rule.
EXPECTED_ORIG_FAILURES = {
    "stage0_never_lowers_conservative_default",
    "censored_fallback_not_below_observed_lower_bound",
    "stage0_measurement_actually_shapes_H",
    "T_derived_from_stage0",
    "stage0_as_bound_not_censoring",
    "A_headroom_claim",
    "peak_monotone_in_contigs",
    "host_P_bounds_container_need",
    "stage0_input_bound_to_pilot_input",
}
PARAMETER_RULE_FIXES = {
    "stage0_never_lowers_conservative_default",
    "censored_fallback_not_below_observed_lower_bound",
    "T_derived_from_stage0",
    "stage0_as_bound_not_censoring",
}
INTRINSIC = {
    "stage0_measurement_actually_shapes_H",
    "peak_monotone_in_contigs",
    "host_P_bounds_container_need",
}
EXACT = (6_451_040_256, 22_914_629_632, 2685.2)


class AnalyzeDesignTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.result = ad.analyze(CURVE)
        cls.orig = {c["check"]: c["holds"] for c in cls.result["checks"]}
        cls.revised = {c["check"]: c for c in cls.result["revised_checks"]}

    def test_original_rule_reproduces_the_established_failures(self):
        self.assertEqual({n for n, holds in self.orig.items() if not holds},
                         EXPECTED_ORIG_FAILURES)
        self.assertEqual(len(self.orig), 11)

    def test_revised_rule_fixes_every_parameter_rule_failure(self):
        for name in PARAMETER_RULE_FIXES:
            with self.subTest(check=name):
                self.assertIn(name, EXPECTED_ORIG_FAILURES)
                self.assertIs(self.revised[name]["holds"], True)

    def test_revised_rule_has_no_remaining_hard_failure(self):
        self.assertEqual([n for n, c in self.revised.items() if c["holds"] is False], [])

    def test_intrinsic_checks_are_classified_not_silently_passed(self):
        for name in INTRINSIC:
            with self.subTest(check=name):
                self.assertIsNone(self.revised[name]["holds"])
                self.assertEqual(self.revised[name]["class"],
                                 "data property" if name == "peak_monotone_in_contigs"
                                 else "intrinsic lower bound")

    def test_protocol_gate_is_implemented(self):
        self.assertIs(self.revised["stage0_input_bound_to_pilot_input"]["holds"], True)
        self.assertTrue(hasattr(bs, "verify_input_identity"))

    def test_revised_H_dominates_recorded_container_need(self):
        # The recorded peak is censored at the 4 GB cap, so only "> cap" is
        # proved; the revised floor is 1.99997x it (displayed as 2.00x).
        for row in self.result["rows"]:
            with self.subTest(point=row["name"]):
                self.assertGreater(row["corrected"]["H"], ad.FAILED_CGROUP_PEAK)
                self.assertGreaterEqual(
                    row["corrected"]["H"] / ad.FAILED_CGROUP_PEAK, 1.99)

    def test_revised_profile_matches_the_implementation(self):
        for row in CURVE:
            with self.subTest(point=row["name"]):
                profile = bs.derive_profile(
                    row["sampled_tree_peak_rss_bytes"],
                    row.get("sampled_tree_peak_vsz_bytes"),
                    float(row["elapsed_seconds"]), rule="corrected")
                evaluated = ad.corrected_rule(
                    row["sampled_tree_peak_rss_bytes"],
                    row.get("sampled_tree_peak_vsz_bytes"),
                    float(row["elapsed_seconds"]))
                self.assertEqual(
                    (evaluated["H"], evaluated["W"], evaluated["A"], evaluated["T"]),
                    (profile.hard_limit, profile.soft_limit,
                     profile.address_space, profile.wall_seconds))

    def test_exact_input_profile_is_pinned(self):
        evaluated = ad.corrected_rule(*EXACT)
        self.assertEqual(
            (evaluated["H"], evaluated["W"], evaluated["A"], evaluated["T"]),
            (8_063_800_320, 7_257_420_288, 27_497_555_559, 3854))
        self.assertEqual(evaluated["effective_watchdog_T"],
                         bs.WATCHDOG_WALL_CLAMP_SECONDS)

    def test_revised_verdict_partitions_the_checks(self):
        verdict = self.result["verdict"]["revised_rule"]
        self.assertEqual(
            set(verdict["fixed"]),
            PARAMETER_RULE_FIXES | {"A_headroom_claim",
                                    "stage0_input_bound_to_pilot_input"},
        )
        self.assertEqual(set(verdict["classified_not_proved"]), INTRINSIC)
        self.assertEqual(verdict["still_failing"], [])

    def test_output_is_json_serialisable(self):
        json.dumps(self.result)


if __name__ == "__main__":
    unittest.main(verbosity=2)
