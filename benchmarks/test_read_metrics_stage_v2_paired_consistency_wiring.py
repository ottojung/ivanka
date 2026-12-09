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


def pair(left, right):
    return ((left, "I" * len(left)), (right, "I" * len(right)))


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

    def test_present_paired_consistency_is_additive(self):
        empty = paired.evaluate([], self.pairs, self.cfg)
        stages = self.stages(covered=self.record(),
                             uncovered=self.record(v2_paired=empty))
        v1_only = stage.snapshot_values(stages)
        self.assertEqual(v1_only, stage.snapshot_values(stages))
        self.assertNotIn("covered_joint_placement_fraction", v1_only)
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
        empty = paired.evaluate([], self.pairs, self.cfg)
        paired.validate(empty)
        self.assertEqual(empty["values"]["joint_placement_fraction"], 0.0)
        self.assertEqual(empty["values"]["unique_placement_fraction"], 0.0)
        self.assertEqual(empty["values"]["ambiguous_placement_fraction"], 0.0)
        self.assertEqual(empty["values"]["mate_concordant_fraction"], 0.0)
        no_reads = paired.evaluate([self.genome], [], self.cfg)
        paired.validate(no_reads)
        self.assertEqual(no_reads["status"], "no_reads")
        for key in stage.V2_PAIRED_CONSISTENCY_SNAPSHOT_KEYS:
            self.assertIsNone(no_reads["values"][key])

    def test_substitution_deletion_unmapped_reverse_complement_and_duplicates(self):
        # substitution in a mate breaks exact placement but denominator remains.
        right = list(rc(self.genome[6:16]))
        right[2] = "A" if right[2] != "A" else "C"
        bad_sub = [pair(self.genome[0:10], "".join(right))]
        sub = paired.evaluate([self.genome], bad_sub, self.cfg)
        self.assertEqual(sub["values"]["joint_placement_fraction"], 0.0)
        self.assertEqual(sub["counts"]["one_mate_pairs"], 1)

        # deletion in a mate breaks exact placement.
        # Use a dedicated non-repetitive contig so the shortened mate has no
        # alternate exact joint placement.
        contig = "ACGTACGTACGTACGTACGTACGTACGTACGTACGT"
        left = contig[0:10]
        right = rc(contig[6:16])
        bad_del = [pair(left, right[:4] + right[5:])]
        dele = paired.evaluate([contig], bad_del, self.cfg)
        self.assertEqual(dele["values"]["joint_placement_fraction"], 0.0)
        self.assertEqual(dele["counts"]["one_mate_pairs"], 1)

        # unmapped reads counted, not dropped.
        foreign = "TTTTACGTAC"
        unmapped = [pair(foreign, rc("GGGGACGTAC"))]
        un = paired.evaluate([self.genome], unmapped, self.cfg)
        self.assertEqual(un["counts"]["no_mate_pairs"], 1)
        self.assertEqual(un["values"]["joint_placement_fraction"], 0.0)
        self.assertEqual(un["values"]["mate_concordant_fraction"], 0.0)

        # reverse-complement assembly collapses to the same result.
        rc_only = paired.evaluate([rc(self.genome)], self.pairs, self.cfg)
        self.assertEqual(self.v2["counts"], rc_only["counts"])
        self.assertEqual(self.v2["values"], rc_only["values"])

        # duplicate read pairs count once.
        dup = paired.evaluate([self.genome], [self.pairs[0], self.pairs[0]], self.cfg)
        self.assertEqual(dup["counts"]["pairs"], 2)
        self.assertEqual(dup["counts"]["distinct_molecules"], 1)
        self.assertEqual(dup["counts"]["duplicate_pairs"], 1)
        self.assertEqual(dup["values"]["joint_placement_fraction"], 1.0)

    def test_false_join_fragment_repeat_and_two_variants(self):
        # fragment/support loss: missing middle removes placements.
        frag = self.genome[:30] + self.genome[50:]
        frag_r = paired.evaluate([frag], self.pairs, self.cfg)
        self.assertLess(frag_r["values"]["joint_placement_fraction"], 1.0)

        # false join / wrong orientation: same-strand-only is not joint-inward.
        same_strand = [pair(self.genome[:10], self.genome[6:16])]
        ss = paired.evaluate([self.genome], same_strand, self.cfg)
        self.assertEqual(ss["counts"]["placed_pairs"], 0)
        self.assertEqual(ss["counts"]["same_strand_only_pairs"], 1)
        self.assertEqual(ss["values"]["mate_concordant_fraction"], 1.0)

        # repeat creates ambiguity.
        rep = paired.evaluate([self.genome + self.genome], [self.pairs[0]], self.cfg)
        self.assertEqual(rep["counts"]["ambiguous_pairs"], 1)
        self.assertGreater(rep["values"]["ambiguous_placement_fraction"], 0.0)

        # two variants: reads from one haplotype are placed only on that
        # haplotype; reads from both are both counted in denominator.
        alt = list(self.genome)
        for i in (20, 21, 22, 23):
            alt[i] = {"A": "C", "C": "A", "G": "T", "T": "G"}[alt[i]]
        alt = "".join(alt)
        pairs_alt = [
            ((alt[i:i + 10], QUAL * 10),
             (rc(alt[i + 6:i + 16]), QUAL * 10))
            for i in range(len(alt) - 15)
        ]
        one_hap = paired.evaluate([self.genome, alt], self.pairs[:5], self.cfg)
        self.assertEqual(one_hap["counts"]["distinct_molecules"], 5)
        self.assertEqual(one_hap["values"]["joint_placement_fraction"], 1.0)
        # Use reads that span the variant so the two haplotypes are distinct
        # molecules (shared flanking reads collapse by identical sequence).
        mixed = self.pairs[15:20] + pairs_alt[15:20]
        both_haps = paired.evaluate([self.genome, alt], mixed, self.cfg)
        self.assertEqual(both_haps["counts"]["distinct_molecules"], 10)
        self.assertEqual(both_haps["values"]["joint_placement_fraction"], 1.0)

    def test_low_depth_insert_incompatible_and_ambiguous_unusable(self):
        # low depth / sparse sample: one pair still yields a measured fraction.
        one = paired.evaluate([self.genome], [self.pairs[0]], self.cfg)
        paired.validate(one)
        self.assertEqual(one["counts"]["distinct_molecules"], 1)
        self.assertEqual(one["values"]["joint_placement_fraction"], 1.0)

        # insert incompatible: mates concordant on sequence but no joint placement.
        tight = Config(k=7, min_q=15, min_pairs=1, insert_min=100, insert_max=120, max_pairs=200)
        ins = paired.evaluate([self.genome], [self.pairs[0]], tight)
        self.assertEqual(ins["counts"]["placed_pairs"], 0)
        self.assertEqual(ins["counts"]["insert_incompatible_pairs"], 1)
        self.assertEqual(ins["values"]["mate_concordant_fraction"], 1.0)

        # ambiguous base in a mate: pair stays in denominator as ambiguous_pair_bases.
        bad_left = "N" + self.genome[1:10]
        amb = paired.evaluate([self.genome], [pair(bad_left, rc(self.genome[6:16]))], self.cfg)
        self.assertEqual(amb["counts"]["ambiguous_pair_bases"], 1)
        self.assertEqual(amb["counts"]["distinct_molecules"], 1)
        self.assertEqual(amb["values"]["joint_placement_fraction"], 0.0)

    def test_default_v1_unchanged_and_proof_payloads(self):
        # Existing no-v2 record still maps exactly as v1.
        plain = {"covered": {"status": "measured", "report": self.v1},
                 "uncovered": {"status": "unavailable", "report": None}}
        before = stage.snapshot_values(plain)
        self.assertEqual(stage.snapshot_values(plain, include_v2_paired_consistency=False), before)
        self.assertEqual(stage.snapshot_values(plain, include_v2_paired_consistency=True),
                         {**before,
                          "covered_joint_placement_fraction": None,
                          "covered_unique_placement_fraction": None,
                          "covered_ambiguous_placement_fraction": None,
                          "covered_mate_concordant_fraction": None,
                          "uncovered_joint_placement_fraction": None,
                          "uncovered_unique_placement_fraction": None,
                          "uncovered_ambiguous_placement_fraction": None,
                          "uncovered_mate_concordant_fraction": None})

        # Proof-shaped payload accepted; provenance keys ignored.
        proof = {
            "schema": "ivanka.final-consensus-paired-consistency-proof.v1",
            "policy": paired.POLICY,
            "status": self.v2["status"],
            "counts": self.v2["counts"],
            "values": self.v2["values"],
            "config": self.v2["config"],
        }
        mapped = stage.v2_paired_consistency_snapshot_values(
            {"covered": proof, "uncovered": None})
        self.assertEqual(mapped["covered_joint_placement_fraction"], 1.0)
        self.assertIsNone(mapped["uncovered_joint_placement_fraction"])

        # Unavailable carrying evidence is rejected.
        bad = {"covered": {"status": "unavailable", "report": None, "v2_paired_consistency": self.v2},
               "uncovered": {"status": "unavailable", "report": None}}
        with self.assertRaises(ValueError):
            stage.snapshot_values(bad, include_v2_paired_consistency=True)

        # Denominator mismatch rejected.
        other = dict(self.v2)
        other_counts = dict(self.v2["counts"])
        other_counts["pairs"] = other_counts["pairs"] + 1
        other_counts["distinct_molecules"] = other_counts["distinct_molecules"] + 1
        other_counts["no_mate_pairs"] = other_counts["no_mate_pairs"] + 1
        other["counts"] = other_counts
        with self.assertRaises(ValueError):
            stage.v2_paired_consistency_snapshot_values({"covered": other, "uncovered": self.v2})

    def test_policy_and_site_catalog_consistency(self):
        policy = stage.describe_v2_paired_consistency_policy()
        self.assertEqual(policy["schema"], paired.SCHEMA)
        self.assertEqual(policy["policy"], paired.POLICY)
        self.assertEqual(set(policy["metrics"]), set(stage.V2_PAIRED_CONSISTENCY_SNAPSHOT_KEYS))
        for name, metric in policy["metrics"].items():
            self.assertIn(metric["direction"], {"higher", "lower"})
            self.assertIn(metric["unit"], {"fraction", "nt"})
            self.assertTrue(metric["denominator"])
            self.assertIn("missing", metric)
        # Existing site/catalog keys must already include the paired v2 keys.
        js = (SITE / "metric_categories.js").read_text(encoding="utf-8")
        desc = (SITE / "metric_descriptions.js").read_text(encoding="utf-8")
        for stage_name in stage.PRODUCTION_STAGES:
            for key in stage.V2_PAIRED_CONSISTENCY_SNAPSHOT_KEYS:
                full = f"{stage_name}_{key}"
                self.assertIn(full, js)
                self.assertIn(full, desc)
                self.assertIn(full, paired_catalog.catalog())


if __name__ == "__main__":
    unittest.main()
