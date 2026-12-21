"""Focused tests for the v19 assigned-repair decision rule."""
import unittest

from .assigned_repair_v19 import DENSE_SEEDS, decide


def row(value):
    return {"truth31_union_recovery": value}


def panel(clamp=0.99, retain2=0.99):
    return {seed: {"off": row(0.99), "on64": row(0.99),
                   "clamp": row(clamp), "retain2": row(retain2)}
            for seed in DENSE_SEEDS}


def diagnostic(clamp31, fix31, clamp46, fix46):
    return {25131: {"clamp": row(clamp31), "retain2": row(fix31)},
            25146: {"clamp": row(clamp46), "retain2": row(fix46)},
            25112: {"clamp": row(0.99), "retain2": row(0.99)}}


def burden(extra=True, supported=True):
    return {"retain2": {"at_most_one_extra": extra,
                        "added_truth_supported": supported}}


class DecideTest(unittest.TestCase):
    def test_both_repaired_is_go(self):
        result = decide(panel(), diagnostic(0.68, 0.99, 0.87, 0.99),
                        burden(), [])
        self.assertEqual(result["verdict"], "REPAIR-GO")
        self.assertTrue(all(result["conditions"].values()))

    def test_one_repaired_is_partial(self):
        result = decide(panel(), diagnostic(0.68, 0.99, 0.87, 0.88),
                        burden(), [])
        self.assertEqual(result["verdict"], "REPAIR-PARTIAL")

    def test_none_repaired_is_not_supported(self):
        result = decide(panel(), diagnostic(0.68, 0.68, 0.87, 0.87),
                        burden(), [])
        self.assertEqual(result["verdict"], "REPAIR-NOT-SUPPORTED")

    def test_fresh_regression_fails(self):
        result = decide(panel(clamp=0.99, retain2=0.98),
                        diagnostic(0.68, 0.99, 0.87, 0.99), burden(), [])
        self.assertEqual(result["verdict"], "REGRESSION-FAILS")

    def test_burden_extra_contig_fails(self):
        result = decide(panel(), diagnostic(0.68, 0.99, 0.87, 0.99),
                        burden(extra=False), [])
        self.assertEqual(result["verdict"], "REGRESSION-FAILS")

    def test_unsupported_added_contig_fails(self):
        result = decide(panel(), diagnostic(0.68, 0.99, 0.87, 0.99),
                        burden(supported=False), [])
        self.assertEqual(result["verdict"], "REGRESSION-FAILS")

    def test_validity_failure_is_invalid(self):
        result = decide(panel(), diagnostic(0.68, 0.99, 0.87, 0.99),
                        burden(), ["V5"])
        self.assertEqual(result["verdict"], "INVALID")

    def test_recovery_boundary_is_inclusive(self):
        result = decide(panel(), diagnostic(0.68, 0.9, 0.84, 0.9),
                        burden(), [])
        self.assertEqual(result["verdict"], "REPAIR-GO")

    def test_fix_margin_boundary_is_inclusive(self):
        result = decide(panel(), diagnostic(0.85, 0.9, 0.85, 0.9),
                        burden(), [])
        self.assertEqual(result["verdict"], "REPAIR-GO")

    def test_regression_margin_boundary_is_inclusive(self):
        result = decide(panel(clamp=0.99, retain2=0.985),
                        diagnostic(0.68, 0.99, 0.87, 0.99), burden(), [])
        self.assertNotEqual(result["verdict"], "REGRESSION-FAILS")

    def test_clamp_below_floor_needs_only_no_regression(self):
        result = decide(panel(clamp=0.4, retain2=0.41),
                        diagnostic(0.68, 0.99, 0.87, 0.99), burden(), [])
        self.assertNotEqual(result["verdict"], "REGRESSION-FAILS")


if __name__ == "__main__":
    unittest.main()
