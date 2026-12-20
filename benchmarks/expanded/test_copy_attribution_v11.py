"""Focused tests for the v11 necessity rule and corrected controls."""
import unittest

from benchmarks.expanded.copy_attribution_v11 import (
    CATASTROPHE, DENSE_ARMS, DENSE_SEEDS, MIXTURE_LADDER, MIXTURE_MOLECULES,
    MIXTURE_PAIRS, MIXTURE_STRATUM, RECOVERY, attribute_catastrophe,
    classify_dense, decide, declared_arms, mixture_gates, mixture_verdict,
    necessity_verdict, regressions)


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
        rows = per_seed({24400: seed_row(CATASTROPHE - 0.1, seed=0.1, ext=0.95),
                         24401: seed_row(CATASTROPHE + 0.1)})
        catastrophic, classes = classify_dense(
            {int(seed): value for seed, value in rows.items()})
        self.assertEqual(catastrophic, [24400])
        self.assertEqual(classes, {24400: "EXT"})

    def test_class_names(self):
        rows = per_seed({
            24400: seed_row(0.0, seed=0.95, ext=0.1),
            24401: seed_row(0.0, seed=0.1, ext=0.95),
            24402: seed_row(0.0, seed=0.95, ext=0.95),
            24403: seed_row(0.0, seed=0.1, ext=0.1),
        })
        _, classes = classify_dense(
            {int(seed): value for seed, value in rows.items()})
        self.assertEqual(classes, {24400: "SEED", 24401: "EXT",
                                   24402: "BOTH", 24403: "NEITHER"})


class CatastropheTests(unittest.TestCase):
    def verdict(self, classes):
        return attribute_catastrophe(classes)[0]

    def test_extension_clamp_explains_when_only_ext_recovers(self):
        self.assertEqual(self.verdict({1: "EXT", 2: "EXT"}), "EXTENSION-CLAMP")

    def test_seed_weighting_explains_when_only_seed_recovers(self):
        self.assertEqual(self.verdict({1: "SEED"}), "SEED-WEIGHTING")

    def test_both_sufficient_is_named(self):
        self.assertEqual(self.verdict({1: "BOTH"}), "BOTH-SUFFICIENT")

    def test_interaction_when_neither_alone_recovers(self):
        self.assertEqual(self.verdict({1: "NEITHER"}),
                         "INTERACTION-OR-UNEXPLAINED")

    def test_mixed_when_one_seed_needs_seed_and_another_ext(self):
        self.assertEqual(self.verdict({1: "SEED", 2: "EXT"}), "MIXED")

    def test_no_catastrophe(self):
        self.assertEqual(self.verdict({}), "NO-CATASTROPHE")


class NecessityTests(unittest.TestCase):
    def test_seed_regression_on_noncatastrophic_seed_is_seen(self):
        # on64 is fine here: this is NOT a catastrophe seed, but seed-only
        # loses the floor while ext-only keeps it.
        rows = per_seed({24400: seed_row(0.99, seed=0.0, ext=0.99)})
        seed_reg, ext_reg = regressions({int(k): v for k, v in rows.items()})
        self.assertEqual(seed_reg, [24400])
        self.assertEqual(ext_reg, [])
        self.assertEqual(necessity_verdict(seed_reg, ext_reg),
                         "EXTENSION-CLAMP")

    def test_mirror_ext_regression(self):
        rows = per_seed({24400: seed_row(0.99, seed=0.99, ext=0.0)})
        seed_reg, ext_reg = regressions({int(k): v for k, v in rows.items()})
        self.assertEqual(necessity_verdict(seed_reg, ext_reg),
                         "SEED-WEIGHTING")

    def test_both_necessary(self):
        rows = per_seed({24400: seed_row(0.99, seed=0.0, ext=0.99),
                         24401: seed_row(0.99, seed=0.99, ext=0.0)})
        seed_reg, ext_reg = regressions({int(k): v for k, v in rows.items()})
        self.assertEqual(necessity_verdict(seed_reg, ext_reg),
                         "BOTH-NECESSARY-INTERACTION")

    def test_no_signal(self):
        rows = per_seed()
        seed_reg, ext_reg = regressions({int(k): v for k, v in rows.items()})
        self.assertEqual(necessity_verdict(seed_reg, ext_reg),
                         "NO-NECESSITY-SIGNAL")

    def test_candidate_failure_is_skipped_from_necessity(self):
        rows = per_seed({24400: seed_row(0.99, seed=0.0, ext=0.0, indep=0.1)})
        seed_reg, ext_reg = regressions({int(k): v for k, v in rows.items()})
        self.assertEqual((seed_reg, ext_reg), ([], []))


class DecideTests(unittest.TestCase):
    def summary(self, rows, panel=None):
        panel = panel or mixture()
        _, classes = classify_dense({int(seed): value
                                     for seed, value in rows.items()})
        return {"validity_ok": True, "validity_failures": [],
                "classes": {str(seed): name for seed, name in classes.items()},
                "per_seed": {str(seed): value for seed, value in rows.items()},
                "mixture": panel, "mixture_gates": mixture_gates(panel)}

    def test_invalid_first(self):
        summary = {"validity_ok": False, "validity_failures": ["V3-no-umi-identity"]}
        self.assertEqual(decide(summary), ("INVALID", ["V3-no-umi-identity"]))

    def test_necessity_takes_precedence_over_catastrophe(self):
        rows = per_seed({24400: seed_row(0.0, seed=0.0, ext=0.99)})
        verdict, _ = decide(self.summary(rows))
        self.assertEqual(verdict, "EXTENSION-CLAMP")

    def test_candidate_failure(self):
        rows = per_seed({24400: seed_row(0.99, indep=0.1)})
        verdict, _ = decide(self.summary(rows))
        self.assertEqual(verdict, "CANDIDATE-FAILS-NO-ATTRIBUTION")

    def test_no_signal_falls_back_to_catastrophe(self):
        rows = per_seed({24400: seed_row(0.0, seed=0.95, ext=0.95)})
        verdict, _ = decide(self.summary(rows))
        self.assertEqual(verdict, "BOTH-SUFFICIENT")

    def test_no_signal_no_catastrophe(self):
        verdict, _ = decide(self.summary(per_seed()))
        self.assertEqual(verdict, "INCONCLUSIVE-NO-CATASTROPHE")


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

    def test_seeds_are_fresh_v11_range(self):
        self.assertEqual(DENSE_SEEDS[0], 24400)
        self.assertEqual(len(DENSE_SEEDS), 18)
        self.assertEqual(DENSE_ARMS[0], "off")


if __name__ == "__main__":
    unittest.main()
