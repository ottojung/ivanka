"""Stage-policy v2 snapshot extension: one promoted k-mer diagnostic.

Locks the additive contract only: the frozen v1 ``SNAPSHOT_KEYS``, collector
code identity and publication proof schema are untouched; molecule k-mer
recall appears as an opt-in v2 key whose absent evidence is None, never zero.
Synthetic fixtures only; no patient reads.
"""
import random
import unittest
from pathlib import Path

from benchmarks import read_metrics_kmer_support as kmer
from benchmarks import read_metrics_stage_policy as stage
from benchmarks.assembler_bench import metric_catalog_kmer as kmer_catalog
from benchmarks.assembler_bench import read_metrics_sidecar as sidecar
from benchmarks.read_metrics_oracle import Config, evaluate, rc

SITE = Path(__file__).resolve().parents[1] / "site" / "bench"
QUAL = "I"


class StageV2WiringTests(unittest.TestCase):
    def setUp(self):
        rng = random.Random(20261208)
        self.genome = "".join(rng.choice("ACGT") for _ in range(80))
        self.cfg = Config(k=7, min_q=15, min_pairs=1, insert_min=16,
                          insert_max=16, max_pairs=200)
        self.pairs = [
            ((self.genome[i:i + 10], QUAL * 10),
             (rc(self.genome[i + 6:i + 16]), QUAL * 10))
            for i in range(len(self.genome) - 15)
        ]
        self.v1 = evaluate([self.genome], self.pairs, self.cfg)
        self.v2 = kmer.evaluate([self.genome], self.pairs, self.cfg)
        kmer.validate(self.v2)

    def record(self, v1=None, v2="default"):
        if v1 is None:
            v1 = self.v1
        if v2 == "default":
            v2 = self.v2
        record = {"status": "measured", "report": v1}
        if v2 is not None:
            record["v2"] = v2
        return record

    def stages(self, covered=None, uncovered=None):
        return {"covered": covered or self.record(),
                "uncovered": uncovered or self.record()}

    def test_present_v2_value_is_additive_to_v1(self):
        empty = kmer.evaluate([], self.pairs, self.cfg)
        stages = self.stages(covered=self.record(),
                             uncovered=self.record(v2=empty))
        v1_only = stage.snapshot_values(stages)
        # The default mapping stays byte-identical even when v2 evidence is
        # present on the record.
        self.assertEqual(v1_only, stage.snapshot_values(stages))
        self.assertNotIn("covered_molecule_kmer_recall", v1_only)
        with_v2 = stage.snapshot_values(stages, include_v2=True)
        self.assertEqual(
            with_v2,
            {**v1_only,
             "covered_molecule_kmer_recall": 1,
             "uncovered_molecule_kmer_recall": 0},
        )
        # Stage attribution is real, not one shared record reused twice.
        self.assertNotEqual(with_v2["covered_molecule_kmer_recall"],
                            with_v2["uncovered_molecule_kmer_recall"])
        self.assertEqual(
            stage.v2_snapshot_values({"covered": self.v2,
                                      "uncovered": empty}),
            {"covered_molecule_kmer_recall": 1,
             "uncovered_molecule_kmer_recall": 0},
        )

    def test_absent_v2_artifact_is_missing_not_zero(self):
        missing = self.stages(covered=self.record(v2=None),
                              uncovered=self.record(v2=None))
        values = stage.snapshot_values(missing, include_v2=True)
        for prefix in stage.PRODUCTION_STAGES:
            self.assertIsNone(values[f"{prefix}_molecule_kmer_recall"])
        # An empty but valid assembly is a measured zero, not missing.
        empty = kmer.evaluate([], self.pairs, self.cfg)
        kmer.validate(empty)
        self.assertEqual(empty["values"]["molecule_kmer_recall"], 0)
        zero = stage.snapshot_values(
            self.stages(covered=self.record(v2=empty),
                        uncovered=self.record(v2=empty)),
            include_v2=True,
        )
        self.assertEqual(zero["covered_molecule_kmer_recall"], 0)
        self.assertIsNotNone(zero["covered_molecule_kmer_recall"])
        # No reads is unavailable, never zero, for both families.
        no_reads = kmer.evaluate([self.genome], [], self.cfg)
        v1_no_reads = evaluate([self.genome], [], self.cfg)
        self.assertEqual(no_reads["status"], "no_reads")
        self.assertIsNone(no_reads["values"]["molecule_kmer_recall"])
        unavailable = stage.snapshot_values(
            self.stages(covered=self.record(v1=v1_no_reads, v2=no_reads),
                        uncovered=self.record(v1=v1_no_reads, v2=no_reads)),
            include_v2=True,
        )
        self.assertIsNone(unavailable["covered_molecule_kmer_recall"])
        self.assertIsNone(unavailable["covered_read_kmer_recall"])

    def test_ambiguous_and_empty_inputs(self):
        ambiguous = kmer.evaluate(["N" * 40], self.pairs, self.cfg)
        kmer.validate(ambiguous)
        self.assertGreater(ambiguous["counts"]["assembly_ambiguous_windows"], 0)
        self.assertEqual(ambiguous["values"]["molecule_kmer_recall"], 0)
        values = stage.snapshot_values(
            self.stages(covered=self.record(v2=ambiguous),
                        uncovered=self.record(v2=ambiguous)),
            include_v2=True,
        )
        self.assertEqual(values["covered_molecule_kmer_recall"], 0)
        # Reads with no usable ACGT window are missing evidence, not absence.
        n_pairs = [(("N" * 10, QUAL * 10), ("N" * 10, QUAL * 10))] * 5
        no_words = kmer.evaluate([self.genome], n_pairs, self.cfg)
        kmer.validate(no_words)
        self.assertIsNone(no_words["values"]["molecule_kmer_recall"])
        v1_no_words = evaluate([self.genome], n_pairs, self.cfg)
        values = stage.snapshot_values(
            self.stages(covered=self.record(v1=v1_no_words, v2=no_words),
                        uncovered=self.record(v1=v1_no_words, v2=no_words)),
            include_v2=True,
        )
        self.assertIsNone(values["covered_molecule_kmer_recall"])
        self.assertIsNone(stage.v2_snapshot_values(
            {"covered": None, "uncovered": None}
        )["covered_molecule_kmer_recall"])

    def test_old_snapshots_remain_backward_compatible(self):
        self.assertEqual(tuple(stage.SNAPSHOT_KEYS), tuple(sidecar.PUBLIC_VALUES))
        self.assertEqual(len(stage.V2_SNAPSHOT_KEYS), 1)
        self.assertFalse(set(stage.SNAPSHOT_KEYS) & set(stage.V2_SNAPSHOT_KEYS))
        old = self.stages(covered=self.record(v2=None),
                          uncovered=self.record(v2=None))
        legacy = stage.snapshot_values(old)
        self.assertFalse(any(key.endswith("_molecule_kmer_recall")
                             for key in legacy))
        extended = stage.snapshot_values(old, include_v2=True)
        self.assertEqual({k: v for k, v in extended.items()
                          if not k.endswith("_molecule_kmer_recall")}, legacy)
        # A record carrying v2 evidence is still ignored by the default
        # mapping, exactly as the old code ignored unknown collector keys.
        carried = self.stages()
        self.assertEqual(stage.snapshot_values(carried), legacy)
        # The retained v1 proof path is unchanged and stays v1-only.
        proof_stages = {
            name: {"status": "measured",
                   "counts": {"pairs": self.v1["counts"]["pairs"]},
                   "values": {key: self.v1["values"][key]
                              for key in sidecar.PUBLIC_VALUES}}
            for name in stage.PRODUCTION_STAGES
        }
        proof_values = stage.proof_snapshot_values(proof_stages)
        self.assertFalse(any(key.endswith("_molecule_kmer_recall")
                             for key in proof_values))

    def test_v2_denominator_and_shape_fail_closed(self):
        slim = kmer.evaluate([self.genome], self.pairs[:10], self.cfg)
        with self.assertRaises(ValueError):
            stage.snapshot_values(
                self.stages(covered=self.record(v2=slim),
                            uncovered=self.record(v2=slim)),
                include_v2=True,
            )
        with self.assertRaises(ValueError):
            stage.v2_snapshot_values({"covered": self.v2, "uncovered": slim})
        tampered = {**self.v2,
                    "values": {**self.v2["values"],
                               "molecule_kmer_recall": 0.5}}
        with self.assertRaises(ValueError):
            stage.v2_snapshot_values({"covered": tampered,
                                      "uncovered": tampered})
        bad_config = {**self.v2,
                      "config": {**self.v2["config"], "k": 0}}
        with self.assertRaises(ValueError):
            stage.v2_snapshot_values({"covered": bad_config,
                                      "uncovered": bad_config})
        with self.assertRaises(ValueError):
            stage.v2_snapshot_values({"covered": {"status": "measured"},
                                      "uncovered": None})
        with self.assertRaises(ValueError):
            stage.v2_snapshot_values({"covered": None})
        legacy_unavailable = stage.snapshot_values(
            {"covered": {"status": "unavailable", "report": None,
                         "v2": self.v2},
             "uncovered": {"status": "unavailable", "report": None}})
        self.assertTrue(all(value is None
                            for value in legacy_unavailable.values()))
        with self.assertRaises(ValueError):
            stage.snapshot_values(
                {"covered": {"status": "unavailable", "report": None,
                             "v2": self.v2},
                 "uncovered": {"status": "unavailable", "report": None}},
                include_v2=True,
            )

    def test_proof_payload_sampling_and_claims(self):
        from benchmarks.assembler_bench import kmer_support as publication
        proof = {
            "schema": publication.SCHEMA,
            "policy": publication.POLICY,
            "binding_sha256": "a" * 64,
            "implementation": {"probe": "b" * 64},
            "pairs": self.v2["counts"]["pairs"],
            "status": self.v2["status"],
            "counts": self.v2["counts"],
            "values": self.v2["values"],
        }
        self.assertEqual(
            stage.v2_snapshot_values({"covered": proof, "uncovered": proof}),
            {"covered_molecule_kmer_recall": 1,
             "uncovered_molecule_kmer_recall": 1},
        )
        sampled = {**self.v2,
                   "sampling": {"method": "bottom-k",
                                "original_pair_count": 45}}
        stage.v2_snapshot_values({"covered": sampled, "uncovered": sampled})
        for bad in (
            {**self.v2, "sampling": {"method": "prefix",
                                     "original_pair_count": 45}},
            {**self.v2, "sampling": "nonsense"},
            {**self.v2, "qualification_claim": True},
            {**self.v2, "policy": "other-policy"},
        ):
            with self.assertRaises(ValueError):
                stage.v2_snapshot_values({"covered": bad, "uncovered": bad})

    def test_policy_schema_matches_v2_catalog_and_site(self):
        policy = stage.describe_v2_snapshot_policy()
        self.assertEqual(policy["schema"], kmer.SCHEMA)
        self.assertEqual(policy["policy"], kmer.POLICY)
        self.assertEqual(set(policy["metrics"]), set(stage.V2_SNAPSHOT_KEYS))
        self.assertTrue(set(stage.V2_SNAPSHOT_KEYS) <= set(kmer.VALUES))
        names = kmer_catalog.catalog()
        details = kmer_catalog.explanations()
        descriptions = (SITE / "metric_descriptions.js").read_text()
        categories = (SITE / "metric_categories.js").read_text()
        for prefix in stage.PRODUCTION_STAGES:
            for key in stage.V2_SNAPSHOT_KEYS:
                metric = policy["metrics"][key]
                label, unit = names[f"{prefix}_{key}"]
                self.assertTrue(label)
                self.assertEqual(metric["unit"], unit)
                self.assertEqual(metric["direction"], details[f"{prefix}_{key}"][3])
                self.assertTrue(details[f"{prefix}_{key}"][1])
                for field in ("unit", "direction", "denominator", "missing",
                              "model"):
                    self.assertTrue(metric[field], f"{key}.{field}")
                self.assertIn(f'"{prefix}_{key}"', descriptions)
                self.assertIn(f'"{prefix}_{key}"', categories)


if __name__ == "__main__":
    unittest.main()
