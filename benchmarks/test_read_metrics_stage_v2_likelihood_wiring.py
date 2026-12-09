"""Stage-policy v2 likelihood snapshot extension: promoted diagnostics.

Locks the additive contract only: the frozen v1 ``SNAPSHOT_KEYS`` and all
other v2 mappings stay byte-identical unless the likelihood flag is set;
likelihood values appear as opt-in v2 keys whose absent/refused/uncertified
evidence is None, never zero. Synthetic fixtures only; no patient reads.
"""
import math
import random
import unittest
from pathlib import Path

from benchmarks import read_metrics_abundance_mle as abundance
from benchmarks import read_metrics_exact_factorized as exact
from benchmarks import read_metrics_stage_policy as stage
from benchmarks.assembler_bench import metric_catalog_abundance as abundance_catalog
from benchmarks.assembler_bench import metric_catalog_likelihood as exact_catalog
from benchmarks.read_metrics_oracle import Config, evaluate, rc

SITE = Path(__file__).resolve().parents[1] / "site" / "bench"
QUAL = "I"


def _pairs(genome, step=1, offset=6):
    out = []
    for i in range(0, len(genome) - (offset + 10), step):
        out.append(((genome[i:i + 10], QUAL * 10),
                    (rc(genome[i + offset:i + offset + 10]), QUAL * 10)))
    return out


class StageV2LikelihoodWiringTests(unittest.TestCase):
    def setUp(self):
        rng = random.Random(20261209)
        self.genome = "".join(rng.choice("ACGT") for _ in range(70))
        self.cfg = Config(k=7, min_q=15, min_pairs=1, insert_min=16,
                          insert_max=16, max_pairs=200)
        self.pairs = _pairs(self.genome)
        self.v1 = evaluate([self.genome], self.pairs, self.cfg)
        self.exact = exact.evaluate([self.genome], self.pairs, self.cfg)
        self.abundance = abundance.evaluate([self.genome], self.pairs, self.cfg)
        self.assertIs(self.exact["qualification_claim"], False)
        self.assertIs(self.abundance["qualification_claim"], False)

    def bundle(self, contigs, pairs=None, cell_budget=None):
        pairs = self.pairs if pairs is None else pairs
        if cell_budget is None:
            ex = exact.evaluate(contigs, pairs, self.cfg)
        else:
            ex = exact.evaluate(contigs, pairs, self.cfg,
                                cell_budget=cell_budget)
        try:
            ab = abundance.evaluate(contigs, pairs, self.cfg)
        except ValueError:
            ab = None
        return {"exact": ex, "abundance": ab}

    def record(self, v1=None, v2_likelihood="default"):
        if v1 is None:
            v1 = self.v1
        record = {"status": "measured", "report": v1}
        if v2_likelihood != "default":
            record["v2_likelihood"] = v2_likelihood
        else:
            record["v2_likelihood"] = self.bundle([self.genome])
        return record

    def stages(self, covered=None, uncovered=None):
        return {"covered": covered or self.record(),
                "uncovered": uncovered or self.record()}

    def test_present_likelihood_is_additive(self):
        empty_bundle = self.bundle([])
        stages = self.stages(covered=self.record(),
                             uncovered=self.record(v2_likelihood=empty_bundle))
        v1_only = stage.snapshot_values(stages)
        self.assertEqual(v1_only, stage.snapshot_values(stages))
        self.assertNotIn("covered_exact_mean_pair_nll", v1_only)
        for flag in ({"include_v2": True},
                     {"include_v2_continuity": True},
                     {"include_v2_paired_consistency": True}):
            other = stage.snapshot_values(stages, **flag)
            self.assertNotIn("covered_exact_mean_pair_nll", other)
        with_lk = stage.snapshot_values(stages, include_v2_likelihood=True)
        for key in stage.V2_LIKELIHOOD_SNAPSHOT_KEYS:
            self.assertIn(f"covered_{key}", with_lk)
            self.assertIn(f"uncovered_{key}", with_lk)
        # Perfect assembly is finite; empty assembly falls back to pure noise
        # for exact and for abundance with no components, never zero/missing.
        self.assertTrue(math.isfinite(with_lk["covered_exact_mean_pair_nll"]))
        self.assertTrue(math.isfinite(with_lk["covered_abundance_fitted_mean_pair_nll"]))
        self.assertIsNotNone(with_lk["uncovered_exact_mean_pair_nll"])
        # Stage attribution is real, not one shared record reused twice.
        self.assertNotEqual(with_lk["covered_exact_mean_pair_nll"],
                            with_lk["uncovered_exact_mean_pair_nll"])
        direct = stage.v2_likelihood_snapshot_values(
            {"covered": self.bundle([self.genome]),
             "uncovered": empty_bundle})
        self.assertEqual(direct["covered_exact_mean_pair_nll"],
                         with_lk["covered_exact_mean_pair_nll"])
        # All v2 extensions compose on one record.
        both = stage.snapshot_values(self.stages(), include_v2=True,
                                     include_v2_likelihood=True)
        self.assertIn("covered_molecule_kmer_recall", both)
        self.assertIn("covered_exact_mean_pair_nll", both)

    def test_substitution_deletion_false_join_make_exact_worse(self):
        good = self.bundle([self.genome])["exact"]["exact_mean_pair_nll"]
        sub = list(self.genome)
        sub[30] = "T" if sub[30] != "T" else "A"
        # Build substitution / deletion / false-join bundles (exact only paths).
        sub_bundle = self.bundle(["".join(sub)])
        del_bundle = self.bundle([self.genome[:30] + self.genome[40:]])
        join_bundle = self.bundle([self.genome[:35] + "ACGTACGTACGT" + self.genome[35:]])
        self.assertLess(good, sub_bundle["exact"]["exact_mean_pair_nll"])
        self.assertLess(good, del_bundle["exact"]["exact_mean_pair_nll"])
        self.assertLess(good, join_bundle["exact"]["exact_mean_pair_nll"])

    def test_fragments_repeats_duplicates_two_variants(self):
        motif = "ACGTGCTA" * 9
        pairs = _pairs(motif)
        whole = exact.evaluate([motif], pairs, self.cfg)
        frag = exact.evaluate([motif[:30], motif[45:]], pairs, self.cfg)
        self.assertTrue(math.isfinite(whole["exact_mean_pair_nll"]))
        self.assertGreaterEqual(frag["exact_mean_pair_nll"],
                                whole["exact_mean_pair_nll"] - 1e-6)
        # Reverse-complement duplicates earn no reward.
        one = self.bundle([self.genome])["exact"]["exact_mean_pair_nll"]
        dup = self.bundle([self.genome, rc(self.genome)])["exact"]["exact_mean_pair_nll"]
        self.assertAlmostEqual(one, dup, places=6)
        # Two variants supported by mixed reads: joint assembly not penalized
        # vs one haplotype when both are evaluated on the mixed sample.
        alt = list(self.genome)
        alt[20] = "T" if alt[20] != "T" else "A"
        alt[60] = "G" if alt[60] != "G" else "C"
        alt = "".join(alt)
        mixed = _pairs(self.genome) + _pairs(alt)
        one_ab = abundance.evaluate([self.genome], mixed, self.cfg)
        both_ab = abundance.evaluate([self.genome, alt], mixed, self.cfg)
        if (one_ab["fitted"]["status"] == "fitted"
                and both_ab["fitted"]["status"] == "fitted"):
            self.assertLessEqual(-both_ab["fitted"]["mean_log_likelihood"],
                                 -one_ab["fitted"]["mean_log_likelihood"] + 1e-6)

    def test_low_depth_revcomp_unmapped_ambiguous_absent(self):
        low = self.bundle([self.genome], pairs=self.pairs[:1])
        low_report = stage._v2_likelihood_report(low)
        # One pair: exact measured, cross-fit unavailable (needs two pairs).
        self.assertIsNotNone(low_report["values"]["exact_mean_pair_nll"])
        self.assertIsNone(low_report["values"]["abundance_cross_fitted_mean_pair_nll"])
        # Reverse complement alone scores identically to forward.
        fwd = self.bundle([self.genome])["exact"]["exact_mean_pair_nll"]
        rev = self.bundle([rc(self.genome)])["exact"]["exact_mean_pair_nll"]
        self.assertAlmostEqual(fwd, rev, places=6)
        # Foreign reads are measured but worse than fitting reads, never zero.
        foreign = [(("A" * 10, QUAL * 10), ("C" * 10, QUAL * 10))
                   for _ in range(5)]
        res = self.bundle([self.genome], pairs=foreign)
        self.assertEqual(res["exact"]["exact_status"], "measured")
        self.assertGreater(res["exact"]["exact_mean_pair_nll"], 0.0)
        # Ambiguous assembly is scored without crashing.
        amb = self.bundle(["N" * len(self.genome)])
        self.assertIn(amb["exact"]["exact_status"], ("measured", "no_reads"))
        # Absent artifact maps to None, never zero.
        mapped = stage.v2_likelihood_snapshot_values(
            {"covered": self.bundle([self.genome]), "uncovered": None})
        for key in stage.V2_LIKELIHOOD_SNAPSHOT_KEYS:
            self.assertIsNone(mapped[f"uncovered_{key}"])

    def test_empty_and_no_reads_are_missing_not_zero(self):
        empty = self.bundle([])
        self.assertEqual(empty["exact"]["exact_status"], "measured")
        self.assertIsNotNone(empty["exact"]["exact_mean_pair_nll"])
        no_reads = self.bundle([self.genome], pairs=[])
        self.assertEqual(no_reads["exact"]["exact_status"], "no_reads")
        self.assertIsNone(no_reads["exact"]["exact_mean_pair_nll"])
        report = stage._v2_likelihood_report(no_reads)
        for key in stage.V2_LIKELIHOOD_SNAPSHOT_KEYS:
            self.assertIsNone(report["values"][key])
        self.assertEqual(report["counts"]["pairs"], 0)

    def test_budget_refusal_and_uncertified_are_missing(self):
        refused = exact.evaluate([self.genome], self.pairs, self.cfg,
                                 cell_budget=0)
        self.assertEqual(refused["exact_status"], "budget_exceeded")
        self.assertIsNone(refused["exact_mean_pair_nll"])
        bundle = {"exact": refused, "abundance": self.abundance}
        # Pair denominators differ (refused has full pairs, abundance has full
        # pairs) so they agree; the exact value is missing while abundance
        # stays measured.
        report = stage._v2_likelihood_report(bundle)
        self.assertIsNone(report["values"]["exact_mean_pair_nll"])
        self.assertIsNotNone(report["values"]["abundance_fitted_mean_pair_nll"])
        # Uncertified fits are unavailable, never zero.
        tampered_ab = {"exact": self.exact,
                       "abundance": {**self.abundance,
                                     "fitted": {**self.abundance["fitted"],
                                                "converged": False,
                                                "optimum_status": "uncertified"}}}
        report2 = stage._v2_likelihood_report(tampered_ab)
        self.assertIsNone(report2["values"]["abundance_fitted_mean_pair_nll"])

    def test_old_mappings_remain_backward_compatible(self):
        self.assertEqual(tuple(stage.V2_LIKELIHOOD_SNAPSHOT_KEYS),
                         ("exact_mean_pair_nll",
                          "abundance_fitted_mean_pair_nll",
                          "abundance_cross_fitted_mean_pair_nll"))
        self.assertFalse(set(stage.SNAPSHOT_KEYS)
                         & set(stage.V2_LIKELIHOOD_SNAPSHOT_KEYS))
        self.assertFalse(set(stage.V2_SNAPSHOT_KEYS)
                         & set(stage.V2_LIKELIHOOD_SNAPSHOT_KEYS))
        old = self.stages(covered={**self.record(), "v2_likelihood": None},
                          uncovered={**self.record(), "v2_likelihood": None})
        legacy = stage.snapshot_values(old)
        self.assertFalse(any("exact_mean_pair_nll" in key for key in legacy))
        self.assertEqual(stage.snapshot_values(self.stages()), legacy)

    def test_denominator_and_shape_fail_closed(self):
        slim_pairs = self.pairs[:10]
        slim = self.bundle([self.genome], pairs=slim_pairs)
        with self.assertRaises(ValueError):
            stage.snapshot_values(
                self.stages(covered=self.record(v2_likelihood=self.bundle([self.genome])),
                            uncovered=self.record(v2_likelihood=slim)),
                include_v2_likelihood=True)
        with self.assertRaises(ValueError):
            stage.v2_likelihood_snapshot_values(
                {"covered": self.bundle([self.genome]), "uncovered": slim})
        tampered = {"exact": {**self.exact, "exact_mean_pair_nll": -1.0},
                    "abundance": self.abundance}
        with self.assertRaises(ValueError):
            stage.v2_likelihood_snapshot_values(
                {"covered": tampered, "uncovered": tampered})
        drifted = {**self.bundle([self.genome]),
                   "values": {"exact_mean_pair_nll": 999.0,
                              "abundance_fitted_mean_pair_nll": None,
                              "abundance_cross_fitted_mean_pair_nll": None}}
        with self.assertRaises(ValueError):
            stage.v2_likelihood_snapshot_values(
                {"covered": drifted, "uncovered": drifted})
        bad_config = {"exact": {**self.exact,
                                "config": {**self.exact["config"], "k": 255}},
                      "abundance": self.abundance}
        with self.assertRaises(ValueError):
            stage.v2_likelihood_snapshot_values(
                {"covered": bad_config, "uncovered": bad_config})
        with self.assertRaises(ValueError):
            stage.v2_likelihood_snapshot_values(
                {"covered": {"exact": None, "abundance": None},
                 "uncovered": None})
        with self.assertRaises(ValueError):
            stage.v2_likelihood_snapshot_values({"covered": None})
        with self.assertRaises(ValueError):
            stage.v2_likelihood_snapshot_values(
                {"covered": None, "uncovered": None, "native": None})
        legacy_unavailable = stage.snapshot_values(
            {"covered": {"status": "unavailable", "report": None,
                         "v2_likelihood": None},
             "uncovered": {"status": "unavailable", "report": None}})
        self.assertTrue(all(value is None
                            for value in legacy_unavailable.values()))
        with self.assertRaises(ValueError):
            stage.snapshot_values(
                {"covered": {"status": "unavailable", "report": None,
                             "v2_likelihood": self.bundle([self.genome])},
                 "uncovered": {"status": "unavailable", "report": None}},
                include_v2_likelihood=True)

    def test_proof_payload_sampling_and_claims(self):
        bundle = self.bundle([self.genome])
        proof = {**bundle,
                 "binding_sha256": "a" * 64,
                 "pairs": len(self.pairs)}
        mapped = stage.v2_likelihood_snapshot_values(
            {"covered": proof, "uncovered": proof})
        self.assertTrue(math.isfinite(mapped["covered_exact_mean_pair_nll"]))
        sampled = {**bundle,
                   "sampling": {"method": "bottom-k",
                                "original_pair_count": len(self.pairs)}}
        stage.v2_likelihood_snapshot_values(
            {"covered": sampled, "uncovered": sampled})
        for bad in (
            {**bundle, "sampling": {"method": "prefix",
                                    "original_pair_count": len(self.pairs)}},
            {**bundle, "sampling": "nonsense"},
            {**bundle, "qualification_claim": True},
            {"exact": {**self.exact, "qualification_claim": True},
             "abundance": self.abundance},
            {"exact": {**self.exact, "schema": "other"},
             "abundance": self.abundance},
        ):
            with self.assertRaises(ValueError):
                stage.v2_likelihood_snapshot_values(
                    {"covered": bad, "uncovered": bad})

    def test_policy_schema_matches_catalog_and_site(self):
        policy = stage.describe_v2_likelihood_policy()
        self.assertEqual(policy["exact_schema"], exact.SCHEMA)
        self.assertEqual(policy["abundance_schema"], abundance.SCHEMA)
        self.assertEqual(set(policy["metrics"]),
                         set(stage.V2_LIKELIHOOD_SNAPSHOT_KEYS))
        ex_names = exact_catalog.catalog()
        ex_details = exact_catalog.explanations()
        ab_names = abundance_catalog.catalog()
        ab_details = abundance_catalog.explanations()
        descriptions = (SITE / "metric_descriptions.js").read_text()
        categories = (SITE / "metric_categories.js").read_text()
        for prefix in stage.PRODUCTION_STAGES:
            for key in stage.V2_LIKELIHOOD_SNAPSHOT_KEYS:
                metric = policy["metrics"][key]
                if key.startswith("abundance"):
                    label, unit = ab_names[f"{prefix}_{key}"]
                    self.assertEqual(metric["direction"],
                                     ab_details[f"{prefix}_{key}"][3])
                else:
                    label, unit = ex_names[f"{prefix}_{key}"]
                    self.assertEqual(metric["direction"],
                                     ex_details[f"{prefix}_{key}"][3])
                self.assertTrue(label)
                self.assertEqual(metric["unit"], unit)
                for field in ("unit", "direction", "denominator", "missing",
                              "model", "limitation"):
                    self.assertTrue(metric[field], f"{key}.{field}")
                self.assertIn(f'"{prefix}_{key}"', descriptions)
                self.assertIn(f'"{prefix}_{key}"', categories)


if __name__ == "__main__":
    unittest.main()
