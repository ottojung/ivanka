"""Focused tests for the v10 attribution decision rule and mixture gates."""
import unittest

from benchmarks.expanded.copy_attribution_v10 import (
    CATASTROPHE, DENSE_ARMS, DENSE_SEEDS, MIXTURE_LADDER, MIXTURE_MOLECULES,
    MIXTURE_PAIRS, MIXTURE_STRATUM, RECOVERY, attribute, classify_dense,
    decide, declared_arms, mixture_gates, mixture_verdict)


def row(truth, sha="x", contigs=1):
    return {"truth31_union_recovery": truth, "sha256": sha,
            "contig_count": contigs}


def seed_row(on64, seed=0.99, ext=0.99, indep=0.99, off=0.99):
    return {"off": row(off), "on64": row(on64), "on128": row(0.99),
            "clamp": row(0.99), "indep": row(indep), "seed": row(seed),
            "ext": row(ext)}


def per_seed(rows=None):
    base = {str(seed): seed_row(0.99) for seed in DENSE_SEEDS}
    base.update({str(seed): value for seed, value in (rows or {}).items()})
    return base


def mixture(off=0.99, on64=0.2, on128=0.9, clamp=0.99, indep=0.99,
            seed=0.5, ext=0.99):
    return {"off": row(off, "off", 1), "on64": row(on64, "on64"),
            "on128": row(on128, "on128"), "clamp": row(clamp, "clamp"),
            "indep": row(indep, "indep"), "seed": row(seed, "seed"),
            "ext": row(ext, "ext")}


class ClassifyTests(unittest.TestCase):
    def test_only_cap_catastrophes_are_classified(self):
        rows = per_seed({24300: seed_row(CATASTROPHE - 0.1, seed=0.1, ext=0.95),
                           24301: seed_row(CATASTROPHE + 0.1)})
        catastrophic, classes = classify_dense(
            {int(seed): value for seed, value in rows.items()})
        self.assertEqual(catastrophic, [24300])
        self.assertEqual(classes, {24300: "EXT"})

    def test_class_names(self):
        rows = per_seed({
            24300: seed_row(0.0, seed=0.95, ext=0.1),
            24301: seed_row(0.0, seed=0.1, ext=0.95),
            24302: seed_row(0.0, seed=0.95, ext=0.95),
            24303: seed_row(0.0, seed=0.1, ext=0.1),
        })
        _, classes = classify_dense(
            {int(seed): value for seed, value in rows.items()})
        self.assertEqual(classes, {24300: "SEED", 24301: "EXT",
                                   24302: "BOTH", 24303: "NEITHER"})


class AttributeTests(unittest.TestCase):
    def attribute(self, rows):
        catastrophic, classes = classify_dense(
            {int(seed): value for seed, value in rows.items()})
        return attribute(classes, {str(seed): value
                                  for seed, value in rows.items()})[0]

    def test_extension_clamp_explains_when_only_ext_recovers(self):
        rows = per_seed({
            24300: seed_row(0.0, seed=0.1, ext=0.95),
            24301: seed_row(0.0, seed=0.2, ext=0.99)})
        self.assertEqual(self.attribute(rows), "EXTENSION-CLAMP")

    def test_seed_weighting_explains_when_only_seed_recovers(self):
        rows = per_seed({24300: seed_row(0.0, seed=0.95, ext=0.1)})
        self.assertEqual(self.attribute(rows), "SEED-WEIGHTING")

    def test_both_sufficient_is_named(self):
        rows = per_seed({24300: seed_row(0.0, seed=0.95, ext=0.95)})
        self.assertEqual(self.attribute(rows), "BOTH-SUFFICIENT")

    def test_interaction_when_neither_alone_recovers(self):
        rows = per_seed({24300: seed_row(0.0, seed=0.1, ext=0.1, indep=0.95)})
        self.assertEqual(self.attribute(rows), "INTERACTION-OR-UNEXPLAINED")

    def test_candidate_failure_takes_precedence(self):
        rows = per_seed({24300: seed_row(0.0, seed=0.1, ext=0.1, indep=0.1)})
        self.assertEqual(self.attribute(rows), "CANDIDATE-FAILS-ON-CATASTROPHE")

    def test_mixed_when_one_seed_needs_seed_and_another_ext(self):
        rows = per_seed({
            24300: seed_row(0.0, seed=0.95, ext=0.1),
            24301: seed_row(0.0, seed=0.1, ext=0.95)})
        self.assertEqual(self.attribute(rows), "MIXED")

    def test_no_catastrophe_is_inconclusive(self):
        self.assertEqual(self.attribute(per_seed()),
                         "INCONCLUSIVE-NO-CATASTROPHE")


class MixtureTests(unittest.TestCase):
    def test_gates_and_verdicts(self):
        same128 = {**mixture(), "on128": row(0.99, "off")}
        same_clamp = {**mixture(), "clamp": row(0.99, "on128")}
        cases = [
            (mixture(off=0.1), "M0-baseline-informative",
             "MIXTURE-INVALID-DEGENERATE-BASELINE"),
            (same128, "M1-cap128-binds", "MIXTURE-CAP128-NEUTRAL"),
            (mixture(on64=0.99), "M2-cap64-harms", "MIXTURE-CAP64-NEUTRAL"),
            (same_clamp, "M3-not-a-cap-raise", "MIXTURE-CAP-RAISE-EQUIVALENT"),
        ]
        for panel, gate, verdict in cases:
            with self.subTest(gate=gate):
                gates = mixture_gates(panel)
                self.assertFalse(gates[gate])
                self.assertEqual(mixture_verdict(panel, gates), verdict)

    def test_attribution_verdicts(self):
        self.assertEqual(mixture_verdict(mixture(), mixture_gates(mixture())),
                         "MIXTURE-EXT")
        self.assertEqual(
            mixture_verdict(mixture(seed=0.95), mixture_gates(mixture(seed=0.95))),
            "MIXTURE-BOTH")


class DeclaredTests(unittest.TestCase):
    def test_arm_set_is_fixed_and_unique(self):
        arms = declared_arms()
        labels = [label for label, _, _, _ in arms]
        self.assertEqual(len(labels), len(set(labels)))
        self.assertEqual(len(labels), 7 * len(DENSE_SEEDS) + 3 + 3 + 8)

    def test_mixture_arithmetic_and_top_stratum(self):
        independent = MIXTURE_MOLECULES - MIXTURE_STRATUM * len(MIXTURE_LADDER)
        self.assertEqual(independent, 481)
        self.assertEqual(MIXTURE_PAIRS,
                         independent + MIXTURE_STRATUM * sum(MIXTURE_LADDER))
        self.assertEqual(MIXTURE_PAIRS, 12441)
        self.assertGreater(max(MIXTURE_LADDER), 128)
        self.assertGreater(RECOVERY, CATASTROPHE)

    def test_decide_reports_invalid_first(self):
        summary = {"validity_ok": False, "validity_failures": ["V1-arm-exit"]}
        self.assertEqual(decide(summary), ("INVALID", ["V1-arm-exit"]))

    def test_decide_returns_attribution(self):
        rows = per_seed({24300: seed_row(0.0, seed=0.1, ext=0.95)})
        panel = mixture()
        summary = {"validity_ok": True, "validity_failures": [],
                   "classes": {"24300": "EXT"},
                   "per_seed": rows,
                   "mixture": panel, "mixture_gates": mixture_gates(panel)}
        self.assertEqual(decide(summary), ("EXTENSION-CLAMP", []))
        self.assertEqual(summary["mixture_verdict"], "MIXTURE-EXT")
        self.assertEqual(summary["class_counts"]["EXT"], 1)
        self.assertEqual(set(summary["per_seed"]), {str(s) for s in DENSE_SEEDS})
        self.assertEqual(DENSE_ARMS[0], "off")


if __name__ == "__main__":
    unittest.main()
