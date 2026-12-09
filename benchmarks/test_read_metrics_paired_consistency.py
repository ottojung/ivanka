"""Deterministic fixtures for the paired-consistency v2 evaluator."""
from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
import tempfile
import unittest

from benchmarks import read_metrics_paired_consistency as c
from benchmarks.read_metrics_oracle import Config, bounded_fasta, rc

CFG = replace(Config(), insert_min=10, insert_max=100, adapter_trim_min=0,
              max_pairs=1000)
TRUTH = ("CACCGGGAAAGCCACTTCCCCTTTGTCGGGAAACAACGAATTACATCAGTGTCAAGCGACGATGCC"
         "TATATCGCACCATC")
OTHER = ("GTTACGACCATGTCAGGTACCTAGGCTAACGTTAGGCATCCGATGCTAAGGTTCGACCTTAGCA"
         "GGATCCGTTACGTAGCTAGGCTA")


def pair(left, right, quality="I"):
    return ((left, quality * len(left)), (right, quality * len(right)))


def inward(fragment_start=30, fragment_end=50, left_len=20):
    """A proper inward pair: left forward, right reverse-complemented."""
    return pair(TRUTH[:left_len], rc(TRUTH[fragment_start:fragment_end]))


def evaluate(contigs, reads, cfg=CFG):
    report = c.evaluate(contigs, reads, cfg)
    c.validate(report)
    return report


class PairedConsistencyTests(unittest.TestCase):
    def test_perfect_inward_pair_is_unique(self):
        r = evaluate([TRUTH], [inward()])
        self.assertEqual(r["status"], "measured")
        self.assertEqual(r["counts"]["placed_pairs"], 1)
        self.assertEqual(r["counts"]["unique_pairs"], 1)
        self.assertEqual(r["counts"]["ambiguous_pairs"], 0)
        self.assertEqual(r["counts"]["placements_1"], 1)
        self.assertEqual(r["values"]["joint_placement_fraction"], 1)
        self.assertEqual(r["values"]["unique_placement_fraction"], 1)
        self.assertEqual(r["values"]["ambiguous_placement_fraction"], 0)
        self.assertEqual(r["values"]["mate_concordant_fraction"], 1)

    def test_substitution_in_a_mate_breaks_exact_placement(self):
        right = list(rc(TRUTH[30:50]))
        right[5] = "A" if right[5] != "A" else "C"
        r = evaluate([TRUTH], [pair(TRUTH[:20], "".join(right))])
        self.assertEqual(r["counts"]["placed_pairs"], 0)
        self.assertEqual(r["counts"]["one_mate_pairs"], 1)
        self.assertEqual(r["values"]["joint_placement_fraction"], 0)

    def test_deletion_in_a_mate_breaks_exact_placement(self):
        right = rc(TRUTH[30:50])
        right = right[:5] + right[6:]
        r = evaluate([TRUTH], [pair(TRUTH[:20], right)])
        self.assertEqual(r["counts"]["placed_pairs"], 0)
        self.assertEqual(r["counts"]["one_mate_pairs"], 1)

    def test_same_strand_only_is_not_inward_concordant(self):
        r = evaluate([TRUTH], [pair(TRUTH[:20], TRUTH[30:50])])
        self.assertEqual(r["counts"]["placed_pairs"], 0)
        self.assertEqual(r["counts"]["same_strand_only_pairs"], 1)
        # Concordance only says the mates share a sequence in some
        # orientation; it does not claim an inward fragment.
        self.assertEqual(r["values"]["mate_concordant_fraction"], 1)

    def test_insert_bounds_are_enforced(self):
        cfg = replace(CFG, insert_min=100, insert_max=200)
        r = evaluate([TRUTH], [inward()], cfg)
        self.assertEqual(r["counts"]["placed_pairs"], 0)
        self.assertEqual(r["counts"]["insert_incompatible_pairs"], 1)
        # The mates are concordant even when the insert length is not.
        self.assertEqual(r["values"]["mate_concordant_fraction"], 1)

    def test_overlapping_mates_are_allowed(self):
        r = evaluate([TRUTH], [pair(TRUTH[:30], rc(TRUTH[10:40]))])
        self.assertEqual(r["counts"]["placed_pairs"], 1)
        self.assertEqual(r["counts"]["unique_pairs"], 1)

    def test_repeat_yields_multiple_placements(self):
        r = evaluate([TRUTH + TRUTH], [inward()])
        self.assertEqual(r["counts"]["ambiguous_pairs"], 1)
        self.assertEqual(r["counts"]["placements_2"], 1)
        self.assertEqual(r["values"]["unique_placement_fraction"], 0)
        self.assertEqual(r["values"]["ambiguous_placement_fraction"], 1)

    def test_mates_on_different_sequences_are_classified(self):
        r = evaluate([TRUTH, OTHER], [pair(TRUTH[:20], rc(OTHER[30:50]))])
        self.assertEqual(r["counts"]["placed_pairs"], 0)
        self.assertEqual(r["counts"]["different_sequence_pairs"], 1)
        self.assertEqual(r["values"]["mate_concordant_fraction"], 0)

    def test_duplicate_read_pairs_are_one_molecule(self):
        read = inward()
        r = evaluate([TRUTH], [read, read, read])
        self.assertEqual(r["counts"]["pairs"], 3)
        self.assertEqual(r["counts"]["distinct_molecules"], 1)
        self.assertEqual(r["counts"]["duplicate_pairs"], 2)
        self.assertEqual(r["values"]["joint_placement_fraction"], 1)

    def test_reverse_complement_contig_collapses(self):
        one = evaluate([TRUTH], [inward()])
        many = evaluate([TRUTH, rc(TRUTH), TRUTH.lower()], [inward()])
        self.assertEqual(one["counts"], many["counts"])
        self.assertEqual(one["values"], many["values"])

    def test_unmapped_reads_are_counted_not_dropped(self):
        r = evaluate([TRUTH], [pair(OTHER[:20], rc(OTHER[30:50]))])
        self.assertEqual(r["counts"]["no_mate_pairs"], 1)
        self.assertEqual(r["values"]["joint_placement_fraction"], 0)
        self.assertEqual(r["values"]["mate_concordant_fraction"], 0)

    def test_ambiguous_pair_bases_stay_in_denominator(self):
        left = "N" + TRUTH[1:20]
        r = evaluate([TRUTH], [pair(left, rc(TRUTH[30:50]))])
        self.assertEqual(r["counts"]["ambiguous_pair_bases"], 1)
        self.assertEqual(r["counts"]["distinct_molecules"], 1)
        self.assertEqual(r["values"]["joint_placement_fraction"], 0)
        self.assertEqual(r["values"]["mate_concordant_fraction"], 0)

    def test_empty_assembly_is_zero_not_missing(self):
        r = evaluate([], [inward()])
        self.assertEqual(r["counts"]["distinct_molecules"], 1)
        self.assertEqual(r["values"]["joint_placement_fraction"], 0)
        self.assertEqual(r["values"]["mate_concordant_fraction"], 0)

    def test_no_reads_is_missing_not_zero(self):
        r = evaluate([TRUTH], [])
        self.assertEqual(r["status"], "no_reads")
        self.assertTrue(all(value is None for value in r["values"].values()))

    def test_absent_artifact_is_not_an_empty_assembly(self):
        with tempfile.TemporaryDirectory() as directory:
            absent = Path(directory) / "absent.fasta"
            with self.assertRaises(FileNotFoundError):
                list(bounded_fasta(absent, CFG.max_assembly_bases))
        empty = evaluate([], [inward()])
        self.assertEqual(empty["counts"]["pairs"], 1)

    def test_multiplicity_bucket_saturates_honestly(self):
        repeat = "ACGT" * 50
        read = pair("ACGT" * 5, rc("ACGT" * 5))
        r = evaluate([repeat], [read])
        self.assertEqual(r["counts"]["placements_9_plus"], 1)
        self.assertEqual(r["counts"]["ambiguous_pairs"], 1)

    def test_bucket_boundary_eight_versus_nine(self):
        eight = evaluate([TRUTH * 8], [inward()])
        self.assertEqual(eight["counts"]["placements_5_8"], 1)
        self.assertEqual(eight["counts"]["placements_9_plus"], 0)
        nine = evaluate([TRUTH * 9], [inward()])
        self.assertEqual(nine["counts"]["placements_5_8"], 0)
        self.assertEqual(nine["counts"]["placements_9_plus"], 1)

    def test_occurrence_budget_refuses_rather_than_truncating(self):
        from unittest.mock import patch
        with patch.object(c, "MAX_OCCURRENCE_CHECKS", 0):
            with self.assertRaisesRegex(ValueError, "occurrence budget exceeded"):
                c.evaluate([TRUTH], [inward()], CFG)

    def test_quality_distinct_records_are_distinct_molecules(self):
        left, right = TRUTH[:20], rc(TRUTH[30:50])
        r = evaluate([TRUTH], [pair(left, right, "I"), pair(left, right, "J")])
        self.assertEqual(r["counts"]["distinct_molecules"], 2)
        self.assertEqual(r["counts"]["duplicate_pairs"], 0)

    def test_adapter_trim_happens_before_molecule_collapse(self):
        cfg = replace(CFG, adapter_trim_min=12)
        adapter = "AGATCGGAAGAG"
        read = pair(TRUTH[:10], TRUTH[10:20])
        raw = ((TRUTH[:10] + adapter, "I" * (10 + len(adapter))),
               (TRUTH[10:20] + adapter, "I" * (10 + len(adapter))))
        r = evaluate([TRUTH], [raw, read], cfg)
        self.assertEqual(r["counts"]["adapter_trimmed_mates"], 2)
        self.assertEqual(r["counts"]["distinct_molecules"], 1)
        self.assertEqual(r["counts"]["duplicate_pairs"], 1)

    def test_report_is_privacy_safe(self):
        r = evaluate([TRUTH], [inward()])
        text = json.dumps(r, sort_keys=True)
        for secret in (TRUTH, "I" * 20, "/tmp", "fastq"):
            self.assertNotIn(secret, text)

    def test_report_validation_rejects_tampering(self):
        r = evaluate([TRUTH], [inward()])
        r["sampling"] = {"method": "bottom-k", "original_pair_count": 1}
        c.validate(r)
        for key, value in (("schema", "wrong"), ("policy", "wrong"),
                           ("qualification_claim", True)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                c.validate({**r, key: value})
        for change in ({"counts": {**r["counts"], "placed_pairs": 2}},
                       {"counts": {**r["counts"], "unique_pairs": 0}},
                       {"values": {**r["values"], "joint_placement_fraction": 0}},
                       {"values": {**r["values"], "ambiguous_placement_fraction": 2}}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                c.validate({**r, **change})
        no_reads = evaluate([TRUTH], [])
        forged = deepcopy(no_reads)
        forged["values"]["joint_placement_fraction"] = 0
        with self.assertRaises(ValueError):
            c.validate(forged)

    def test_false_join_places_spanning_pair_uniquely(self):
        # Exact joint placement cannot detect a false join that happens to
        # place a spanning pair within the insert bounds: the joined contig
        # places the pair uniquely, while the correct separate contigs
        # place only one mate each. This pins that phasing limitation.
        joined = TRUTH[:40] + OTHER[40:]
        spanning = pair(joined[25:45], rc(joined[45:65]))
        on_joined = evaluate([joined], [spanning])
        self.assertEqual(on_joined["counts"]["placed_pairs"], 1)
        self.assertEqual(on_joined["counts"]["unique_pairs"], 1)
        self.assertEqual(on_joined["values"]["joint_placement_fraction"], 1)
        on_correct = evaluate([TRUTH, OTHER], [spanning])
        self.assertEqual(on_correct["counts"]["placed_pairs"], 0)
        self.assertEqual(on_correct["counts"]["one_mate_pairs"], 1)

    def test_two_variants_place_and_dropped_variant_counts(self):
        variant = list(TRUTH)
        variant[10] = "A" if TRUTH[10] != "A" else "C"
        variant = "".join(variant)

        def inward_on(seq):
            return pair(seq[:20], rc(seq[30:50]))

        both = evaluate([TRUTH, variant], [inward_on(TRUTH), inward_on(variant)])
        self.assertEqual(both["counts"]["placed_pairs"], 2)
        self.assertEqual(both["values"]["joint_placement_fraction"], 1)
        dropped = evaluate([TRUTH], [inward_on(TRUTH), inward_on(variant)])
        self.assertEqual(dropped["counts"]["placed_pairs"], 1)
        self.assertEqual(dropped["counts"]["one_mate_pairs"], 1)
        self.assertEqual(dropped["values"]["joint_placement_fraction"], 0.5)

    def test_assembly_deletion_breaks_mate_placement(self):
        deleted = TRUTH[:40] + TRUTH[45:]
        r = evaluate([deleted], [inward()])
        self.assertEqual(r["counts"]["placed_pairs"], 0)
        self.assertEqual(r["counts"]["one_mate_pairs"], 1)
        self.assertEqual(r["values"]["joint_placement_fraction"], 0)

    def test_single_molecule_is_measured_without_minimum_support(self):
        # There is no minimum-molecule threshold in this evaluator: one
        # distinct molecule yields measured fractions (see rigor audit).
        r = evaluate([TRUTH], [inward()])
        self.assertEqual(r["counts"]["distinct_molecules"], 1)
        self.assertEqual(r["status"], "measured")
        self.assertEqual(r["values"]["joint_placement_fraction"], 1)


if __name__ == "__main__":
    unittest.main()
