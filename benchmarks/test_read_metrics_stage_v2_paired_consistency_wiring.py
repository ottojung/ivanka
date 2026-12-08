"""Stage-policy v2 paired-consistency snapshot extension: promoted diagnostics.

Locks the additive contract only: the frozen v1 ``SNAPSHOT_KEYS``, the v2
k-mer mapping and the publication proof schema are untouched; joint
paired-read consistency values appear as opt-in v2 keys whose absent
evidence is None, never zero. Synthetic fixtures only; no patient reads.
"""
import random
import unittest
from pathlib import Path

from benchmarks import read_metrics_paired_consistency as paired
from benchmarks import read_metrics_stage_policy as stage
from benchmarks.assembler_bench import metric_catalog_paired as paired_catalog
from benchmarks.assembler_bench import read_metrics_sidecar as sidecar
from benchmarks.read_metrics_oracle import Config, evaluate, rc

SITE = Path(__file__).resolve().parents[1] / "site" / "bench"
QUAL = "I"
FOREIGN = "TTTT" * 20


def make_pair(left, right):
    return ((left, QUAL * len(left)), (right, QUAL * len(right)))


class StageV2PairedConsistencyWiringTests(unittest.TestCase):
    def setUp(self):
        rng = random.Random(20261208)
        self.genome = "".join(rng.choice("ACGT") for _ in range(80))
        self.cfg = Config(k=7, min_q=15, min_pairs=1, insert_min=16,
                          insert_max=16, max_pairs=200)
        self.pairs = [
            make_pair(self.genome[i:i + 10], rc(self.genome[i + 6:i + 16]))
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
        # The default mapping stays byte-identical even when paired
        # evidence is present on the record.
        self.assertEqual(v1_only, stage.snapshot_values(stages))
        self.assertNotIn("covered_joint_placement_fraction", v1_only)
        # The v2 k-mer mapping is untouched by paired evidence.
        kmer_only = stage.snapshot_values(stages, include_v2=True)
        self.assertNotIn("covered_joint_placement_fraction", kmer_only)
        with_paired = stage.snapshot_values(
            stages, include_v2_paired_consistency=True)
        self.assertEqual(
            with_paired,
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
        # Stage attribution is real, not one shared record reused twice.
        self.assertNotEqual(
            with_paired["covered_joint_placement_fraction"],
            with_paired["uncovered_joint_placement_fraction"])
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
        # Both v2 extensions compose on one record.
        both = stage.snapshot_values(
            self.stages(), include_v2=True,
            include_v2_paired_consistency=True)
        self.assertIn("covered_molecule_kmer_recall", both)
        self.assertIn("covered_joint_placement_fraction", both)
        self.assertEqual(both["covered_joint_placement_fraction"], 1.0)

    def test_absent_empty_and_no_reads(self):
        missing = self.stages(covered=self.record(v2_paired=None),
                              uncovered=self.record(v2_paired=None))
        values = stage.snapshot_values(
            missing, include_v2_paired_consistency=True)
        for prefix in stage.PRODUCTION_STAGES:
            for key in stage.V2_PAIRED_CONSISTENCY_SNAPSHOT_KEYS:
                self.assertIsNone(values[f"{prefix}_{key}"])
        # An empty assembly is a measured zero, never a silent absence.
        empty = paired.evaluate([], self.pairs, self.cfg)
        paired.validate(empty)
        self.assertEqual(empty["values"]["joint_placement_fraction"], 0)
        self.assertEqual(empty["values"]["mate_concordant_fraction"], 0)
        # No reads is unavailable, never zero, for every value.
        no_reads = paired.evaluate([self.genome], [], self.cfg)
        paired.validate(no_reads)
        self.assertEqual(no_reads["status"], "no_reads")
        for key in stage.V2_PAIRED_CONSISTENCY_SNAPSHOT_KEYS:
            self.assertIsNone(no_reads["values"][key])
        v1_no_reads = evaluate([self.genome], [], self.cfg)
        values = stage.snapshot_values(
            self.stages(covered=self.record(v1=v1_no_reads,
                                            v2_paired=no_reads),
                        uncovered=self.record(v1=v1_no_reads,
                                              v2_paired=no_reads)),
            include_v2_paired_consistency=True,
        )
        for prefix in stage.PRODUCTION_STAGES:
            for key in stage.V2_PAIRED_CONSISTENCY_SNAPSHOT_KEYS:
                self.assertIsNone(values[f"{prefix}_{key}"])
        none_vals = stage.v2_paired_consistency_snapshot_values(
            {"covered": None, "uncovered": None})
        for prefix in stage.PRODUCTION_STAGES:
            for key in stage.V2_PAIRED_CONSISTENCY_SNAPSHOT_KEYS:
                self.assertIsNone(none_vals[f"{prefix}_{key}"])

    def test_ambiguous_inputs_stay_in_denominator(self):
        ambiguous = paired.evaluate(["N" * 40], self.pairs, self.cfg)
        paired.validate(ambiguous)
        # Ambiguous mates are counted, never dropped; nothing is placed.
        self.assertEqual(ambiguous["counts"]["no_mate_pairs"], 65)
        self.assertEqual(ambiguous["values"]["joint_placement_fraction"], 0)
        values = stage.snapshot_values(
            self.stages(covered=self.record(v2_paired=ambiguous),
                        uncovered=self.record(v2_paired=ambiguous)),
            include_v2_paired_consistency=True,
        )
        self.assertEqual(values["covered_joint_placement_fraction"], 0)
        self.assertEqual(values["covered_mate_concordant_fraction"], 0)
        # A pair with an N base stays in the denominator as ambiguous.
        n_pair = [make_pair("N" + self.genome[1:10],
                            rc(self.genome[6:16]))]
        n_report = paired.evaluate([self.genome], n_pair, self.cfg)
        paired.validate(n_report)
        self.assertEqual(n_report["counts"]["ambiguous_pair_bases"], 1)
        self.assertEqual(n_report["values"]["joint_placement_fraction"], 0)

    def test_substitution_deletion_and_false_join(self):
        base = self.v2["values"]["joint_placement_fraction"]
        self.assertEqual(base, 1.0)
        sub = self.genome[:40] + ("A" if self.genome[40] != "A" else "C")
        sub += self.genome[41:]
        sub_report = paired.evaluate([sub], self.pairs, self.cfg)
        paired.validate(sub_report)
        sub_vals = stage.v2_paired_consistency_snapshot_values(
            {"covered": sub_report, "uncovered": sub_report})
        # One substitution breaks exact placements covering it.
        self.assertLess(sub_vals["covered_joint_placement_fraction"], base)
        self.assertLess(sub_vals["covered_unique_placement_fraction"], base)
        self.assertLess(sub_vals["covered_mate_concordant_fraction"], base)
        dele = self.genome[:40] + self.genome[41:]
        del_report = paired.evaluate([dele], self.pairs, self.cfg)
        paired.validate(del_report)
        del_vals = stage.v2_paired_consistency_snapshot_values(
            {"covered": del_report, "uncovered": del_report})
        self.assertLess(del_vals["covered_joint_placement_fraction"], base)
        self.assertLess(del_vals["covered_mate_concordant_fraction"], base)
        # A foreign tail adds no phantom joint placement.
        chimera = self.genome + "G" * 20
        chim_report = paired.evaluate([chimera], self.pairs, self.cfg)
        paired.validate(chim_report)
        chim_vals = stage.v2_paired_consistency_snapshot_values(
            {"covered": chim_report, "uncovered": chim_report})
        self.assertEqual(
            chim_vals["covered_joint_placement_fraction"], base)
        # A false join of two sequences does not manufacture a joint
        # placement: the cross pair is unplaceable either way, and only
        # concordance distinguishes the joined from the split layout.
        other = ("GTTACGACCATGTCAGGTACCTAGGCTAACGTTAGGCATCCGATGCTAAGGTT"
                 "CGACCTTAGCAGGATCCGTTACGTAGCTAGGCTA")
        cross = [make_pair(self.genome[:20], rc(other[30:50]))]
        split = paired.evaluate([self.genome, other], cross, self.cfg)
        paired.validate(split)
        self.assertEqual(split["counts"]["different_sequence_pairs"], 1)
        self.assertEqual(split["values"]["joint_placement_fraction"], 0)
        self.assertEqual(split["values"]["mate_concordant_fraction"], 0)
        joined = paired.evaluate([self.genome + other], cross, self.cfg)
        paired.validate(joined)
        self.assertEqual(
            joined["counts"]["insert_incompatible_pairs"], 1)
        self.assertEqual(joined["values"]["joint_placement_fraction"], 0)
        self.assertEqual(joined["values"]["mate_concordant_fraction"], 1)

    def test_fragments_repeats_and_duplicates(self):
        base = self.v2["values"]["joint_placement_fraction"]
        # Fragmented correct contigs break pairs spanning the split.
        mid = len(self.genome) // 2
        frags = [self.genome[: mid + 6], self.genome[mid - 6:]]
        frag_report = paired.evaluate(frags, self.pairs, self.cfg)
        paired.validate(frag_report)
        frag_vals = stage.v2_paired_consistency_snapshot_values(
            {"covered": frag_report, "uncovered": frag_report})
        self.assertLess(
            frag_vals["covered_joint_placement_fraction"], base)
        self.assertGreater(
            frag_report["counts"]["different_sequence_pairs"], 0)
        # A doubled assembly makes every pair ambiguous, never double
        # evidence for joint placement.
        repeat = paired.evaluate(
            [self.genome + self.genome], self.pairs, self.cfg)
        paired.validate(repeat)
        repeat_vals = stage.v2_paired_consistency_snapshot_values(
            {"covered": repeat, "uncovered": repeat})
        self.assertEqual(
            repeat_vals["covered_joint_placement_fraction"], 1.0)
        self.assertEqual(
            repeat_vals["covered_unique_placement_fraction"], 0.0)
        self.assertEqual(
            repeat_vals["covered_ambiguous_placement_fraction"], 1.0)
        self.assertEqual(repeat["counts"]["placements_2"], 65)
        # Exact-duplicate read pairs are one molecule: triplicating the
        # sample changes neither the molecule count basis nor the fraction.
        triplicates = self.pairs + self.pairs + self.pairs
        redup = paired.evaluate([self.genome], triplicates, self.cfg)
        paired.validate(redup)
        self.assertEqual(redup["counts"]["distinct_molecules"],
                         len(self.pairs))
        self.assertEqual(
            redup["values"]["joint_placement_fraction"], base)

    def test_two_variants_and_phasing_limitation(self):
        var2 = (self.genome[:40]
                + ("A" if self.genome[40] != "A" else "C")
                + self.genome[41:])
        # Reads from one haplotype only: the reconstruction is complete.
        self.assertEqual(
            self.v2["values"]["joint_placement_fraction"], 1.0)
        # Reads from both haplotypes: the reconstruction missing the second
        # haplotype shows it as unplaced pairs, not as unsupported assembly.
        both_pairs = self.pairs + [
            make_pair(var2[i:i + 10], rc(var2[i + 6:i + 16]))
            for i in range(len(var2) - 15)
        ]
        genome_only = paired.evaluate([self.genome], both_pairs, self.cfg)
        paired.validate(genome_only)
        self.assertLess(
            genome_only["values"]["joint_placement_fraction"], 1.0)
        self.assertLess(
            genome_only["values"]["mate_concordant_fraction"], 1.0)
        both = paired.evaluate([self.genome, var2], both_pairs, self.cfg)
        paired.validate(both)
        both_vals = stage.v2_paired_consistency_snapshot_values(
            {"covered": both, "uncovered": both})
        self.assertEqual(
            both_vals["covered_joint_placement_fraction"], 1.0)
        self.assertEqual(
            both_vals["covered_mate_concordant_fraction"], 1.0)
        # Shared backbone makes most pairs ambiguous: read-only placement
        # does not establish phase or a unique molecule.
        self.assertGreater(
            both_vals["covered_ambiguous_placement_fraction"], 0.0)
        self.assertLess(
            both_vals["covered_unique_placement_fraction"], 1.0)

    def test_strand_low_depth_and_unmapped(self):
        # Reverse-complement assembly is the same evidence.
        rc_report = paired.evaluate([rc(self.genome)], self.pairs,
                                    self.cfg)
        paired.validate(rc_report)
        rc_vals = stage.v2_paired_consistency_snapshot_values(
            {"covered": rc_report, "uncovered": rc_report})
        self.assertEqual(
            rc_vals["covered_joint_placement_fraction"],
            self.v2["values"]["joint_placement_fraction"])
        # Sparse sample below any depth threshold is still measured: exact
        # matching has no reliability cutoff, so few pairs are not missing.
        sparse = paired.evaluate([self.genome], self.pairs[::10],
                                 self.cfg)
        paired.validate(sparse)
        self.assertEqual(sparse["counts"]["distinct_molecules"], 7)
        self.assertEqual(
            sparse["values"]["joint_placement_fraction"], 1.0)
        # A wholly foreign assembly: no mate occurs, so joint and
        # concordance are 0 with unmapped pairs in the denominator.
        foreign_report = paired.evaluate([FOREIGN], self.pairs,
                                         self.cfg)
        paired.validate(foreign_report)
        foreign_vals = stage.v2_paired_consistency_snapshot_values(
            {"covered": foreign_report, "uncovered": foreign_report})
        self.assertEqual(
            foreign_vals["covered_joint_placement_fraction"], 0)
        self.assertEqual(
            foreign_vals["covered_unique_placement_fraction"], 0)
        self.assertEqual(
            foreign_vals["covered_ambiguous_placement_fraction"], 0)
        self.assertEqual(
            foreign_vals["covered_mate_concordant_fraction"], 0)
        self.assertEqual(foreign_report["counts"]["no_mate_pairs"], 65)
        # Orientation and insert reasons are distinguished, never forced
        # to a single best mapping.
        same = paired.evaluate(
            [self.genome], [make_pair(self.genome[:20],
                                       self.genome[30:50])], self.cfg)
        paired.validate(same)
        self.assertEqual(same["counts"]["same_strand_only_pairs"], 1)
        self.assertEqual(same["values"]["mate_concordant_fraction"], 1)
        strict = Config(k=7, min_q=15, min_pairs=1, insert_min=100,
                        insert_max=200, max_pairs=200)
        insert = paired.evaluate(
            [self.genome],
            [make_pair(self.genome[:20], rc(self.genome[30:50]))], strict)
        paired.validate(insert)
        self.assertEqual(insert["counts"]["insert_incompatible_pairs"], 1)
        self.assertEqual(insert["values"]["mate_concordant_fraction"], 1)

    def test_old_mappings_remain_backward_compatible(self):
        self.assertEqual(
            tuple(stage.V2_PAIRED_CONSISTENCY_SNAPSHOT_KEYS),
            tuple(paired.VALUES))
        self.assertFalse(set(stage.SNAPSHOT_KEYS)
                         & set(stage.V2_PAIRED_CONSISTENCY_SNAPSHOT_KEYS))
        self.assertFalse(set(stage.V2_SNAPSHOT_KEYS)
                         & set(stage.V2_PAIRED_CONSISTENCY_SNAPSHOT_KEYS))
        old = self.stages(covered=self.record(v2_paired=None),
                          uncovered=self.record(v2_paired=None))
        legacy = stage.snapshot_values(old)
        # Paired keys never leak into the default or the k-mer mapping.
        self.assertFalse(any(key.endswith("_joint_placement_fraction")
                             or key.endswith("_unique_placement_fraction")
                             or key.endswith("_ambiguous_placement_fraction")
                             or key.endswith("_mate_concordant_fraction")
                             for key in legacy))
        extended = stage.snapshot_values(old, include_v2=True)
        self.assertEqual(
            {k: v for k, v in extended.items()
             if k.endswith("_joint_placement_fraction")},
            {})
        self.assertEqual(
            {k: v for k, v in stage.snapshot_values(
                old, include_v2_paired_consistency=True).items()
             if k.endswith("_molecule_kmer_recall")},
            {})
        # A record carrying paired evidence is still ignored by the
        # default mapping, exactly like unknown collector keys.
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
        self.assertFalse(any(key.endswith("_joint_placement_fraction")
                             for key in proof_values))

    def test_paired_denominator_and_shape_fail_closed(self):
        slim = paired.evaluate([self.genome], self.pairs[:10],
                               self.cfg)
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
                    "values": {**self.v2["values"],
                               "joint_placement_fraction": 0.5}}
        with self.assertRaises(ValueError):
            stage.v2_paired_consistency_snapshot_values(
                {"covered": tampered, "uncovered": tampered})
        bad_config = {**self.v2,
                      "config": {**self.v2["config"], "k": 0}}
        with self.assertRaises(ValueError):
            stage.v2_paired_consistency_snapshot_values(
                {"covered": bad_config, "uncovered": bad_config})
        with self.assertRaises(ValueError):
            stage.v2_paired_consistency_snapshot_values(
                {"covered": {"status": "measured"},
                 "uncovered": None})
        with self.assertRaises(ValueError):
            stage.v2_paired_consistency_snapshot_values({"covered": None})
        with self.assertRaises(ValueError):
            stage.v2_paired_consistency_snapshot_values(
                {"covered": None, "uncovered": None, "native": None})
        legacy_unavailable = stage.snapshot_values(
            {"covered": {"status": "unavailable", "report": None,
                         "v2_paired_consistency": self.v2},
             "uncovered": {"status": "unavailable", "report": None}})
        self.assertTrue(all(value is None
                            for value in legacy_unavailable.values()))
        with self.assertRaises(ValueError):
            stage.snapshot_values(
                {"covered": {"status": "unavailable", "report": None,
                             "v2_paired_consistency": self.v2},
                 "uncovered": {"status": "unavailable", "report": None}},
                include_v2_paired_consistency=True,
            )

    def test_proof_payload_sampling_and_claims(self):
        from benchmarks.assembler_bench import paired_consistency as publication
        assert publication.SCHEMA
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
        self.assertEqual(
            stage.v2_paired_consistency_snapshot_values(
                {"covered": proof, "uncovered": proof}),
            {"covered_joint_placement_fraction": 1.0,
             "covered_unique_placement_fraction": 1.0,
             "covered_ambiguous_placement_fraction": 0.0,
             "covered_mate_concordant_fraction": 1.0,
             "uncovered_joint_placement_fraction": 1.0,
             "uncovered_unique_placement_fraction": 1.0,
             "uncovered_ambiguous_placement_fraction": 0.0,
             "uncovered_mate_concordant_fraction": 1.0},
        )
        sampled = {**self.v2,
                   "sampling": {"method": "bottom-k",
                                "original_pair_count": 65}}
        stage.v2_paired_consistency_snapshot_values(
            {"covered": sampled, "uncovered": sampled})
        for bad in (
            {**self.v2, "sampling": {"method": "prefix",
                                     "original_pair_count": 65}},
            {**self.v2, "sampling": "nonsense"},
            {**self.v2, "qualification_claim": True},
            {**self.v2, "policy": "other-policy"},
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
                self.assertEqual(metric["direction"],
                                 details[f"{prefix}_{key}"][3])
                self.assertTrue(details[f"{prefix}_{key}"][1])
                for field in ("unit", "direction", "denominator", "missing",
                              "model", "limitation"):
                    self.assertTrue(metric[field], f"{key}.{field}")
                self.assertIn(f'"{prefix}_{key}"', descriptions)
                self.assertIn(f'"{prefix}_{key}"', categories)


if __name__ == "__main__":
    unittest.main()
