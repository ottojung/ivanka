"""Stage-policy v2 exact-likelihood snapshot extension: promoted diagnostic.

Locks the additive contract only: the frozen v1 ``SNAPSHOT_KEYS`` and the
existing v2 support mappings are untouched; the exact fixed-prior likelihood
appears as an opt-in v2 key whose absent, refused or no-reads evidence is
None, never zero, while a measured zero stays zero. Synthetic fixtures only;
no patient reads.
"""
import math
import random
import unittest
from pathlib import Path

from benchmarks import read_metrics_exact_factorized as exact
from benchmarks import read_metrics_stage_policy as stage
from benchmarks.assembler_bench import exact_likelihood
from benchmarks.assembler_bench import metric_catalog_likelihood as catalog
from benchmarks.read_metrics_oracle import Config, evaluate, rc

SITE = Path(__file__).resolve().parents[1] / "site" / "bench"
QUAL = "I"


class StageV2LikelihoodWiringTests(unittest.TestCase):
    def setUp(self):
        rng = random.Random(20261209)
        self.genome = "".join(rng.choice("ACGT") for _ in range(80))
        self.cfg = Config(k=7, min_q=15, min_pairs=1, insert_min=16,
                          insert_max=16, max_pairs=200)
        self.pairs = [
            ((self.genome[i:i + 10], QUAL * 10),
             (rc(self.genome[i + 6:i + 16]), QUAL * 10))
            for i in range(len(self.genome) - 15)
        ]
        self.v1 = evaluate([self.genome], self.pairs, self.cfg)
        self.exact = exact.evaluate([self.genome], self.pairs, self.cfg)
        self.assertEqual(self.exact["exact_status"], "measured")
        self.assertIsNotNone(self.exact["exact_mean_pair_nll"])

    def record(self, v1=None, v2_likelihood="default"):
        if v1 is None:
            v1 = self.v1
        record = {"status": "measured", "report": v1}
        if v2_likelihood != "default":
            record["v2_likelihood"] = v2_likelihood
        else:
            record["v2_likelihood"] = self.exact
        return record

    def stages(self, covered=None, uncovered=None):
        return {"covered": covered or self.record(),
                "uncovered": uncovered or self.record()}

    def proof(self, report=None, **changes):
        report = self.exact if report is None else report
        proof = {
            "schema": exact_likelihood.SCHEMA,
            "policy": exact_likelihood.POLICY,
            "binding_sha256": "a" * 64,
            "implementation": {
                "benchmarks.read_metrics_exact_factorized": "b" * 64},
            "cell_budget": exact_likelihood.CELL_BUDGET,
            "charged_cells": report["charged_cells"],
            "pairs": report["pairs"],
            "status": report["exact_status"],
            "value": report["exact_mean_pair_nll"],
        }
        proof.update(changes)
        return proof

    def refusal(self):
        return self.proof(
            cell_budget=exact_likelihood.CELL_BUDGET,
            charged_cells=exact_likelihood.CELL_BUDGET + 1,
            status="budget_exceeded", value=None)

    def test_present_likelihood_is_additive(self):
        stages = self.stages()
        v1_only = stage.snapshot_values(stages)
        self.assertEqual(v1_only, stage.snapshot_values(stages))
        self.assertNotIn("covered_exact_mean_pair_nll", v1_only)
        kmer_only = stage.snapshot_values(stages, include_v2=True)
        self.assertNotIn("covered_exact_mean_pair_nll", kmer_only)
        with_likelihood = stage.snapshot_values(
            stages, include_v2_likelihood=True)
        value = self.exact["exact_mean_pair_nll"]
        self.assertEqual(
            with_likelihood,
            {**v1_only,
             "covered_exact_mean_pair_nll": value,
             "uncovered_exact_mean_pair_nll": value},
        )
        self.assertEqual(
            stage.v2_likelihood_snapshot_values(
                {"covered": self.exact, "uncovered": self.exact}),
            {"covered_exact_mean_pair_nll": value,
             "uncovered_exact_mean_pair_nll": value},
        )
        both = stage.snapshot_values(
            stages, include_v2=True, include_v2_likelihood=True)
        self.assertIn("covered_molecule_kmer_recall", both)
        self.assertIn("covered_exact_mean_pair_nll", both)

    def test_report_and_proof_map_identically(self):
        report = stage.v2_likelihood_snapshot_values(
            {"covered": self.exact, "uncovered": self.exact})
        proof = stage.v2_likelihood_snapshot_values(
            {"covered": self.proof(), "uncovered": self.proof()})
        self.assertEqual(report, proof)
        prior = self.refusal()
        retry = {
            "schema": exact_likelihood.RETRY_SCHEMA,
            "policy": prior["policy"],
            "binding_sha256": prior["binding_sha256"],
            "implementation": prior["implementation"],
            "cell_budget": exact_likelihood.RETRY_CELL_BUDGET,
            "charged_cells": prior["charged_cells"] + 10,
            "pairs": prior["pairs"],
            "status": "measured",
            "value": 1.5,
            "prior_refusal": prior,
        }
        self.assertTrue(exact_likelihood.is_budget_retry(prior, retry))
        self.assertEqual(
            stage.v2_likelihood_snapshot_values(
                {"covered": retry, "uncovered": retry}),
            {"covered_exact_mean_pair_nll": 1.5,
             "uncovered_exact_mean_pair_nll": 1.5},
        )

    def test_absent_empty_no_reads_and_refusal(self):
        missing = self.stages(covered=self.record(v2_likelihood=None),
                              uncovered=self.record(v2_likelihood=None))
        values = stage.snapshot_values(
            missing, include_v2_likelihood=True)
        for prefix in stage.PRODUCTION_STAGES:
            for key in stage.V2_LIKELIHOOD_SNAPSHOT_KEYS:
                self.assertIsNone(values[f"{prefix}_{key}"])
        # An old record without the slot stays readable and missing.
        old = {"covered": {"status": "measured", "report": self.v1},
               "uncovered": {"status": "measured", "report": self.v1}}
        old_values = stage.snapshot_values(old, include_v2_likelihood=True)
        for prefix in stage.PRODUCTION_STAGES:
            for key in stage.V2_LIKELIHOOD_SNAPSHOT_KEYS:
                self.assertIsNone(old_values[f"{prefix}_{key}"])
        # An empty assembly with reads stays measured (pure-noise model).
        empty = exact.evaluate([], self.pairs, self.cfg)
        self.assertEqual(empty["exact_status"], "measured")
        self.assertIsNotNone(empty["exact_mean_pair_nll"])
        self.assertIsNone(
            stage.v2_likelihood_snapshot_values(
                {"covered": empty, "uncovered": None})
            ["uncovered_exact_mean_pair_nll"])
        # No reads is unavailable, never zero, for both v1 and likelihood.
        no_reads_v1 = evaluate([self.genome], [], self.cfg)
        no_reads = exact.evaluate([self.genome], [], self.cfg)
        self.assertEqual(no_reads["exact_status"], "no_reads")
        self.assertIsNone(no_reads["exact_mean_pair_nll"])
        values = stage.snapshot_values(
            self.stages(
                covered=self.record(v1=no_reads_v1, v2_likelihood=no_reads),
                uncovered=self.record(v1=no_reads_v1, v2_likelihood=no_reads)),
            include_v2_likelihood=True)
        for prefix in stage.PRODUCTION_STAGES:
            for key in stage.V2_LIKELIHOOD_SNAPSHOT_KEYS:
                self.assertIsNone(values[f"{prefix}_{key}"])
        # Budget refusal is explicit missingness, never a numeric fallback.
        refusal = self.refusal()
        values = stage.snapshot_values(
            self.stages(covered=self.record(v2_likelihood=refusal),
                        uncovered=self.record(v2_likelihood=refusal)),
            include_v2_likelihood=True)
        for prefix in stage.PRODUCTION_STAGES:
            for key in stage.V2_LIKELIHOOD_SNAPSHOT_KEYS:
                self.assertIsNone(values[f"{prefix}_{key}"])

    def test_zero_evidence_stays_zero(self):
        zero = self.proof(value=0.0)
        self.assertEqual(zero["status"], "measured")
        values = stage.snapshot_values(
            self.stages(covered=self.record(v2_likelihood=zero),
                        uncovered=self.record(v2_likelihood=zero)),
            include_v2_likelihood=True)
        for prefix in stage.PRODUCTION_STAGES:
            for key in stage.V2_LIKELIHOOD_SNAPSHOT_KEYS:
                self.assertEqual(values[f"{prefix}_{key}"], 0.0)
                self.assertIsNotNone(values[f"{prefix}_{key}"])

    def test_denominator_and_shape_fail_closed(self):
        slim = exact.evaluate(
            [self.genome], self.pairs[:10], self.cfg)
        self.assertEqual(slim["pairs"], 10)
        with self.assertRaises(ValueError):
            stage.snapshot_values(
                self.stages(covered=self.record(v2_likelihood=slim),
                            uncovered=self.record(v2_likelihood=slim)),
                include_v2_likelihood=True)
        with self.assertRaises(ValueError):
            stage.v2_likelihood_snapshot_values(
                {"covered": self.exact, "uncovered": slim})
        with self.assertRaises(ValueError):
            stage.v2_likelihood_snapshot_values(
                {"covered": {"status": "measured"}, "uncovered": None})
        with self.assertRaises(ValueError):
            stage.v2_likelihood_snapshot_values({"covered": None})
        with self.assertRaises(ValueError):
            stage.v2_likelihood_snapshot_values(
                {"covered": None, "uncovered": None, "native": None})
        # An unavailable v1 stage cannot carry likelihood evidence when the
        # extension is requested; without the flag it is ignored as before.
        legacy = stage.snapshot_values(
            {"covered": {"status": "unavailable", "report": None,
                         "v2_likelihood": self.exact},
             "uncovered": {"status": "unavailable", "report": None}})
        self.assertTrue(all(value is None for value in legacy.values()))
        with self.assertRaises(ValueError):
            stage.snapshot_values(
                {"covered": {"status": "unavailable", "report": None,
                             "v2_likelihood": self.exact},
                 "uncovered": {"status": "unavailable", "report": None}},
                include_v2_likelihood=True)

    def test_malformed_evidence_fails_closed(self):
        bad_proofs = (
            {key: value for key, value in self.proof().items()
             if key != "value"},
            {**self.proof(), "extra": 1},
            {**self.proof(), "policy": "other-policy"},
            {**self.proof(), "binding_sha256": "not-a-digest"},
            {**self.proof(), "implementation": {}},
            {**self.proof(),
             "cell_budget": exact_likelihood.RETRY_CELL_BUDGET},
            {**self.proof(), "charged_cells": -1},
            {**self.proof(), "pairs": -1},
            {**self.proof(), "status": "measured", "value": None},
            {**self.proof(), "status": "measured", "value": -1.0},
            {**self.proof(), "status": "measured", "value": 10 ** 400},
            {**self.proof(), "status": "measured",
             "charged_cells": exact_likelihood.CELL_BUDGET + 1},
            {**self.proof(), "status": "budget_exceeded", "value": 1.0},
            {**self.proof(), "status": "no_reads"},
            {**self.proof(), "status": "nonsense"},
            {**self.proof(), "schema": exact_likelihood.RETRY_SCHEMA},
            {**self.refusal(), "schema": exact_likelihood.RETRY_SCHEMA,
             "cell_budget": exact_likelihood.RETRY_CELL_BUDGET},
        )
        for bad in bad_proofs:
            with self.assertRaises(ValueError, msg=str(bad)):
                stage.v2_likelihood_snapshot_values(
                    {"covered": bad, "uncovered": bad})
        bad_reports = (
            {**self.exact, "schema": "other-schema"},
            {**self.exact, "config": {**self.exact["config"], "k": 0}},
            {**self.exact, "qualification_claim": True},
            {**self.exact, "exact_status": "measured",
             "exact_mean_pair_nll": None},
            {**self.exact, "exact_status": "measured",
             "exact_mean_pair_nll": math.inf},
            {**self.exact, "exact_status": "budget_exceeded",
             "exact_mean_pair_nll": 1.0},
            {**self.exact, "exact_status": "no_reads"},
            {**self.exact, "exact_status": "nonsense"},
            {**self.exact, "seeded_status": "nonsense"},
            {**self.exact, "seeded_mean_pair_nll_upper_bound": 0.0,
             "exact_mean_pair_nll": 1.0},
            {key: value for key, value in self.exact.items()
             if key != "config"},
            {**self.exact, "seeded_status": "measured",
             "seeded_mean_pair_nll_upper_bound": None},
            {**self.exact, "seeded_status": "not_requested"},
            {**self.exact, "seeded_status": "measured", "pairs": 0,
             "exact_status": "no_reads", "exact_mean_pair_nll": None,
             "charged_cells": 0},
            {**self.exact, "exact_status": "budget_exceeded",
             "exact_mean_pair_nll": None,
             "charged_cells": self.exact["cell_budget"] + 1,
             "seeded_mean_pair_nll_upper_bound": -5.0},
            {**self.exact, "exact_mean_pair_nll": 10 ** 400},
            {**self.exact, "seeded_mean_pair_nll_upper_bound": 10 ** 400},
        )
        for bad in bad_reports:
            with self.assertRaises(ValueError, msg=str(bad)):
                stage.v2_likelihood_snapshot_values(
                    {"covered": bad, "uncovered": bad})
        for bad in ([], "nonsense"):
            with self.assertRaises(ValueError):
                stage.v2_likelihood_snapshot_values(
                    {"covered": bad, "uncovered": bad})

    def test_old_mappings_remain_backward_compatible(self):
        self.assertEqual(tuple(stage.V2_LIKELIHOOD_SNAPSHOT_KEYS),
                         (exact_likelihood.METRIC,))
        groups = (stage.SNAPSHOT_KEYS, stage.V2_SNAPSHOT_KEYS,
                  stage.V2_CONTINUITY_SNAPSHOT_KEYS,
                  stage.V2_PAIRED_CONSISTENCY_SNAPSHOT_KEYS,
                  stage.V2_LIKELIHOOD_SNAPSHOT_KEYS)
        for index, first in enumerate(groups):
            for second in groups[index + 1:]:
                self.assertFalse(set(first) & set(second))
        old = self.stages(covered=self.record(v2_likelihood=None),
                          uncovered=self.record(v2_likelihood=None))
        legacy = stage.snapshot_values(old)
        for flag in ("include_v2", "include_v2_continuity",
                     "include_v2_paired_consistency"):
            self.assertEqual(
                stage.snapshot_values(old, **{flag: True}),
                stage.snapshot_values(
                    old, **{flag: True, "include_v2_likelihood": False}))
        self.assertFalse(any("exact_mean_pair_nll" in key for key in legacy))
        self.assertEqual(stage.snapshot_values(self.stages()), legacy)

    def test_policy_schema_matches_catalog_and_site(self):
        policy = stage.describe_v2_likelihood_policy()
        self.assertEqual(policy["schema"], exact_likelihood.SCHEMA)
        self.assertEqual(policy["policy"], exact_likelihood.POLICY)
        self.assertEqual(set(policy["metrics"]),
                         set(stage.V2_LIKELIHOOD_SNAPSHOT_KEYS))
        names = catalog.catalog()
        details = catalog.explanations()
        descriptions = (SITE / "metric_descriptions.js").read_text()
        categories = (SITE / "metric_categories.js").read_text()
        for prefix in stage.PRODUCTION_STAGES:
            for key in stage.V2_LIKELIHOOD_SNAPSHOT_KEYS:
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


if __name__ == "__main__":
    unittest.main()
