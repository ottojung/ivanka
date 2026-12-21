"""Focused tests for the v18 reject-versus-clamp design and decision rule."""
import hashlib
import unittest
from pathlib import Path

from benchmarks.expanded import reject_clamp_v18 as runner
from benchmarks.expanded import verify_reject_clamp_v18 as verifier


def arm(contigs, truth):
    return {"contig_count": contigs, "truth31_union_recovery": truth,
            "sha256": f"{contigs}-{truth}"}


def trace(maxcopies=100, over=3, reasons=None):
    return {"copydist": [{"entries": 10, "cap": 64,
                          "maxcopies": maxcopies, "over": over}],
            "copydist_count": 1,
            "reason_counts": dict(reasons or {"cap": 2}),
            "cap_with_entries": 0,
            "ext_maxcopies": maxcopies}


class PredeclarationTest(unittest.TestCase):
    def test_digest_matches_the_committed_file(self):
        repo = Path(__file__).resolve().parents[1]
        path = (repo / "benchmarks" / "expanded"
                / "PREDECLARATION-reject-clamp-v18-20261221.md")
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),
                         runner.PREDECLARATION_SHA256)
        self.assertEqual(runner.PREDECLARATION_SHA256,
                         verifier.PREDECLARATION_SHA256)

    def test_declared_arms_are_249_unique(self):
        arms = runner.declared_arms()
        self.assertEqual(len(arms), 249)
        self.assertEqual(len({label for label, *_ in arms}), 249)
        self.assertEqual({(label, arm, kind, seed) for label, arm, kind, seed in arms},
                         set(verifier.declared_arms()))

    def test_panel_size_and_binding_floor(self):
        self.assertEqual(len(runner.DENSE_SEEDS), 48)
        self.assertEqual(runner.MIN_BINDING_SEEDS, 40)
        self.assertEqual(runner.NONINFERIORITY, -0.005)


class TieRuleTest(unittest.TestCase):
    def classify_one(self, on64, clamp, on128=None):
        per_seed = {7: {"off": arm(1, 0.99), "on64": on64, "clamp": clamp,
                        "on128": on128 or arm(1, 0.99), "trace": on64}}
        return runner.classify(per_seed, {7: trace()})[7]

    def test_nonempty_clamp_with_zero_truth_is_not_recovery(self):
        row = self.classify_one(arm(0, 0.0), arm(1, 0.0))
        self.assertTrue(row["empty"])
        self.assertTrue(row["clamp_nonempty_not_restored"])
        self.assertFalse(row["clamp_restores"])
        self.assertTrue(row["contig_count_differs_truth_equal"])

    def test_nonempty_clamp_with_healthy_truth_is_recovery(self):
        row = self.classify_one(arm(0, 0.0), arm(1, 0.6))
        self.assertTrue(row["clamp_restores"])
        self.assertFalse(row["clamp_nonempty_not_restored"])

    def test_empty_clamp_is_still_empty(self):
        row = self.classify_one(arm(0, 0.0), arm(0, 0.0))
        self.assertTrue(row["clamp_still_empty"])
        self.assertFalse(row["clamp_restores"])

    def test_new_catastrophe_is_flagged_only_on_nonempty_reject(self):
        row = self.classify_one(arm(1, 0.9), arm(1, 0.4))
        self.assertFalse(row["empty"])
        self.assertTrue(row["clamp_new_catastrophe"])
        conflict = self.classify_one(arm(0, 0.0), arm(1, 0.4))
        self.assertFalse(conflict["clamp_new_catastrophe"])


class DecisionTest(unittest.TestCase):
    def check_both(self, expected, e, h, g, mean_dt=0.0, binding=48,
                   validity=()):
        summary = {"validity_ok": not validity,
                   "validity_failures": list(validity),
                   "binding_seeds": binding, "empty_count": e,
                   "clamp_restored_count": h,
                   "clamp_new_catastrophe_count": g,
                   "mean_delta_truth31_nonempty": mean_dt}
        self.assertEqual(runner.decide(summary)[0], expected)
        self.assertEqual(
            verifier.decide(e, h, g, mean_dt, binding, list(validity)),
            expected)

    def test_invalid_first(self):
        self.check_both("INVALID", 3, 3, 0, validity=["V2-determinism"])

    def test_inconclusive_regime(self):
        self.check_both("INCONCLUSIVE-REGIME", 3, 3, 0, binding=39)

    def test_no_empty(self):
        self.check_both("INCONCLUSIVE-NO-EMPTY", 0, 0, 0)

    def test_rejection_causes_empty(self):
        self.check_both("REJECTION-CAUSES-EMPTY", 3, 3, 0, mean_dt=-0.004)

    def test_mean_regression_blocks_clean_attribution(self):
        self.check_both(
            "REJECTION-CAUSES-EMPTY-BUT-CLAMP-NOT-NONINFERIOR",
            3, 3, 0, mean_dt=-0.006)

    def test_new_catastrophe_blocks_clean_attribution(self):
        self.check_both(
            "REJECTION-CAUSES-EMPTY-BUT-CLAMP-NOT-NONINFERIOR", 3, 3, 1)

    def test_partial(self):
        self.check_both("PARTIAL-REJECTION-CONTRIBUTES", 3, 1, 0)

    def test_not_attributable(self):
        self.check_both("EMPTINESS-NOT-ATTRIBUTABLE-TO-REJECTION", 3, 0, 0)

    def test_rule_grid_agrees(self):
        for e in (0, 1, 3):
            for h in range(e + 1):
                for g in (0, 2):
                    for mean_dt in (-0.01, 0.0):
                        for binding in (39, 48):
                            for validity in ((), ("V1",)):
                                summary = {
                                    "validity_ok": not validity,
                                    "validity_failures": list(validity),
                                    "binding_seeds": binding,
                                    "empty_count": e,
                                    "clamp_restored_count": h,
                                    "clamp_new_catastrophe_count": g,
                                    "mean_delta_truth31_nonempty": mean_dt}
                                self.assertEqual(
                                    runner.decide(summary)[0],
                                    verifier.decide(e, h, g, mean_dt, binding,
                                                    list(validity)))


if __name__ == "__main__":
    unittest.main()
