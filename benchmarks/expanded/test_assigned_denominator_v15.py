"""Focused tests for the v15 assigned-denominator GO rule and helpers."""
import unittest

from benchmarks.expanded.assigned_denominator_v15 import (
    DENSE_SEEDS, declared_arms, go_rule, truth_support, umi_case_name)


def row(truth, sha="x"):
    return {"truth31_union_recovery": truth, "sha256": sha}


def per_seed(retain2=0.99, clamp=0.99):
    return {seed: {"off": row(0.99), "clamp": row(clamp), "retain2": row(retain2)}
            for seed in DENSE_SEEDS}


def controls(retain2=0.99, clamp=0.99):
    return {name: {"off": row(0.99), "clamp": row(clamp), "retain2": row(retain2)}
            for name in ("indep-dense", "indep-wide")}


def mixture(retain2=0.99, off=0.99):
    return {"off": row(off), "clamp": row(0.99), "retain2": row(retain2)}


def diagnostic(retain2=0.99):
    return {"retain2": row(retain2)}


def burden(extra=True, supported=True):
    return {"at_most_one_extra": extra, "added_truth_supported": supported,
            "added": {}}


class GoRuleTests(unittest.TestCase):
    def test_all_conditions_hold(self):
        conditions, go = go_rule(per_seed(), controls(), mixture(),
                                 diagnostic(), burden())
        self.assertTrue(go)
        self.assertTrue(all(conditions.values()))

    def test_diagnostic_floor_fails(self):
        conditions, go = go_rule(per_seed(), controls(), mixture(),
                                 diagnostic(0.85), burden())
        self.assertFalse(go)
        self.assertFalse(conditions["G1-diagnostic-recovery"])

    def test_dense_regression_fails(self):
        rows = per_seed()
        rows[DENSE_SEEDS[0]]["retain2"] = row(0.80)
        conditions, go = go_rule(rows, controls(), mixture(), diagnostic(), burden())
        self.assertFalse(go)
        self.assertFalse(conditions["G2-no-dense-regression"])

    def test_control_regression_fails(self):
        control_rows = controls()
        control_rows["indep-wide"]["retain2"] = row(0.85)
        conditions, go = go_rule(per_seed(), control_rows, mixture(),
                                 diagnostic(), burden())
        self.assertFalse(go)
        self.assertFalse(conditions["G3-positive-controls"])

    def test_mixture_regression_fails(self):
        conditions, go = go_rule(per_seed(), controls(),
                                 mixture(retain2=0.90, off=0.95), diagnostic(),
                                 burden())
        self.assertFalse(go)
        self.assertFalse(conditions["G4-mixture"])

    def test_unsupported_added_contig_fails(self):
        conditions, go = go_rule(per_seed(), controls(), mixture(),
                                 diagnostic(), burden(supported=False))
        self.assertFalse(go)
        self.assertFalse(conditions["G5-bounded-honest-burden"])

    def test_more_than_one_extra_fails(self):
        conditions, go = go_rule(per_seed(), controls(), mixture(),
                                 diagnostic(), burden(extra=False))
        self.assertFalse(go)
        self.assertFalse(conditions["G5-bounded-honest-burden"])


class HelperTests(unittest.TestCase):
    def test_case_names_follow_the_generator(self):
        self.assertEqual(umi_case_name("independent", 13, 24811),
                         "pcr_jackpot-independent-s24811")
        self.assertEqual(umi_case_name("independent", 520, 24810),
                         "pcr_jackpot-independent-m520-s24810")

    def test_truth_support_is_a_kmer_fraction(self):
        truth = ("ACGT" * 200)
        kmers = {word for word in (truth[i:i + 31] for i in range(len(truth) - 30))}
        self.assertEqual(truth_support(truth[100:500], kmers), 1.0)
        self.assertLess(truth_support("T" * 400, kmers), 0.5)

    def test_arms_are_unique_and_complete(self):
        arms = declared_arms()
        self.assertEqual(len(arms), 32)
        self.assertEqual(len({label for label, _, _, _ in arms}), 32)


if __name__ == "__main__":
    unittest.main()
