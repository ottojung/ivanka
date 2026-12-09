"""Stage-policy v2 abundance-likelihood snapshot extension: promoted diagnostic.

Locks the additive contract only: the frozen v1 ``SNAPSHOT_KEYS`` and every
existing v2 mapping are untouched; the abundance-fitted, cross-fitted and
same-model uniform-weight values appear as opt-in v2 keys whose absent,
refused or (except for the uniform value, which needs no fit) uncertified
or missing-cross-fit evidence is None, never zero, while a measured zero
stays zero. Synthetic fixtures only; no patient reads.
"""
import copy
import math
import random
import unittest
from dataclasses import asdict
from pathlib import Path

from benchmarks import read_metrics_abundance_mle as model
from benchmarks import read_metrics_stage_policy as stage
from benchmarks.assembler_bench import abundance_likelihood as mle
from benchmarks.assembler_bench import exact_likelihood as exact_mod
from benchmarks.assembler_bench import metric_catalog_abundance as catalog
from benchmarks.read_metrics_oracle import Config, evaluate, rc

SITE = Path(__file__).resolve().parents[1] / "site" / "bench"


def make_base(count):
    source = {"cohort": "real", "alias": "R001", "tool": "ivanka",
              "image_sha256": "a" * 64,
              "reads": {"R1": "b" * 64, "R2": "c" * 64},
              "covered_sha256": "d" * 64, "receipt_file_sha256": "e" * 64}
    stages = {}
    for name, file, pin in (("covered", "conseq.csv", "d" * 64),
                            ("uncovered", "conseq_all.csv", "f" * 64)):
        stages[name] = {"status": "measured", "source_sha256": {file: pin},
                        "counts": {"pairs": count},
                        "values": {"seeded_mean_pair_nll_upper_bound": 4.0},
                        "provenance": "execution_pinned"}
    return {"source": source, "config": asdict(Config()),
            "sampling": {"method": "bottom-k", "sampled_pairs": count,
                         "original_pair_count": count},
            "stages": stages}


class StageV2AbundanceLikelihoodWiringTests(unittest.TestCase):
    def setUp(self):
        rng = random.Random(20261209)
        self.genome = "".join(rng.choice("ACGT") for _ in range(80))
        self.cfg = Config(k=7, min_q=15, min_pairs=1, insert_min=16,
                          insert_max=16, max_pairs=200)
        self.pairs = [
            ((self.genome[i:i + 10], "I" * 10),
             (rc(self.genome[i + 6:i + 16]), "I" * 10))
            for i in range(len(self.genome) - 15)
        ]
        self.kw = dict(cell_budget=mle.CELL_BUDGET,
                       max_matrix_entries=mle.MATRIX_LIMIT, folds=mle.FOLDS,
                       max_iterations=mle.MAX_ITERATIONS,
                       tolerance=mle.TOLERANCE)
        self.v1 = evaluate([self.genome], self.pairs, self.cfg)
        self.report = model.evaluate([self.genome], self.pairs, self.cfg,
                                     **self.kw)
        self.base = make_base(len(self.pairs))
        self.fit_value = -self.report["fitted"]["mean_log_likelihood"]
        self.held_value = -self.report["cross_fitted"][
            "mean_held_out_log_likelihood"]
        self.uniform_value = -self.report[
            "uniform_same_model_mean_log_likelihood"]
        self.assertTrue(self.report["fitted"]["converged"])
        self.assertIsNotNone(self.report["cross_fitted"])

    def proof(self, report=None, **changes):
        report = self.report if report is None else report
        pending = {
            "schema": mle.SCHEMA, "policy": mle.POLICY,
            "binding_sha256": exact_mod.digest(
                mle.binding(self.base, "covered")),
            "implementation": mle.SCIENCE, "fit_policy": mle.FIT_POLICY,
            "pairs": report["pairs"], "components": report["components"],
            "matrix_entries": report["matrix_entries"],
            "charged_cells": report["charged_cells"], "status": "pending",
            "fit_nll": None, "fit_gap_total_nats": None, "uniform_nll": None,
            "held_out_nll": None, "fold_gaps_total_nats": [],
        }
        mle.finish(pending, report)
        pending.update(changes)
        return pending

    def record(self, v1=None, v2_abundance="default"):
        if v1 is None:
            v1 = self.v1
        record = {"status": "measured", "report": v1}
        record["v2_abundance_likelihood"] = (
            self.report if v2_abundance == "default" else v2_abundance)
        return record

    def stages(self, covered=None, uncovered=None):
        return {"covered": covered or self.record(),
                "uncovered": uncovered or self.record()}

    def direct(self, covered, uncovered=None):
        return stage.v2_abundance_likelihood_snapshot_values(
            {"covered": covered, "uncovered": uncovered})

    def test_present_abundance_is_additive(self):
        stages = self.stages()
        v1_only = stage.snapshot_values(stages)
        self.assertEqual(v1_only, stage.snapshot_values(stages))
        self.assertFalse(any("abundance" in key for key in v1_only))
        likelihood_only = stage.snapshot_values(
            stages, include_v2_likelihood=True)
        self.assertFalse(any("abundance" in key for key in likelihood_only))
        with_abundance = stage.snapshot_values(
            stages, include_v2_abundance_likelihood=True)
        self.assertEqual(
            with_abundance,
            {**v1_only,
             "covered_abundance_fitted_mean_pair_nll": self.fit_value,
             "covered_abundance_cross_fitted_mean_pair_nll": self.held_value,
             "covered_abundance_uniform_mean_pair_nll": self.uniform_value,
             "uncovered_abundance_fitted_mean_pair_nll": self.fit_value,
             "uncovered_abundance_cross_fitted_mean_pair_nll": self.held_value,
             "uncovered_abundance_uniform_mean_pair_nll": self.uniform_value},
        )
        self.assertEqual(
            stage.v2_abundance_likelihood_snapshot_values(
                {"covered": self.report, "uncovered": self.report}),
            {"covered_abundance_fitted_mean_pair_nll": self.fit_value,
             "covered_abundance_cross_fitted_mean_pair_nll": self.held_value,
             "covered_abundance_uniform_mean_pair_nll": self.uniform_value,
             "uncovered_abundance_fitted_mean_pair_nll": self.fit_value,
             "uncovered_abundance_cross_fitted_mean_pair_nll": self.held_value,
             "uncovered_abundance_uniform_mean_pair_nll": self.uniform_value},
        )
        # The uniform key is pinned to the evaluator/proof uniform fields:
        # fixed equal weights over one component coincide with the fit.
        self.assertAlmostEqual(self.uniform_value, self.fit_value, places=9)
        self.assertEqual(self.proof()["uniform_nll"], self.uniform_value)
        both = stage.snapshot_values(
            stages, include_v2=True, include_v2_likelihood=True,
            include_v2_abundance_likelihood=True)
        self.assertIn("covered_molecule_kmer_recall", both)
        self.assertIn("covered_abundance_fitted_mean_pair_nll", both)

    def test_report_and_proof_map_identically(self):
        report = self.direct(self.report, self.report)
        proof = self.direct(self.proof(), self.proof())
        self.assertEqual(report, proof)
        fresh = self.proof()
        self.assertEqual(set(mle.validate(fresh, self.base, "covered")),
                         {"covered_" + mle.FIT, "covered_" + mle.HELD})
        prior_cross = {**fresh,
                       "implementation": mle.PRE_CANCELLATION_SCIENCE,
                       "held_out_nll": None,
                       "fold_gaps_total_nats": [None, 0., 0., 0., 0.]}
        prior_values = self.direct(prior_cross)
        self.assertEqual(prior_values["covered_" + mle.FIT], self.fit_value)
        self.assertIsNone(prior_values["covered_" + mle.HELD])
        self.assertEqual(
            prior_values["covered_abundance_uniform_mean_pair_nll"],
            self.uniform_value)
        cross_completion = mle.complete_crossfit(
            prior_cross, fresh, self.base, "covered")
        self.assertEqual(self.direct(cross_completion, cross_completion),
                         report)
        prior_fit = {**fresh,
                     "implementation": mle.PRE_CANCELLATION_SCIENCE,
                     "status": "uncertified", "fit_nll": None,
                     "fit_gap_total_nats": mle.TOLERANCE * 10,
                     "held_out_nll": None, "fold_gaps_total_nats": []}
        self.assertEqual(mle.validate(prior_fit, self.base, "covered"), {})
        # An uncertified prior still publishes its uniform-weight value:
        # fixed weights need no fit certificate, and the fit completion
        # below must preserve it exactly.
        self.assertEqual(self.direct(prior_fit),
                         {"covered_" + mle.FIT: None,
                          "covered_" + mle.HELD: None,
                          "covered_abundance_uniform_mean_pair_nll":
                              self.uniform_value,
                          "uncovered_" + mle.FIT: None,
                          "uncovered_" + mle.HELD: None,
                          "uncovered_abundance_uniform_mean_pair_nll": None})
        fit_completion = mle.complete_fit(
            prior_fit, fresh, self.base, "covered")
        self.assertEqual(self.direct(fit_completion, fit_completion), report)

    def test_absent_empty_no_reads_and_refusals(self):
        missing = self.stages(
            covered=self.record(v2_abundance=None),
            uncovered=self.record(v2_abundance=None))
        values = stage.snapshot_values(
            missing, include_v2_abundance_likelihood=True)
        for prefix in stage.PRODUCTION_STAGES:
            for key in stage.V2_ABUNDANCE_LIKELIHOOD_SNAPSHOT_KEYS:
                self.assertIsNone(values[f"{prefix}_{key}"])
        # An old record without the slot stays readable and missing.
        old = {"covered": {"status": "measured", "report": self.v1},
               "uncovered": {"status": "measured", "report": self.v1}}
        old_values = stage.snapshot_values(
            old, include_v2_abundance_likelihood=True)
        for prefix in stage.PRODUCTION_STAGES:
            for key in stage.V2_ABUNDANCE_LIKELIHOOD_SNAPSHOT_KEYS:
                self.assertIsNone(old_values[f"{prefix}_{key}"])
        # An empty assembly with reads stays measured (pure-noise model).
        empty = model.evaluate([], self.pairs, self.cfg, **self.kw)
        empty_values = self.direct(empty)
        self.assertAlmostEqual(empty_values["covered_" + mle.FIT],
                               20 * math.log(4), places=4)
        self.assertAlmostEqual(empty_values["covered_" + mle.HELD],
                               20 * math.log(4), places=4)
        # With no components the uniform value is that same pure-noise
        # mean, matching the proof family's uniform field for an empty
        # assembly even though the evaluator leaves its uniform field empty.
        self.assertAlmostEqual(
            empty_values["covered_abundance_uniform_mean_pair_nll"],
            20 * math.log(4), places=4)
        empty_proof = self.proof(report=empty)
        self.assertEqual(self.direct(empty_proof)["covered_abundance_uniform_mean_pair_nll"],
                         empty_values["covered_abundance_uniform_mean_pair_nll"])
        self.assertIsNone(empty_values["uncovered_" + mle.FIT])
        self.assertIsNone(
            empty_values["uncovered_abundance_uniform_mean_pair_nll"])
        # With no components the cross-fitted value independently bounds
        # the fitted one: a tampered pure-noise mean is refused.
        bad_empty = copy.deepcopy(empty)
        bad_empty["fitted"]["mean_log_likelihood"] = -999.0
        with self.assertRaises(ValueError):
            self.direct(bad_empty, bad_empty)
        # The same tamper under an uncertified flag must not slip the
        # derived uniform value past the cross-fitted corroboration.
        bad_empty_uncertified = copy.deepcopy(bad_empty)
        bad_empty_uncertified["fitted"]["converged"] = False
        with self.assertRaises(ValueError):
            self.direct(bad_empty_uncertified, bad_empty_uncertified)
        # With no components the evaluator uniform field must stay empty;
        # a populated field is malformed, never a substitute uniform value.
        bad_empty_uniform = copy.deepcopy(empty)
        bad_empty_uniform[
            "uniform_same_model_mean_log_likelihood"] = -30.0
        with self.assertRaises(ValueError):
            self.direct(bad_empty_uniform, bad_empty_uniform)
        # One-pair empty assembly has no held-out corroboration: certified
        # it publishes the pure-noise uniform, uncertified it is missing.
        empty_one = model.evaluate([], self.pairs[:1], self.cfg, **self.kw)
        self.assertIsNotNone(self.direct(empty_one)[
            "covered_abundance_uniform_mean_pair_nll"])
        empty_one_uncertified = copy.deepcopy(empty_one)
        empty_one_uncertified["fitted"]["converged"] = False
        uncertified_one = self.direct(empty_one_uncertified,
                                      empty_one_uncertified)
        self.assertIsNone(uncertified_one["covered_" + mle.FIT])
        self.assertIsNone(
            uncertified_one["covered_abundance_uniform_mean_pair_nll"])
        # Empty assembly with no reads is missing, never zero.
        empty_no_reads = model.evaluate([], [], self.cfg, **self.kw)
        self.assertEqual(empty_no_reads["fitted"]["status"], "no_components")
        self.assertIsNone(self.direct(empty_no_reads)["covered_" + mle.FIT])
        # No reads is unavailable, never zero, for both v1 and abundance.
        no_reads_v1 = evaluate([self.genome], [], self.cfg)
        no_reads = model.evaluate([self.genome], [], self.cfg, **self.kw)
        self.assertIsNone(self.direct(no_reads, no_reads)["covered_" + mle.FIT])
        self.assertIsNone(self.direct(no_reads, no_reads)[
            "covered_abundance_uniform_mean_pair_nll"])
        bad_no_reads = copy.deepcopy(no_reads)
        bad_no_reads["charged_cells"] = 1
        with self.assertRaises(ValueError):
            self.direct(bad_no_reads, bad_no_reads)
        values = stage.snapshot_values(
            self.stages(
                covered=self.record(v1=no_reads_v1, v2_abundance=no_reads),
                uncovered=self.record(v1=no_reads_v1, v2_abundance=no_reads)),
            include_v2_abundance_likelihood=True)
        for prefix in stage.PRODUCTION_STAGES:
            for key in stage.V2_ABUNDANCE_LIKELIHOOD_SNAPSHOT_KEYS:
                self.assertIsNone(values[f"{prefix}_{key}"])
        # One pair measures the fit but has no cross-fit.
        one = model.evaluate([self.genome], self.pairs[:1], self.cfg, **self.kw)
        one_values = self.direct(one)
        self.assertEqual(one_values["covered_" + mle.FIT], self.fit_value)
        self.assertIsNone(one_values["covered_" + mle.HELD])
        self.assertEqual(one_values["covered_abundance_uniform_mean_pair_nll"],
                         -one["uniform_same_model_mean_log_likelihood"])
        one_proof = self.proof(report=one)
        self.assertEqual(self.direct(one_proof), one_values)
        # Budget and matrix refusals and uncertified fits are missingness.
        refusals = (
            self.proof(status="budget_exceeded",
                       charged_cells=mle.CELL_BUDGET + 1, fit_nll=None,
                       uniform_nll=None, held_out_nll=None,
                       fit_gap_total_nats=None, fold_gaps_total_nats=[]),
            self.proof(status="matrix_exceeded", components=20000,
                       matrix_entries=len(self.pairs) * 20000,
                       charged_cells=0, fit_nll=None, uniform_nll=None,
                       held_out_nll=None, fit_gap_total_nats=None,
                       fold_gaps_total_nats=[]),
            self.proof(status="uncertified", fit_nll=None, held_out_nll=None,
                       fit_gap_total_nats=mle.TOLERANCE * 10,
                       fold_gaps_total_nats=[]),
        )
        for refusal in refusals[:2]:
            values = self.direct(refusal, refusal)
            self.assertEqual(values["covered_" + mle.FIT], None)
            self.assertIsNone(values["covered_" + mle.HELD])
            self.assertIsNone(
                values["covered_abundance_uniform_mean_pair_nll"])
        # An uncertified proof drops the fitted values but keeps the
        # uniform bound its completed calculation already validated.
        uncertified_values = self.direct(refusals[2], refusals[2])
        self.assertIsNone(uncertified_values["covered_" + mle.FIT])
        self.assertIsNone(uncertified_values["covered_" + mle.HELD])
        self.assertEqual(
            uncertified_values["covered_abundance_uniform_mean_pair_nll"],
            self.uniform_value)

    def test_zero_evidence_stays_zero(self):
        zero = self.proof(fit_nll=0.0, uniform_nll=0.0, held_out_nll=0.0,
                          fit_gap_total_nats=0.0,
                          fold_gaps_total_nats=[0.0] * mle.FOLDS)
        self.assertEqual(mle.validate(zero, self.base, "covered")
                         ["covered_" + mle.FIT], 0.0)
        values = self.direct(zero, zero)
        for prefix in stage.PRODUCTION_STAGES:
            for key in stage.V2_ABUNDANCE_LIKELIHOOD_SNAPSHOT_KEYS:
                self.assertEqual(values[f"{prefix}_{key}"], 0.0)
                self.assertIsNotNone(values[f"{prefix}_{key}"])

    def test_scientific_fixtures(self):
        # A substitution in the sole contig worsens the fitted value.
        mutated = self.genome[:10] + ("A" if self.genome[10] != "A" else "C") \
            + self.genome[11:]
        mutated_values = self.direct(
            model.evaluate([mutated], self.pairs, self.cfg, **self.kw))
        self.assertGreater(mutated_values["covered_" + mle.FIT],
                           self.fit_value)
        # With one component the uniform weights are the only weights, so
        # the uniform value worsens with the substitution exactly as the fit.
        self.assertGreater(
            mutated_values["covered_abundance_uniform_mean_pair_nll"],
            self.uniform_value)
        # Reads from an unrelated genome are unexplained (near pure noise).
        other_rng = random.Random(7)
        other = "".join(other_rng.choice("ACGT") for _ in range(80))
        other_pairs = [((other[i:i + 10], "I" * 10),
                        (rc(other[i + 6:i + 16]), "I" * 10))
                       for i in range(len(other) - 15)]
        foreign = self.direct(
            model.evaluate([self.genome], other_pairs, self.cfg, **self.kw))
        self.assertGreater(foreign["covered_" + mle.FIT], self.fit_value + 10)
        self.assertGreater(
            foreign["covered_abundance_uniform_mean_pair_nll"],
            self.uniform_value + 10)
        # Exact and reverse-complement duplicates collapse to one component
        # and earn no extra weight.
        duplicate_report = model.evaluate(
            [self.genome, self.genome, rc(self.genome)], self.pairs,
            self.cfg, **self.kw)
        self.assertEqual(duplicate_report["components"], 1)
        self.assertEqual(self.direct(duplicate_report)["covered_" + mle.FIT],
                         self.fit_value)
        self.assertEqual(
            self.direct(duplicate_report)[
                "covered_abundance_uniform_mean_pair_nll"],
            self.uniform_value)
        # An extraneous contig can be fitted to zero weight: never worse
        # than the same-model uniform value, and equal to the perfect fit.
        two_report = model.evaluate([self.genome, other], self.pairs,
                                    self.cfg, **self.kw)
        self.assertEqual(two_report["components"], 2)
        two_values = self.direct(two_report)
        uniform_nll = -two_report["uniform_same_model_mean_log_likelihood"]
        self.assertLessEqual(two_values["covered_" + mle.FIT],
                             uniform_nll + 1e-8)
        self.assertEqual(
            two_values["covered_abundance_uniform_mean_pair_nll"],
            uniform_nll)
        # Fixed uniform weights cannot discard the extraneous contig, so
        # the uniform value is strictly worse than the fitted optimum here.
        self.assertGreater(
            two_values["covered_abundance_uniform_mean_pair_nll"],
            two_values["covered_" + mle.FIT])
        self.assertAlmostEqual(two_values["covered_" + mle.FIT],
                               self.fit_value, places=6)
        self.assertAlmostEqual(two_values["covered_" + mle.HELD],
                               self.held_value, places=6)

    def test_denominator_and_shape_fail_closed(self):
        slim = model.evaluate([self.genome], self.pairs[:10], self.cfg,
                              **self.kw)
        self.assertEqual(slim["pairs"], 10)
        with self.assertRaises(ValueError):
            stage.snapshot_values(
                self.stages(covered=self.record(v2_abundance=slim),
                            uncovered=self.record(v2_abundance=slim)),
                include_v2_abundance_likelihood=True)
        with self.assertRaises(ValueError):
            self.direct(self.report, slim)
        with self.assertRaises(ValueError):
            stage.v2_abundance_likelihood_snapshot_values(
                {"covered": {"status": "measured"}, "uncovered": None})
        with self.assertRaises(ValueError):
            stage.v2_abundance_likelihood_snapshot_values({"covered": None})
        with self.assertRaises(ValueError):
            stage.v2_abundance_likelihood_snapshot_values(
                {"covered": None, "uncovered": None, "native": None})
        # An unavailable v1 stage cannot carry abundance evidence when the
        # extension is requested; without the flag it is ignored as before.
        legacy = stage.snapshot_values(
            {"covered": {"status": "unavailable", "report": None,
                         "v2_abundance_likelihood": self.report},
             "uncovered": {"status": "unavailable", "report": None}})
        self.assertTrue(all(value is None for value in legacy.values()))
        with self.assertRaises(ValueError):
            stage.snapshot_values(
                {"covered": {"status": "unavailable", "report": None,
                             "v2_abundance_likelihood": self.report},
                 "uncovered": {"status": "unavailable", "report": None}},
                include_v2_abundance_likelihood=True)

    def test_malformed_proofs_fail_closed(self):
        fresh = self.proof()
        bad_fit_policy = {**mle.FIT_POLICY,
                          "tolerance_total_nats": mle.TOLERANCE * 1000}
        bad_implementation = {
            **mle.SCIENCE,
            "benchmarks.read_metrics_abundance_mle": "0" * 64}
        prior_cross = {**fresh,
                       "implementation": mle.PRE_CANCELLATION_SCIENCE,
                       "held_out_nll": None,
                       "fold_gaps_total_nats": [None, 0., 0., 0., 0.]}
        bad_proofs = (
            {key: value for key, value in fresh.items() if key != "fit_nll"},
            {**fresh, "extra": 1},
            {**fresh, "policy": "other-policy"},
            {**fresh, "binding_sha256": "not-a-digest"},
            {**fresh, "implementation": {}},
            {**fresh, "implementation": bad_implementation},
            {**fresh, "fit_policy": bad_fit_policy},
            {**fresh, "pairs": -1},
            {**fresh, "pairs": len(self.pairs) - 1},
            {**fresh, "components": -1},
            {**fresh, "matrix_entries": 100},
            {**fresh, "charged_cells": -1},
            {**fresh, "status": "pending"},
            {**fresh, "status": "nonsense"},
            {**fresh, "status": "measured", "fit_nll": None},
            {**fresh, "status": "measured", "fit_nll": -1.0},
            {**fresh, "status": "measured", "fit_nll": float("nan")},
            {**fresh, "status": "measured", "fit_nll": math.inf},
            {**fresh, "status": "measured", "fit_nll": True},
            {**fresh, "status": "measured", "fit_nll": 10 ** 400},
            {**fresh, "status": "measured", "uniform_nll": None},
            {**fresh, "status": "measured", "uniform_nll": -1.0},
            {**fresh, "status": "measured", "uniform_nll": float("nan")},
            {**fresh, "status": "measured", "uniform_nll": True},
            {**fresh, "status": "measured", "uniform_nll": 10 ** 400},
            {**fresh, "status": "measured",
             "fit_nll": fresh["uniform_nll"] + 1.0},
            {**fresh, "status": "uncertified", "fit_nll": None,
             "held_out_nll": None, "uniform_nll": -1.0,
             "fit_gap_total_nats": mle.TOLERANCE * 10,
             "fold_gaps_total_nats": []},
            {**fresh, "status": "measured",
             "fit_gap_total_nats": mle.TOLERANCE * 10},
            {**fresh, "status": "measured", "fit_gap_total_nats": None},
            {**fresh, "status": "measured",
             "charged_cells": mle.CELL_BUDGET + 1},
            {**fresh, "held_out_nll": 1.0,
             "fold_gaps_total_nats": [None, 0., 0., 0., 0.]},
            {**fresh, "held_out_nll": None},
            {**fresh, "fold_gaps_total_nats": []},
            {**fresh, "fold_gaps_total_nats": [-1.0, 0., 0., 0., 0.]},
            {**fresh, "fold_gaps_total_nats": [float("nan"), 0., 0., 0., 0.]},
            {**fresh, "status": "budget_exceeded", "fit_nll": 1.0},
            {**fresh, "status": "no_reads"},
            {**fresh, "status": "matrix_exceeded"},
            {**fresh, "schema": mle.COMPLETION_SCHEMA},
            # Completion histories must reconstruct their exact prior.
            {**mle.complete_crossfit(prior_cross, fresh, self.base,
                                     "covered"),
             "fit_nll": fresh["fit_nll"] * 0.9},
            {**mle.complete_crossfit(prior_cross, fresh, self.base,
                                     "covered"),
             "prior_incomplete": fresh},
            {**mle.complete_crossfit(prior_cross, fresh, self.base,
                                     "covered"),
             "implementation": mle.PRE_CANCELLATION_SCIENCE},
            {**mle.complete_crossfit(prior_cross, fresh, self.base,
                                     "covered"),
             "prior_incomplete": {**prior_cross,
                                  "implementation": mle.SCIENCE}},
            {**mle.complete_crossfit(prior_cross, fresh, self.base,
                                     "covered"),
             "held_out_nll": 10 ** 400},
            # A completion must preserve the uniform value it inherited.
            {**mle.complete_crossfit(prior_cross, fresh, self.base,
                                     "covered"),
             "uniform_nll": fresh["uniform_nll"] + 1.0},
            {**mle.complete_fit(
                {**fresh,
                 "implementation": mle.PRE_CANCELLATION_SCIENCE,
                 "status": "uncertified", "fit_nll": None,
                 "fit_gap_total_nats": mle.TOLERANCE * 10,
                 "held_out_nll": None, "fold_gaps_total_nats": []},
                fresh, self.base, "covered"),
             "uniform_nll": fresh["uniform_nll"] + 1.0},
        )
        for bad in bad_proofs:
            with self.assertRaises(ValueError, msg=str(bad)[:200]):
                self.direct(bad, bad)

    def test_malformed_reports_fail_closed(self):
        def tampered(mutate):
            bad = copy.deepcopy(self.report)
            mutate(bad)
            return bad

        def set_fitted(key, value):
            return lambda bad: bad["fitted"].__setitem__(key, value)

        def set_fold(index, key, value):
            def mutate(bad):
                bad["cross_fitted"]["per_fold"][index][key] = value
            return mutate

        def set_cross(key, value):
            return lambda bad: bad["cross_fitted"].__setitem__(key, value)

        bad_reports = (
            {**self.report, "schema": "other-schema"},
            {**self.report, "config": {**self.report["config"], "k": 0}},
            {**self.report, "qualification_claim": True},
            {**self.report, "noise_fitted": True},
            {**self.report, "noise": 0.5},
            {**self.report, "pairs": 1},
            {**self.report, "matrix_entries": 100},
            {**self.report, "charged_cells": self.report["cell_budget"] + 1},
            {**self.report, "max_matrix_entries": 1},
            {key: value for key, value in self.report.items()
             if key != "config"},
            {**self.report,
             "uniform_same_model_mean_log_likelihood": None},
            {**self.report,
             "uniform_same_model_mean_log_likelihood": 1.0},
            {**self.report,
             "uniform_same_model_mean_log_likelihood": float("nan")},
            tampered(set_fitted("converged", "yes")),
            tampered(set_fitted("gradient_gap_upper_bound_nats",
                                float("nan"))),
            tampered(set_fitted("gradient_gap_upper_bound_nats", -1.0)),
            tampered(set_fitted("mean_log_likelihood", 1.0)),
            tampered(set_fitted("mean_log_likelihood", -100.0)),
            tampered(set_fitted("status", "pending")),
            tampered(set_cross("folds", 4)),
            tampered(set_cross("score_kind", "other")),
            tampered(lambda bad: bad["cross_fitted"]
                     .__setitem__("per_fold",
                                  bad["cross_fitted"]["per_fold"][:4])),
            tampered(set_fold(0, "held_out_pairs", 14)),
            tampered(set_fold(0, "held_out_pairs", 10 ** 400)),
            tampered(set_fold(0, "mean_held_out_log_likelihood", 0.0)),
            tampered(set_cross("all_training_fits_converged", False)),
            tampered(set_cross("total_held_out_log_likelihood",
                               self.report["cross_fitted"]
                               ["total_held_out_log_likelihood"] + 1)),
            tampered(set_cross("mean_held_out_log_likelihood", 0.0)),
            tampered(lambda bad: bad["cross_fitted"]["per_fold"][0]["fit"]
                     .__setitem__("converged", "yes")),
            tampered(lambda bad: bad["cross_fitted"]["per_fold"][0]["fit"]
                     .__setitem__("gradient_gap_upper_bound_nats", -1.0)),
        )
        for bad in bad_reports:
            with self.assertRaises(ValueError, msg=str(bad)[:200]):
                self.direct(bad, bad)
        for bad in ([], "nonsense"):
            with self.assertRaises(ValueError):
                self.direct(bad, bad)

    def test_uncertified_evaluator_fits_are_missing_not_zero(self):
        # An uncertified main fit drops both values; an uncertified
        # training fold drops only the cross-fitted value. Neither is a
        # malformed report, and neither may invent a number.
        def tampered(mutate):
            bad = copy.deepcopy(self.report)
            mutate(bad)
            return bad

        def set_fold_fit(index, key, value):
            def mutate(bad):
                bad["cross_fitted"]["per_fold"][index]["fit"][key] = value
            return mutate

        main_uncertified = (
            tampered(lambda bad: bad["fitted"]
                     .__setitem__("converged", False)),
            tampered(lambda bad: bad["fitted"].__setitem__(
                "gradient_gap_upper_bound_nats", mle.TOLERANCE * 10)),
            tampered(lambda bad: bad["fitted"].__setitem__(
                "gradient_gap_upper_bound_nats", None)),
        )
        for bad in main_uncertified:
            values = self.direct(bad, bad)
            self.assertIsNone(values["covered_" + mle.FIT])
            self.assertIsNone(values["covered_" + mle.HELD])
            # Fixed uniform weights need no fit certificate, so the
            # uniform value survives an uncertified fit; it is the bound
            # the uncertified fit failed to reach, not a fitted value.
            self.assertEqual(
                values["covered_abundance_uniform_mean_pair_nll"],
                self.uniform_value)
        fold_gap = tampered(set_fold_fit(
            0, "gradient_gap_upper_bound_nats", mle.TOLERANCE * 10))
        values = self.direct(fold_gap, fold_gap)
        self.assertEqual(values["covered_" + mle.FIT], self.fit_value)
        self.assertIsNone(values["covered_" + mle.HELD])
        self.assertEqual(values["covered_abundance_uniform_mean_pair_nll"],
                         self.uniform_value)
        fold_unconverged = tampered(set_fold_fit(0, "converged", False))
        fold_unconverged["cross_fitted"]["all_training_fits_converged"] = False
        values = self.direct(fold_unconverged, fold_unconverged)
        self.assertEqual(values["covered_" + mle.FIT], self.fit_value)
        self.assertIsNone(values["covered_" + mle.HELD])
        self.assertEqual(values["covered_abundance_uniform_mean_pair_nll"],
                         self.uniform_value)

    def test_old_mappings_remain_backward_compatible(self):
        # Single snapshot-keys definition: the proof family's published
        # FIT/HELD names plus the snapshot-only uniform key, pinned here so
        # a drift in either definition fails closed.
        self.assertEqual(tuple(stage.V2_ABUNDANCE_LIKELIHOOD_SNAPSHOT_KEYS),
                         (mle.FIT, mle.HELD,
                          "abundance_uniform_mean_pair_nll"))
        expected = {stage_name + "_" + key for stage_name in ("covered",)
                    for key in (mle.FIT, mle.HELD)}
        self.assertEqual(
            {key for key in mle.METRICS if key.startswith("covered_")},
            expected)
        # The uniform key is snapshot-only staging: the proof family does
        # not publish it as a metric yet, so retained diagnostics and the
        # catalogue are unchanged by this wiring.
        self.assertNotIn("covered_abundance_uniform_mean_pair_nll",
                         mle.METRICS)
        groups = (stage.SNAPSHOT_KEYS, stage.V2_SNAPSHOT_KEYS,
                  stage.V2_CONTINUITY_SNAPSHOT_KEYS,
                  stage.V2_PAIRED_CONSISTENCY_SNAPSHOT_KEYS,
                  stage.V2_LIKELIHOOD_SNAPSHOT_KEYS,
                  stage.V2_ABUNDANCE_LIKELIHOOD_SNAPSHOT_KEYS)
        for index, first in enumerate(groups):
            for second in groups[index + 1:]:
                self.assertFalse(set(first) & set(second))
        old = self.stages(covered=self.record(v2_abundance=None),
                          uncovered=self.record(v2_abundance=None))
        legacy = stage.snapshot_values(old)
        for flag in ("include_v2", "include_v2_continuity",
                     "include_v2_paired_consistency",
                     "include_v2_likelihood"):
            self.assertEqual(
                stage.snapshot_values(old, **{flag: True}),
                stage.snapshot_values(
                    old, **{flag: True,
                            "include_v2_abundance_likelihood": False}))
        self.assertFalse(any("abundance" in key for key in legacy))
        self.assertEqual(stage.snapshot_values(self.stages()), legacy)

    def test_policy_schema_matches_catalog_and_site(self):
        policy = stage.describe_v2_abundance_likelihood_policy()
        self.assertEqual(policy["schema"], mle.SCHEMA)
        self.assertEqual(policy["policy"], mle.POLICY)
        self.assertEqual(set(policy["metrics"]),
                         set(stage.V2_ABUNDANCE_LIKELIHOOD_SNAPSHOT_KEYS))
        names = catalog.catalog()
        details = catalog.explanations()
        descriptions = (SITE / "metric_descriptions.js").read_text()
        categories = (SITE / "metric_categories.js").read_text()
        for prefix in stage.PRODUCTION_STAGES:
            for key in (mle.FIT, mle.HELD):
                metric = policy["metrics"][key]
                label, unit = names[f"{prefix}_{key}"]
                self.assertTrue(label)
                self.assertEqual(metric["unit"], unit)
                self.assertEqual(metric["direction"],
                                 details[f"{prefix}_{key}"][3])
                self.assertTrue(details[f"{prefix}_{key}"][1])
                for field in ("unit", "direction", "denominator", "missing",
                              "model", "evidence", "limitation"):
                    self.assertTrue(metric[field], f"{key}.{field}")
                self.assertIn(f'"{prefix}_{key}"', descriptions)
                self.assertIn(f'"{prefix}_{key}"', categories)
            # The uniform key is described by this policy but is not yet a
            # catalogue/website metric: pin that staging explicitly so the
            # catalogue increment cannot land half-wired.
            uniform = policy["metrics"][
                "abundance_uniform_mean_pair_nll"]
            self.assertEqual(uniform["unit"], "nats / pair")
            self.assertEqual(uniform["direction"], "lower")
            for field in ("unit", "direction", "denominator", "missing",
                          "model", "evidence", "limitation"):
                self.assertTrue(uniform[field], f"uniform.{field}")
            self.assertNotIn(f"{prefix}_abundance_uniform_mean_pair_nll",
                             names)
            self.assertNotIn(f"{prefix}_abundance_uniform_mean_pair_nll",
                             details)


if __name__ == "__main__":
    unittest.main()
