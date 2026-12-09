"""Stage-policy v2 paired-consistency snapshot extension: promoted diagnostics.

Locks the additive contract only: the frozen v1 ``SNAPSHOT_KEYS``, the v2
k-mer mapping and the publication proof schema are untouched; paired-
consistency values appear as opt-in v2 keys whose absent evidence is None,
never zero. Synthetic fixtures only; no patient reads.
"""
import random
import unittest
from pathlib import Path

from benchmarks import read_metrics_paired_consistency as paired
from benchmarks import read_metrics_stage_policy as stage
from benchmarks.assembler_bench import metric_catalog_paired as paired_catalog
from benchmarks.read_metrics_oracle import Config, evaluate, rc

SITE = Path(__file__).resolve().parents[1] / "site" / "bench"
QUAL = "I"
FOREIGN = "TTTT" * 20


class StageV2PairedConsistencyWiringTests(unittest.TestCase):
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
        self.v2 = paired.evaluate([self.genome], self.pairs, self.cfg)
        paired.validate(self.v2)

    def record(self, v1=None, v2_paired="default"):
        if v1 is None:
            v1 = self.v1
        record = {"status": "measured", "report": v1}
        if v2_paired != "default":
            record["v2_paired_consistency"] = v2_paired
        elif self.v2 is not None:
            record["v2_paired_consistency"] = self.v2
        return record

    def stages(self, covered=None, uncovered=None):
        return {"covered": covered or self.record(),
                "uncovered": uncovered or self.record()}

    def test_present_paired_is_additive(self):
        empty = paired.evaluate([], self.pairs, self.cfg)
        stages = self.stages(covered=self.record(),
                             uncovered=self.record(v2_paired=empty))
        v1_only = stage.snapshot_values(stages)
        self.assertEqual(v1_only, stage.snapshot_values(stages))
        self.assertNotIn("covered_joint_placement_fraction", v1_only)
        kmer_only = stage.snapshot_values(stages, include_v2=True)
        self.assertNotIn("covered_joint_placement_fraction", kmer_only)
        with_pc = stage.snapshot_values(
            stages, include_v2_paired_consistency=True)
        self.assertEqual(
            with_pc,
            {**v1_only,
             "covered_joint_placement_fraction": 1.0,
             "covered_unique_placement_fraction": 1.0,
             "covered_ambiguous_placement_fraction": 0.0,
             "covered_mate_concordant_fraction": 1.0,
             "uncovered_joint_placement_fraction": 0.0,
             "uncovered_unique_placement_fraction": 0.0,
             "uncovered_ambiguous_placement_fraction": 0.0,
             "uncovered_mate_concordant_fraction": 0.0},
        )
        self.assertNotEqual(
            with_pc["covered_joint_placement_fraction"],
            with_pc["uncovered_joint_placement_fraction"])
        self.assertEqual(
            stage.v2_paired_consistency_snapshot_values(
                {"covered": self.v2, "uncovered": empty}),
            {"covered_joint_placement_fraction": 1.0,
             "covered_unique_placement_fraction": 1.0,
             "covered_ambiguous_placement_fraction": 0.0,
             "covered_mate_concordant_fraction": 1.0,
             "uncovered_joint_placement_fraction": 0.0,
             "uncovered_unique_placement_fraction": 0.0,
             "uncovered_ambiguous_placement_fraction": 0.0,
             "uncovered_mate_concordant_fraction": 0.0},
        )
        both = stage.snapshot_values(
            self.stages(), include_v2=True, include_v2_paired_consistency=True)
        self.assertIn("covered_molecule_kmer_recall", both)
        self.assertIn("covered_joint_placement_fraction", both)

    def test_absent_empty_and_no_reads(self):
        missing = self.stages(covered=self.record(v2_paired=None),
                              uncovered=self.record(v2_paired=None))
        values = stage.snapshot_values(missing, include_v2_paired_consistency=True)
        for prefix in stage.PRODUCTION_STAGES:
            for key in stage.V2_PAIRED_CONSISTENCY_SNAPSHOT_KEYS:
                self.assertIsNone(values[f"{prefix}_{key}"])
        # Empty assembly is a measured zero, not missing.
        empty = paired.evaluate([], self.pairs, self.cfg)
        paired.validate(empty)
        self.assertEqual(empty["status"], "measured")
        self.assertEqual(empty["values"]["joint_placement_fraction"], 0.0)
        self.assertEqual(empty["values"]["mate_concordant_fraction"], 0.0)
        # No reads is unavailable, never zero.
        no_reads = paired.evaluate([self.genome], [], self.cfg)
        paired.validate(no_reads)
        self.assertEqual(no_reads["status"], "no_reads")
        for key in stage.V2_PAIRED_CONSISTENCY_SNAPSHOT_KEYS:
            self.assertIsNone(no_reads["values"][key])
        v1_no_reads = evaluate([self.genome], [], self.cfg)
        values = stage.snapshot_values(
            self.stages(covered=self.record(v1=v1_no_reads, v2_paired=no_reads),
                        uncovered=self.record(v1=v1_no_reads, v2_paired=no_reads)),
            include_v2_paired_consistency=True,
        )
        for prefix in stage.PRODUCTION_STAGES:
            for key in stage.V2_PAIRED_CONSISTENCY_SNAPSHOT_KEYS:
                self.assertIsNone(values[f"{prefix}_{key}"])

    def test_ambiguous_orientation_insert_and_unmapped(self):
        # Substitution breaks exact placement -> no joint placement, but mates
        # remain concordant in location/orientation? exact matching is
        # conservative: a base error can remove the exact relation.
        bad = self.genome[:40] + ("A" if self.genome[40] != "A" else "C") + self.genome[41:]
        sub = paired.evaluate([bad], self.pairs, self.cfg)
        paired.validate(sub)
        self.assertLess(sub["values"]["joint_placement_fraction"], 1.0)
        # Same-strand mates are concordant in location but not jointly placed.
        same = [((self.genome[i:i + 10], QUAL * 10),
                 (self.genome[i + 6:i + 16], QUAL * 10))
                for i in range(len(self.genome) - 15)]
        same_report = paired.evaluate([self.genome], same, self.cfg)
        paired.validate(same_report)
        self.assertEqual(same_report["values"]["joint_placement_fraction"], 0.0)
        self.assertEqual(same_report["values"]["mate_concordant_fraction"], 1.0)
        self.assertGreater(same_report["counts"]["same_strand_only_pairs"], 0)
        # Wrong insert: mates on same sequence, right orientation, impossible insert.
        far = [((self.genome[0:10], QUAL * 10),
                (rc(self.genome[70:80]), QUAL * 10))]
        far_report = paired.evaluate([self.genome], far, self.cfg)
        paired.validate(far_report)
        self.assertEqual(far_report["values"]["joint_placement_fraction"], 0.0)
        self.assertEqual(far_report["values"]["mate_concordant_fraction"], 1.0)
        self.assertEqual(far_report["counts"]["insert_incompatible_pairs"], 1)
        # Completely foreign mates: no mate pairs.
        foreign = [((FOREIGN[:10], QUAL * 10), (rc(FOREIGN[6:16]), QUAL * 10))]
        foreign_report = paired.evaluate([self.genome], foreign, self.cfg)
        paired.validate(foreign_report)
        self.assertEqual(foreign_report["counts"]["no_mate_pairs"], 1)
        self.assertEqual(foreign_report["values"]["joint_placement_fraction"], 0.0)
        self.assertEqual(foreign_report["values"]["mate_concordant_fraction"], 0.0)

    def test_duplicates_reverse_complement_and_ambiguity(self):
        # Exact duplicate pairs collapse to one molecule.
        dup = paired.evaluate([self.genome], self.pairs + self.pairs, self.cfg)
        paired.validate(dup)
        self.assertEqual(dup["counts"]["distinct_molecules"], len(self.pairs))
        self.assertEqual(dup["counts"]["duplicate_pairs"], len(self.pairs))
        self.assertEqual(dup["values"]["joint_placement_fraction"], 1.0)
        # Reverse-complement assembly is the same evidence.
        rc_report = paired.evaluate([rc(self.genome)], self.pairs, self.cfg)
        paired.validate(rc_report)
        self.assertEqual(rc_report["values"]["joint_placement_fraction"], 1.0)
        # Ambiguous/unusable mate stays in denominator, not placed.
        bad_pairs = [(( "N" * 10, QUAL * 10), (rc(self.genome[6:16]), QUAL * 10))]
        amb = paired.evaluate([self.genome], bad_pairs, self.cfg)
        paired.validate(amb)
        self.assertEqual(amb["counts"]["ambiguous_pair_bases"], 1)
        self.assertEqual(amb["values"]["joint_placement_fraction"], 0.0)
        self.assertEqual(amb["values"]["mate_concordant_fraction"], 0.0)

    def test_old_mappings_remain_backward_compatible(self):
        self.assertEqual(tuple(stage.V2_PAIRED_CONSISTENCY_SNAPSHOT_KEYS),
                         tuple(paired.VALUES))
        self.assertFalse(set(stage.SNAPSHOT_KEYS)
                         & set(stage.V2_PAIRED_CONSISTENCY_SNAPSHOT_KEYS))
        self.assertFalse(set(stage.V2_SNAPSHOT_KEYS)
                         & set(stage.V2_PAIRED_CONSISTENCY_SNAPSHOT_KEYS))
        old = self.stages(covered=self.record(v2_paired=None),
                          uncovered=self.record(v2_paired=None))
        legacy = stage.snapshot_values(old)
        self.assertFalse(any("joint_placement_fraction" in key for key in legacy))
        extended_kmer = stage.snapshot_values(old, include_v2=True)
        self.assertFalse(any("joint_placement_fraction" in key for key in extended_kmer))
        self.assertEqual(stage.snapshot_values(self.stages()), legacy)

    def test_denominator_and_shape_fail_closed(self):
        slim = paired.evaluate([self.genome], self.pairs[:10], self.cfg)
        with self.assertRaises(ValueError):
            stage.snapshot_values(
                self.stages(covered=self.record(v2_paired=slim),
                            uncovered=self.record(v2_paired=slim)),
                include_v2_paired_consistency=True,
            )
        with self.assertRaises(ValueError):
            stage.v2_paired_consistency_snapshot_values(
                {"covered": self.v2, "uncovered": slim})
        tampered = {**self.v2,
                    "values": {**self.v2["values"], "joint_placement_fraction": 0.5}}
        with self.assertRaises(ValueError):
            stage.v2_paired_consistency_snapshot_values(
                {"covered": tampered, "uncovered": tampered})
        bad_config = {**self.v2, "config": {**self.v2["config"], "k": 0}}
        with self.assertRaises(ValueError):
            stage.v2_paired_consistency_snapshot_values(
                {"covered": bad_config, "uncovered": bad_config})
        with self.assertRaises(ValueError):
            stage.v2_paired_consistency_snapshot_values(
                {"covered": {"status": "measured"}, "uncovered": None})
        with self.assertRaises(ValueError):
            stage.v2_paired_consistency_snapshot_values({"covered": None})
        with self.assertRaises(ValueError):
            stage.v2_paired_consistency_snapshot_values(
                {"covered": None, "uncovered": None, "native": None})
        legacy_unavailable = stage.snapshot_values(
            {"covered": {"status": "unavailable", "report": None,
                         "v2_paired_consistency": self.v2},
             "uncovered": {"status": "unavailable", "report": None}})
        self.assertTrue(all(value is None for value in legacy_unavailable.values()))
        with self.assertRaises(ValueError):
            stage.snapshot_values(
                {"covered": {"status": "unavailable", "report": None,
                             "v2_paired_consistency": self.v2},
                 "uncovered": {"status": "unavailable", "report": None}},
                include_v2_paired_consistency=True,
            )

    def test_proof_payload_sampling_and_claims(self):
        proof = {
            "schema": "ivanka.final-consensus-paired-consistency-proof.v1",
            "policy": paired.POLICY,
            "binding_sha256": "a" * 64,
            "implementation": {"probe": "b" * 64},
            "pairs": self.v2["counts"]["pairs"],
            "status": self.v2["status"],
            "counts": self.v2["counts"],
            "values": self.v2["values"],
        }
        mapped = stage.v2_paired_consistency_snapshot_values(
            {"covered": proof, "uncovered": proof})
        self.assertEqual(mapped["covered_joint_placement_fraction"], 1.0)
        sampled = {**self.v2,
                   "sampling": {"method": "bottom-k", "original_pair_count": 65}}
        stage.v2_paired_consistency_snapshot_values(
            {"covered": sampled, "uncovered": sampled})
        for bad in (
            {**self.v2, "sampling": {"method": "prefix", "original_pair_count": 65}},
            {**self.v2, "sampling": "nonsense"},
            {**self.v2, "qualification_claim": True},
            {**self.v2, "policy": "other-policy"},
            # Mistyped configuration values that merely compare equal to
            # the canonical integers are not the canonical configuration:
            # the continuity validator and the k-mer snapshot boundary
            # reject them, and so does this slot.
            {**self.v2, "config": {**self.v2["config"], "min_pairs": True}},
            {**self.v2, "config": {**self.v2["config"], "k": 7.0}},
        ):
            with self.assertRaises(ValueError):
                stage.v2_paired_consistency_snapshot_values(
                    {"covered": bad, "uncovered": bad})

    def test_policy_schema_matches_catalog_and_site(self):
        policy = stage.describe_v2_paired_consistency_policy()
        self.assertEqual(policy["schema"], paired.SCHEMA)
        self.assertEqual(policy["policy"], paired.POLICY)
        self.assertEqual(set(policy["metrics"]),
                         set(stage.V2_PAIRED_CONSISTENCY_SNAPSHOT_KEYS))
        self.assertTrue(set(stage.V2_PAIRED_CONSISTENCY_SNAPSHOT_KEYS)
                        <= set(paired.VALUES))
        names = paired_catalog.catalog()
        details = paired_catalog.explanations()
        descriptions = (SITE / "metric_descriptions.js").read_text()
        categories = (SITE / "metric_categories.js").read_text()
        for prefix in stage.PRODUCTION_STAGES:
            for key in stage.V2_PAIRED_CONSISTENCY_SNAPSHOT_KEYS:
                metric = policy["metrics"][key]
                label, unit = names[f"{prefix}_{key}"]
                self.assertTrue(label)
                self.assertEqual(metric["unit"], unit)
                self.assertEqual(metric["direction"], details[f"{prefix}_{key}"][3])
                self.assertTrue(details[f"{prefix}_{key}"][1])
                for field in ("unit", "direction", "denominator", "missing",
                              "model", "limitation"):
                    self.assertTrue(metric[field], f"{key}.{field}")
                self.assertIn(f'"{prefix}_{key}"', descriptions)
                self.assertIn(f'"{prefix}_{key}"', categories)


if __name__ == "__main__":
    unittest.main()
