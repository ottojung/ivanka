"""Focused tests for the v9 independent-support decision rule and ladder."""
import unittest

from benchmarks.expanded.independent_support_v9 import (
    MIXTURE_LADDER, MIXTURE_MOLECULES, MIXTURE_PAIRS, MIXTURE_STRATUM, decide)


def summary(**overrides):
    base = {
        "validity_ok": True,
        "validity_failures": [],
        "catastrophe_free": True,
        "mean_indep": 0.995,
        "mean_off": 0.992,
        "mixture_indep_truth31": 0.99,
        "mixture_best_cap": 0.98,
        "mixture_indep_sha256": "aa",
        "mixture_on128_sha256": "bb",
        "mechanism_observed": True,
    }
    base.update(overrides)
    return base


class DecideTests(unittest.TestCase):
    def test_go_when_every_gate_holds(self):
        self.assertEqual(decide(summary()), ("GO", []))

    def test_invalid_takes_precedence_and_names_failures(self):
        verdict, reasons = decide(summary(
            validity_ok=False, validity_failures=["V4-trace-wiring"]))
        self.assertEqual(verdict, "INVALID")
        self.assertEqual(reasons, ["V4-trace-wiring"])

    def test_each_primary_gate_is_binding(self):
        cases = [
            ({"catastrophe_free": False}, "P1-catastrophic-seed"),
            ({"mean_indep": 0.989}, "P2-mean-below-off"),
            ({"mixture_indep_truth31": 0.97}, "P3-mixture-below-cap-arm"),
            ({"mixture_indep_sha256": "bb"}, "P4-equivalent-to-cap-raise"),
            ({"mechanism_observed": False}, "P5-no-observed-mechanism"),
        ]
        for overrides, reason in cases:
            with self.subTest(reason=reason):
                verdict, reasons = decide(summary(**overrides))
                self.assertEqual(verdict, "NO-GO")
                self.assertIn(reason, reasons)

    def test_mean_margin_is_two_thousandths_below_sealed_off(self):
        sealed_off = 0.9920836498369763
        self.assertEqual(
            decide(summary(mean_off=sealed_off,
                           mean_indep=0.9900836499))[0], "GO")
        self.assertEqual(
            decide(summary(mean_off=sealed_off,
                           mean_indep=0.9900836497))[0], "NO-GO")

    def test_mixture_margin_is_one_thousandth(self):
        self.assertEqual(
            decide(summary(mixture_indep_truth31=0.9791))[0], "GO")
        self.assertEqual(
            decide(summary(mixture_indep_truth31=0.9788))[0], "NO-GO")


class LadderTests(unittest.TestCase):
    def test_ladder_arithmetic(self):
        independent = MIXTURE_MOLECULES - MIXTURE_STRATUM * len(MIXTURE_LADDER)
        self.assertEqual(independent, 61)
        self.assertEqual(MIXTURE_PAIRS,
                         independent + MIXTURE_STRATUM * sum(MIXTURE_LADDER))
        self.assertEqual(MIXTURE_PAIRS, 12021)

    def test_top_stratum_exceeds_both_caps(self):
        self.assertGreater(max(MIXTURE_LADDER), 128)


if __name__ == "__main__":
    unittest.main()
