"""Focused tests for the width-headroom runner's fixed rules and specs."""
import unittest

from benchmarks.expanded import pcr_jackpot_umi_cap_width as width
from benchmarks.expanded.synthetic import UMI_MIXTURE_LADDER


class PoolSpecTests(unittest.TestCase):
    def test_widths_share_one_amplification_ladder(self):
        amplified = width.AMPLIFIED_PAIRS
        self.assertEqual(amplified, 13 * sum(UMI_MIXTURE_LADDER))
        for molecules in width.WIDTHS:
            spec = width.POOLS[f"mixture-{molecules}"]
            self.assertEqual(spec["pairs"], molecules + amplified)
            self.assertEqual(spec["molecules"], molecules + width.AMPLIFIED_MOLECULES)
            self.assertEqual(spec["gen"], "mixture")

    def test_primary_is_the_predeclared_hard_width(self):
        self.assertEqual(width.PRIMARY_POOL, "mixture-780")
        self.assertIn(width.PRIMARY_POOL, width.POOLS)
        self.assertEqual(width.POOLS["independent-1040"]["pairs"], 1040)
        self.assertEqual(width.POOLS["amplified-only"]["independent"], 0)


class DecisionTests(unittest.TestCase):
    def deltas(self, **overrides):
        values = {pool: [100.0] * 8 for pool in width.POOLS}
        values["amplified-only"] = [-1000.0] * 8
        values["independent-1040"] = [0.0] * 8
        values["mixture-1040"] = [0.0] * 8
        values.update(overrides)
        return values

    def test_go(self):
        go, reasons = width.decide_width(self.deltas(), True, True)
        self.assertTrue(go, reasons)

    def test_primary_not_improved(self):
        go, reasons = width.decide_width(
            self.deltas(**{width.PRIMARY_POOL: [0.0] * 8}), True, True)
        self.assertFalse(go)
        self.assertIn("mixture-width-not-improved", reasons)

    def test_primary_needs_no_negative_seed(self):
        go, reasons = width.decide_width(
            self.deltas(**{width.PRIMARY_POOL: [500.0] * 7 + [-1.0]}), True, True)
        self.assertFalse(go)
        self.assertIn("mixture-width-not-improved", reasons)

    def test_saturation_regression(self):
        go, reasons = width.decide_width(
            self.deltas(**{"mixture-1040": [-51.0] * 8}), True, True)
        self.assertFalse(go)
        self.assertIn("mixture-1040-regression", reasons)

    def test_negative_control_must_be_suppressed(self):
        go, reasons = width.decide_width(
            self.deltas(**{"amplified-only": [0.0] * 8}), True, True)
        self.assertFalse(go)
        self.assertIn("amplified-only-not-suppressed", reasons)

    def test_identity_and_exit_are_binding(self):
        for identity, arms, reason in ((False, True, "identity-byte-identity-failed"),
                                       (True, False, "nonzero-arm-exit")):
            go, reasons = width.decide_width(self.deltas(), identity, arms)
            self.assertFalse(go)
            self.assertIn(reason, reasons)


if __name__ == "__main__":
    unittest.main()
