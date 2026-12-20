"""Focused tests for the v16 self-contained GO rule and helpers."""
import unittest

from benchmarks.expanded.selfcontained_v16 import (
    ARMS, DENSE_SEEDS, declared_arms, go_rule, truth_support, umi_case_name)
from benchmarks.expanded.verify_selfcontained_v16 import (
    case_name as verifier_case_name, declared as verifier_declared)


def row(truth, sha="x"):
    return {"truth31_union_recovery": truth, "sha256": sha}


def per_seed(retain2=0.99, clamp=0.99, both=0.99, indep=0.99):
    return {seed: {"off": row(0.99), "clamp": row(clamp),
                   "indep": row(indep), "retain2": row(retain2),
                   "both": row(both)}
            for seed in DENSE_SEEDS}


def controls(retain2=0.99, clamp=0.99, both=0.99, indep=0.99):
    return {name: {"off": row(0.99), "clamp": row(clamp),
                   "indep": row(indep), "retain2": row(retain2),
                   "both": row(both)}
            for name in ("indep-dense", "indep-wide")}


def mixture(retain2=0.99, both=0.99, off=0.99):
    return {"off": row(off), "clamp": row(0.99), "indep": row(0.99),
            "retain2": row(retain2), "both": row(both)}


def diagnostic(retain2=0.99, clamp=0.81, both=0.99, indep=0.81):
    return {"off": row(0.99), "clamp": row(clamp), "indep": row(indep),
            "retain2": row(retain2), "both": row(both)}


def burden(extra=True, supported=True):
    return {arm: {"at_most_one_extra": extra,
                  "added_truth_supported": supported, "added": {}}
            for arm in ("retain2", "both")}


class GoRuleTests(unittest.TestCase):
    def test_all_conditions_hold(self):
        result = go_rule(per_seed(), controls(), mixture(), diagnostic(),
                         burden())
        self.assertTrue(result["go"])
        self.assertTrue(result["go_a"])
        self.assertTrue(result["go_b"])
        self.assertTrue(all(result["a"].values()))
        self.assertTrue(all(result["b"].values()))

    def test_a1_diagnostic_floor_fails(self):
        result = go_rule(per_seed(), controls(), mixture(),
                         diagnostic(retain2=0.85), burden())
        self.assertFalse(result["a"]["A1-diagnostic-recovery"])
        self.assertFalse(result["go_a"])

    def test_b1_diagnostic_floor_fails(self):
        result = go_rule(per_seed(), controls(), mixture(),
                         diagnostic(both=0.85), burden())
        self.assertFalse(result["b"]["B1-diagnostic-recovery"])
        self.assertFalse(result["go_b"])
        self.assertTrue(result["go_a"])

    def test_a2_dense_regression_fails(self):
        rows = per_seed()
        rows[DENSE_SEEDS[0]]["retain2"] = row(0.80)
        result = go_rule(rows, controls(), mixture(), diagnostic(), burden())
        self.assertFalse(result["a"]["A2-no-dense-regression"])

    def test_b2_dense_regression_fails(self):
        rows = per_seed()
        rows[DENSE_SEEDS[0]]["both"] = row(0.80)
        result = go_rule(rows, controls(), mixture(), diagnostic(), burden())
        self.assertFalse(result["b"]["B2-no-dense-regression"])

    def test_a3_control_regression_fails(self):
        rows = controls()
        rows["indep-wide"]["retain2"] = row(0.85)
        result = go_rule(per_seed(), rows, mixture(), diagnostic(), burden())
        self.assertFalse(result["a"]["A3-positive-controls"])

    def test_b3_control_regression_fails(self):
        rows = controls()
        rows["indep-wide"]["both"] = row(0.85)
        result = go_rule(per_seed(), rows, mixture(), diagnostic(), burden())
        self.assertFalse(result["b"]["B3-positive-controls"])

    def test_a4_mixture_regression_fails(self):
        result = go_rule(per_seed(), controls(),
                         mixture(retain2=0.90, off=0.95), diagnostic(),
                         burden())
        self.assertFalse(result["a"]["A4-mixture"])

    def test_b4_mixture_regression_fails(self):
        result = go_rule(per_seed(), controls(),
                         mixture(both=0.90, off=0.95), diagnostic(),
                         burden())
        self.assertFalse(result["b"]["B4-mixture"])

    def test_unsupported_added_contig_fails(self):
        result = go_rule(per_seed(), controls(), mixture(), diagnostic(),
                         burden(supported=False))
        self.assertFalse(result["a"]["A5-bounded-honest-burden"])
        self.assertFalse(result["b"]["B5-bounded-honest-burden"])

    def test_more_than_one_extra_fails(self):
        result = go_rule(per_seed(), controls(), mixture(), diagnostic(),
                         burden(extra=False))
        self.assertFalse(result["a"]["A5-bounded-honest-burden"])
        self.assertFalse(result["b"]["B5-bounded-honest-burden"])


class HelperTests(unittest.TestCase):
    def test_case_names_follow_the_generator(self):
        self.assertEqual(umi_case_name("independent", 13, 24911),
                         "pcr_jackpot-independent-s24911")
        self.assertEqual(umi_case_name("independent", 520, 24910),
                         "pcr_jackpot-independent-m520-s24910")
        self.assertEqual(umi_case_name("jackpot", 520, 24415),
                         "pcr_jackpot-jackpot-m520-s24415")

    def test_truth_support_is_a_kmer_fraction(self):
        truth = ("ACGT" * 200)
        kmers = {word for word in (truth[i:i + 31] for i in range(len(truth) - 30))}
        self.assertEqual(truth_support(truth[100:500], kmers), 1.0)
        self.assertLess(truth_support("T" * 400, kmers), 0.5)

    def test_arms_are_unique_and_complete(self):
        arms = declared_arms()
        self.assertEqual(len(arms), 57)
        self.assertEqual(len({label for label, _, _, _ in arms}), 57)
        self.assertEqual({arm for _, arm, _, _ in arms}, set(ARMS))

    def test_runner_and_verifier_declare_the_same_labels(self):
        runner = {label for label, _, _, _ in declared_arms()}
        verifier = {label for label, _, _, _ in verifier_declared()}
        self.assertEqual(runner, verifier)

    def test_runner_and_verifier_name_cases_identically(self):
        for _, _, kind, seed in declared_arms():
            if kind == "dense" or kind == "diagnostic":
                runner = umi_case_name("jackpot", 520, seed)
            elif kind == "indep-dense":
                runner = umi_case_name("independent", 520, seed)
            elif kind == "indep-wide":
                runner = umi_case_name("independent", 2000, seed)
            elif kind == "mixture":
                runner = umi_case_name("mixture", 520, seed)
            else:
                runner = f"pcr_jackpot-s{seed:03d}"
            self.assertEqual(runner, verifier_case_name(kind, seed))


if __name__ == "__main__":
    unittest.main()
