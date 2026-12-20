"""Focused tests for the v13 anchored-relief GO rule and trace parsing."""
import unittest

from benchmarks.expanded.anchor_relief_v13 import (
    AGGREGATE_MARGIN, DENSE_SEEDS, REGRESSION_MARGIN, declared_arms,
    extall_summary, go_rule)


def row(truth, sha="x"):
    return {"truth31_union_recovery": truth, "sha256": sha}


def per_seed(anchor=0.99, clamp=0.99):
    return {seed: {"off": row(0.99), "on64": row(0.99),
                   "clamp": row(clamp), "anchor": row(anchor)}
            for seed in DENSE_SEEDS}


def controls(anchor=0.99, clamp=0.99):
    return {name: {"off": row(0.99), "clamp": row(clamp), "anchor": row(anchor)}
            for name in ("indep-dense", "indep")}


def mixture(anchor=0.99, off=0.99):
    return {"off": row(off), "clamp": row(0.99), "anchor": row(anchor)}


def diagnostic(anchor=0.99):
    return {"anchor": row(anchor), "anchor_trace": row(anchor)}


class GoRuleTests(unittest.TestCase):
    def test_all_conditions_hold(self):
        conditions, go = go_rule(per_seed(), controls(), mixture(),
                                 diagnostic())
        self.assertTrue(go)
        self.assertTrue(all(conditions.values()))

    def test_diagnostic_floor_fails(self):
        conditions, go = go_rule(per_seed(), controls(), mixture(),
                                 diagnostic(0.89))
        self.assertFalse(go)
        self.assertFalse(conditions["G1-diagnostic-recovery"])

    def test_new_dense_floor_violation_fails(self):
        rows = per_seed()
        rows[DENSE_SEEDS[0]]["anchor"] = row(0.80)
        conditions, go = go_rule(rows, controls(), mixture(), diagnostic())
        self.assertFalse(go)
        self.assertFalse(conditions["G2-no-fresh-regression"])

    def test_positive_control_loss_fails(self):
        control_rows = controls()
        control_rows["indep-dense"]["anchor"] = row(0.85)
        conditions, go = go_rule(per_seed(), control_rows, mixture(),
                                 diagnostic())
        self.assertFalse(go)
        self.assertFalse(conditions["G3-positive-controls"])

    def test_mixture_regression_fails(self):
        conditions, go = go_rule(per_seed(), controls(),
                                 mixture(anchor=0.90, off=0.95), diagnostic())
        self.assertFalse(go)
        self.assertFalse(conditions["G4-mixture"])

    def test_aggregate_margin_fails(self):
        rows = per_seed()
        for seed in DENSE_SEEDS:
            rows[seed]["anchor"] = row(0.99 - AGGREGATE_MARGIN - 0.001)
            rows[seed]["clamp"] = row(0.99)
        conditions, go = go_rule(rows, controls(), mixture(), diagnostic())
        self.assertFalse(go)
        self.assertFalse(conditions["G5-aggregate"])

    def test_small_dense_regression_within_margin_passes(self):
        rows = per_seed()
        for seed in DENSE_SEEDS:
            rows[seed]["anchor"] = row(0.99 - min(REGRESSION_MARGIN, AGGREGATE_MARGIN) / 2)
        conditions, go = go_rule(rows, controls(), mixture(), diagnostic())
        self.assertTrue(go)


class TraceTests(unittest.TestCase):
    def test_counts_only_all_over_cap_refusals(self):
        text = "\n".join([
            "EXTALL accepted=true cap=64 entries=2 molecules=2 coordinates=2 maxcopies=91 over=0 groups=1:2:3,4:5:6",
            "EXTALL accepted=false cap=64 entries=2 molecules=2 coordinates=2 maxcopies=91 over=2 groups=1:2:91,4:5:91",
            "EXTALL accepted=false cap=64 entries=1 molecules=1 coordinates=1 maxcopies=91 over=1 groups=1:2:91",
        ])
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "trace.log"
            path.write_text(text)
            summary = extall_summary(path)
        self.assertEqual(summary["records"], 3)
        self.assertEqual(summary["accepted"], 1)
        self.assertEqual(summary["rejected"], 2)
        self.assertEqual(summary["anchor_refusals"], 1)


class DeclarationTests(unittest.TestCase):
    def test_arms_are_unique_and_complete(self):
        arms = declared_arms()
        self.assertEqual(len(arms), 40)
        self.assertEqual(len({label for label, _, _, _ in arms}), 40)


if __name__ == "__main__":
    unittest.main()
