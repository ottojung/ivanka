"""Focused tests for check_exact_input's arithmetic and record semantics.

The projection is an assumption built from one censored container peak and a
host peak of a different input; these tests pin the exact integers and the
non-identifiability instead of letting one arbitrary curve point look like a
measurement.  No check is turned into a pass.
"""
from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import check_exact_input as cei

CURVE_PATH = HERE / "inputs" / "stitcher-scaling.json"
CURVE = json.loads(CURVE_PATH.read_text())
SUMMARY = HERE / "stage0-summary.json"
MEASURE = HERE / "stage0-attempt3" / "measure.json"
JOURNAL = HERE / "stage0-attempt3" / "status.jsonl"
STITCHED = HERE / "stage0-attempt3" / "stitched.fasta"
EXACT_INPUT = (HERE.parent / "pxc-penguin-exact-input-20261220"
               / "unstitched_contigs.fasta")

CURVE_SHA = "09706d46d950863417706dcff0db52011c8f1c109933b4df383f0f6337a5cea3"
INPUT_SHA = "088a26ed1d46520cbfae7a5433a316154fd04b265e8b200359309a3eb9e62c61"
STITCHED_SHA = "d73e395688bd928c94f2a4ab4d93b908ebbe0b4732e7ea4d1edd00d7cba048fe"

EXPECTED_FAILURES = {
    "design_stage0_as_bound_would_censor",
    "watchdog_clamp_covers_stitcher",
    "watchdog_clamp_covers_stitcher_plus_reserve",
    "corrected_T_realizable_under_watchdog",
    "container_inflation_projection_exceeds_H",
    "container_inflation_projection_exceeds_W_at_10GB",
    "peak_monotone_in_contigs",
}


class ContainerProjectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.p = 6_451_040_256
        cls.record = cei.container_projection(cls.p, CURVE)
        cls.by_name = {row["curve_point"]: row for row in cls.record["rows"]}

    def test_every_curve_point_is_reported(self):
        self.assertEqual(len(self.record["rows"]), len(CURVE))
        self.assertEqual(set(self.by_name), {point["name"] for point in CURVE})

    def test_full_point_is_the_recorded_projection(self):
        self.assertEqual(
            self.by_name["stitcher-full"]["projected_container_need_bytes"],
            9_873_097_272)

    def test_hundred_contig_point_is_the_lower_projection(self):
        self.assertEqual(
            self.by_name["stitcher-100"]["projected_container_need_bytes"],
            8_893_249_573)

    def test_projection_is_not_identifiable(self):
        self.assertFalse(self.record["identifiable"])
        self.assertEqual(self.record["min_projected_container_need_bytes"],
                         8_893_249_573)
        self.assertEqual(self.record["max_projected_container_need_bytes"],
                         32_527_995_777)
        self.assertNotEqual(self.record["min_projected_container_need_bytes"],
                            self.record["max_projected_container_need_bytes"])

    def test_projection_is_the_exact_integer_ceiling(self):
        host = self.by_name["stitcher-full"]["host_peak_rss_bytes"]
        exact = self.p * cei.FAILED_CGROUP_PEAK
        ceiling = self.by_name["stitcher-full"]["projected_container_need_bytes"]
        self.assertNotEqual(exact % host, 0)
        self.assertEqual(-(-exact // host), ceiling)
        self.assertLess((ceiling - 1) * host, exact)
        self.assertLessEqual(exact, ceiling * host)


class CapCoverageTests(unittest.TestCase):
    PROJECTION = 9_873_097_272

    @classmethod
    def setUpClass(cls) -> None:
        cls.record = cei.cap_coverage(cls.PROJECTION)

    def test_H_cap_covers_the_projection(self):
        self.assertEqual(self.record["H_margin_over_projection_bytes"],
                         126_902_728)

    def test_W_at_the_cap_does_not_cover_the_projection(self):
        self.assertEqual(self.record["W_at_H_cap_bytes"], 9_000_000_000)
        self.assertEqual(self.record["W_shortfall_at_H_cap_bytes"],
                         873_097_272)

    def test_smallest_H_for_W_is_above_the_cap(self):
        self.assertEqual(
            self.record["smallest_H_for_W_to_cover_projection_bytes"],
            10_970_108_080)
        self.assertEqual(self.record["H_for_W_above_cap_bytes"], 970_108_080)

    def test_smallest_H_is_the_exact_boundary(self):
        h = self.record["smallest_H_for_W_to_cover_projection_bytes"]
        self.assertEqual(h * 9 // 10, self.PROJECTION)
        self.assertEqual((h - 1) * 9 // 10, self.PROJECTION - 1)


class PeakByContigTests(unittest.TestCase):
    def test_contig_count_does_not_predict_the_peak(self):
        record = cei.peak_by_contig(CURVE, exact_contigs=544,
                                   exact_peak=6_451_040_256)
        self.assertFalse(record["monotone"])
        self.assertEqual(len(record["inversions"]), 1)
        inversion = record["inversions"][0]
        self.assertEqual(inversion["lower_contigs"], 100)
        self.assertEqual(inversion["higher_contigs"], 526)
        exact = next(row for row in record["rows"]
                     if row["source"] == "exact-input-stage0")
        self.assertEqual((exact["contigs"], exact["peak_rss_bytes"]),
                         (544, 6_451_040_256))

    def test_nonzero_exit_point_is_excluded_and_named(self):
        record = cei.peak_by_contig(CURVE)
        self.assertEqual(record["excluded_nonzero_exit"],
                         ["stitcher-100-abort9g"])
        self.assertNotIn("stitcher-100-abort9g",
                         {row["source"] for row in record["rows"]})


def run_main(extra: list[str]) -> dict:
    argv = [
        "check_exact_input.py",
        "--curve", str(CURVE_PATH),
        "--stage0-summary", str(SUMMARY),
        "--measure", str(MEASURE),
        "--journal", str(JOURNAL),
        "--stitched", str(STITCHED),
        "--expected-curve-sha256", CURVE_SHA,
        "--expected-input-sha256", INPUT_SHA,
        "--expected-stitched-sha256", STITCHED_SHA,
        *extra,
    ]
    out = io.StringIO()
    with mock.patch.object(sys, "argv", argv), contextlib.redirect_stdout(out):
        rc = cei.main()
    if rc != 0:
        raise AssertionError(f"main returned {rc}")
    return json.loads(out.getvalue())


class MainRecordTests(unittest.TestCase):
    def failing(self, record: dict) -> set[str]:
        return {row["check"] for row in record["checks"] if not row["holds"]}

    def test_absent_input_is_honest(self):
        record = run_main([])
        self.assertEqual(record["counts"], {"hold": 8, "fail": 8, "total": 16})
        self.assertEqual(self.failing(record),
                         EXPECTED_FAILURES | {"exact_input_retained"})

    @unittest.skipUnless(EXACT_INPUT.exists(), "retained exact input not present")
    def test_retained_input_holds_and_nothing_else_is_reclassified(self):
        record = run_main(["--exact-input", str(EXACT_INPUT)])
        self.assertEqual(record["counts"], {"hold": 9, "fail": 7, "total": 16})
        self.assertEqual(self.failing(record), EXPECTED_FAILURES)
        retained = next(row for row in record["checks"]
                        if row["check"] == "exact_input_retained")
        self.assertTrue(retained["holds"])

    def test_wrong_input_is_a_mismatch_not_a_pass(self):
        with tempfile.NamedTemporaryFile("w", suffix=".fasta") as handle:
            handle.write(">not-the-input\nACGT\n")
            handle.flush()
            record = run_main(["--exact-input", handle.name])
        retained = next(row for row in record["checks"]
                        if row["check"] == "exact_input_retained")
        self.assertFalse(retained["holds"])
        self.assertIn("MISMATCH", retained["detail"])

    @unittest.skipUnless(EXACT_INPUT.exists(), "retained exact input not present")
    def test_new_records_are_emitted(self) -> None:
        record = run_main(["--exact-input", str(EXACT_INPUT)])
        self.assertFalse(record["container_inflation"]["identifiable"])
        coverage = record["container_inflation"]["at_10GB_cap"]
        self.assertEqual(coverage["W_shortfall_at_H_cap_bytes"], 873_097_272)
        self.assertEqual(
            coverage["smallest_H_for_W_to_cover_projection_bytes"],
            10_970_108_080)
        self.assertFalse(record["peak_by_contig"]["monotone"])


if __name__ == "__main__":
    unittest.main()
