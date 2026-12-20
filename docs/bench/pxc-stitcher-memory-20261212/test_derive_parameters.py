#!/usr/bin/env python3
"""Focused tests for derive_parameters.py's exact arithmetic and verdicts."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

import bounded_stitcher as bs
import derive_parameters as dp

HERE = Path(__file__).resolve().parent
CURVE = HERE / "inputs" / "stitcher-scaling.json"
MEASURE = HERE / "stage0-attempt3" / "measure.json"
JOURNAL = HERE / "stage0-attempt3" / "status.jsonl"
ARM_WALL = HERE / "inputs" / "px-penguin-wall-times.json"


def curve_row(name, contigs, rss, seconds, exit_code=0, vsz=None):
    row = {
        "name": name, "contigs": contigs, "bases": contigs * 1000,
        "exit_code": exit_code, "elapsed_seconds": seconds,
        "sampled_tree_peak_rss_bytes": rss,
    }
    if vsz is not None:
        row["sampled_tree_peak_vsz_bytes"] = vsz
    return row


def tiny_inputs():
    curve = [
        curve_row("stitcher-20", 20, 100, 1.0, vsz=10_282_639_360),
        curve_row("stitcher-50", 50, 150, 2.0),
        curve_row("stitcher-full", 100, 120, 3.0),
    ]
    exact = {"peak_rss": 250, "peak_vsz": 22_914_629_632, "stage0_seconds": 4.0,
             "contigs": 101}
    journal = [(0.0, 100), (0.25, 150), (0.5, 300), (1.0, 320), (2.0, 330)]
    arm = {"successes": 3, "failures": 1,
           "success_seconds": {"max": 10.0, "p90": 9.0, "median": 5.0}}
    return curve, exact, journal, arm


class ArithmeticTests(unittest.TestCase):
    def test_ceil_div_is_exact(self):
        self.assertEqual(dp.ceil_div(10, 3), 4)
        self.assertEqual(dp.ceil_div(9, 3), 3)
        self.assertEqual(dp.ceil_div(0, 5), 0)
        with self.assertRaises(ValueError):
            dp.ceil_div(1, 0)

    def test_max_window_growth_known_series(self):
        samples = [(0.0, 100), (0.5, 200), (1.0, 150), (2.0, 400)]
        got = dp.max_window_growth(samples, 1.0)
        # At t=2.0 the oldest in-window sample is t=1.0 (150): 400-150 = 250.
        self.assertEqual(got["max_growth_bytes"], 250)
        self.assertEqual(got["span"]["from_seconds"], 1.0)
        self.assertEqual(got["span"]["to_seconds"], 2.0)

    def test_max_window_growth_boundary_is_inclusive(self):
        samples = [(0.0, 10), (0.5, 30)]
        self.assertEqual(dp.max_window_growth(samples, 0.5)["max_growth_bytes"], 20)
        self.assertEqual(dp.max_window_growth(samples, 0.499)["max_growth_bytes"], 0)

    def test_max_window_growth_rejects_bad_window(self):
        with self.assertRaises(ValueError):
            dp.max_window_growth([(0.0, 1)], 0)


class WallInfeasibilityTests(unittest.TestCase):
    def test_feasible_when_measurement_fits(self):
        got = dp.wall_infeasibility(1000.0, 2400)
        self.assertEqual(got["min_sound_seconds"], 1001)
        self.assertTrue(got["feasible"])
        self.assertEqual(got["deficit_seconds"], 0)

    def test_exact_input_is_infeasible(self):
        got = dp.wall_infeasibility(2685.2, 2400)
        self.assertEqual(got["min_sound_seconds"], 2686)
        self.assertEqual(got["max_realizable_seconds"], 2400)
        self.assertFalse(got["feasible"])
        self.assertEqual(got["deficit_seconds"], 286)
        self.assertEqual(got["interval"], "empty")

    def test_integer_measurement_stays_conservative(self):
        # The runner trips only on elapsed > T, but floor(S0)+1 is used, so an
        # exact integer boundary is never treated as covered.
        got = dp.wall_infeasibility(2400.0, 2400)
        self.assertEqual(got["min_sound_seconds"], 2401)
        self.assertFalse(got["feasible"])

    def test_rejects_negative_measurement(self):
        with self.assertRaises(ValueError):
            dp.wall_infeasibility(-1.0, 2400)


class DerivationTests(unittest.TestCase):
    def test_curve_is_falsified_by_the_exact_input(self):
        curve, exact, journal, arm = tiny_inputs()
        record = dp.derive(curve, exact, journal, arm)
        checks = {row["check"]: row["holds"] for row in record["checks"]}
        self.assertFalse(checks["H.curve_1.25x_covers_exact_host_peak"])
        self.assertFalse(checks["H.contig_count_predicts_peak"])
        self.assertFalse(checks["A.curve_A_covers_exact_vsz"])

    def test_wall_contradiction_is_reported(self):
        curve, exact, journal, arm = tiny_inputs()
        exact["stage0_seconds"] = 2685.2
        record = dp.derive(curve, exact, journal, arm)
        self.assertEqual(record["verdict"]["T"], "infeasible_under_deployed_watchdog")
        self.assertEqual(record["verdict"]["design_as_a_whole"], "infeasible")
        self.assertIn("T.sound_T_is_realizable", record["verdict"]["failing_checks"])
        self.assertEqual(record["bounds"]["T"]["min_sound_seconds"], 2686)
        self.assertEqual(record["bounds"]["T"]["max_realizable_seconds"], 2400)

    def test_w_rule_is_not_selected_by_the_data(self):
        curve, exact, journal, arm = tiny_inputs()
        record = dp.derive(curve, exact, journal, arm)
        checks = {row["check"]: row["holds"] for row in record["checks"]}
        self.assertFalse(checks["W.rule_is_data_derived"])
        self.assertTrue(checks["W.exceeds_exact_host_peak"])
        # 0.5 s window from t=0.0 (100 B) to t=0.5 (300 B).
        self.assertEqual(record["bounds"]["W"]["sampling_separation_required"], 200)

    def test_arm_failure_share_is_recorded(self):
        curve, exact, journal, arm = tiny_inputs()
        record = dp.derive(curve, exact, journal, arm)
        self.assertEqual(record["measured"]["arm_wall_times"]["failure_share"], 0.25)

    def test_rss_ceiling_is_independent_of_the_wall(self):
        curve, exact, journal, arm = tiny_inputs()
        exact["peak_rss"] = 5_000_000_000
        record = dp.derive(curve, exact, journal, arm)
        self.assertEqual(record["verdict"]["T"], "feasible")
        self.assertEqual(record["verdict"]["RSS_ceiling"],
                         "infeasible_under_deployed_watchdog")
        self.assertEqual(record["verdict"]["design_as_a_whole"], "infeasible")


class RealEvidenceRegressionTests(unittest.TestCase):
    """Pin the record to the retained evidence, not to a remembered number."""

    @classmethod
    def setUpClass(cls):
        measure = json.loads(MEASURE.read_text())
        exact = {
            "peak_rss": int(measure["sampled_tree_peak_rss_bytes"]),
            "peak_vsz": int(measure["sampled_tree_peak_vsz_bytes"]),
            "stage0_seconds": float(measure["elapsed_seconds"]),
            "contigs": 544,
        }
        cls.record = dp.derive(
            dp.load_curve(CURVE), exact, dp.load_journal(JOURNAL),
            json.loads(ARM_WALL.read_text()),
        )

    def test_exact_profile_values(self):
        profile = self.record["profiles"]["corrected"]
        self.assertEqual(profile["hard_limit"], 8_063_800_320)
        self.assertEqual(profile["soft_limit"], 7_257_420_288)
        self.assertEqual(profile["address_space"], 27_497_555_559)
        self.assertEqual(profile["wall_seconds"], 3_854)

    def test_projection_is_the_exact_integer_ceiling(self):
        self.assertEqual(self.record["bounds"]["H"]["assumed_projection"], 9_873_097_272)

    def test_cap_projection_band_fits_one_interval_not_two(self):
        checks = {row["check"]: row["holds"] for row in self.record["checks"]}
        self.assertTrue(checks["H.cap_minus_projection_covers_one_interval"])
        self.assertFalse(checks["H.cap_minus_projection_covers_two_intervals"])

    def test_10GB_cap_covers_H_projection_but_not_W(self):
        checks = {row["check"]: row for row in self.record["checks"]}
        projection = self.record["bounds"]["H"]["assumed_projection"]
        cap = 10_000_000_000
        self.assertTrue(checks["H.cap_covers_assumed_container_projection"]["holds"])
        self.assertFalse(
            checks["W.at_10GB_cap_covers_assumed_container_projection"]["holds"])
        self.assertFalse(
            checks["H.required_for_W_to_cover_assumed_container_projection"]["holds"])
        # floor(0.9*H) >= projection exactly at H = ceil(10*projection/9).
        h_for_w = -(-projection * 10 // 9)
        self.assertEqual(h_for_w, 10_970_108_080)
        self.assertEqual(h_for_w * 9 // 10, projection)
        self.assertEqual((h_for_w - 1) * 9 // 10, projection - 1)
        self.assertGreater(h_for_w, cap)

    def test_journal_sampling_margin(self):
        growth = {row["window_seconds"]: row["max_growth_bytes"]
                  for row in self.record["measured"]["journal"]["max_window_growth"]}
        self.assertEqual(growth[0.5], 92_274_688)
        self.assertEqual(growth[1.0], 146_276_352)

    def test_wall_parameter_is_provably_infeasible(self):
        wall = self.record["bounds"]["T"]
        self.assertFalse(wall["feasible"])
        self.assertEqual(wall["min_sound_seconds"], 2686)
        self.assertEqual(wall["max_realizable_seconds"],
                         bs.WATCHDOG_WALL_CLAMP_SECONDS)
        self.assertEqual(self.record["verdict"]["T"],
                         "infeasible_under_deployed_watchdog")

    def test_memory_verdict_is_not_an_overclaim(self):
        self.assertEqual(self.record["verdict"]["H"], "unprovable_from_host_data")
        self.assertEqual(self.record["verdict"]["A"],
                         "derived_and_covers_measured_vsz")

    def test_rss_ceiling_parameter_is_provably_infeasible(self):
        ceiling = self.record["bounds"]["RSS_ceiling"]
        self.assertTrue(ceiling["infeasible"])
        self.assertEqual(ceiling["watchdog_clamp"], bs.WATCHDOG_RSS_CLAMP_BYTES)
        self.assertEqual(ceiling["deficit_bytes"],
                         6_451_040_256 - bs.WATCHDOG_RSS_CLAMP_BYTES)
        self.assertEqual(self.record["verdict"]["RSS_ceiling"],
                         "infeasible_under_deployed_watchdog")
        checks = {row["check"]: row["holds"] for row in self.record["checks"]}
        self.assertFalse(checks["H.realizable_under_watchdog_rss_ceiling"])
        self.assertFalse(checks["W.realizable_under_watchdog_rss_ceiling"])
        self.assertFalse(checks["H.necessary_lower_bound_is_realizable"])
        self.assertFalse(checks["H.cap_is_realizable_under_watchdog_rss_ceiling"])


if __name__ == "__main__":
    unittest.main()
