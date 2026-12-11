"""Deterministic fixtures for the explicit paired-consistency v3 revision.

Version 2 must stay byte-identical: its module digest is checked against the
proof family's recorded science pin, and one complete v2 report is compared
to a frozen literal.  Version 3 is then checked for the physical-placement
identity, for unchanged joint/concordance fractions and for the cases where
legitimate ambiguity must survive.
"""
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import unittest

from benchmarks import read_metrics_paired_consistency as v2
from benchmarks import read_metrics_paired_consistency_v3 as v3
from benchmarks import read_metrics_wiring_fixtures as fixtures
from benchmarks.assembler_bench import paired_consistency as proof
from benchmarks.read_metrics_oracle import Config, rc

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


def evaluate_v3(contigs, reads, cfg=CFG):
    report = v3.evaluate(contigs, reads, cfg)
    v3.validate(report)
    return report


def evaluate_v2(contigs, reads, cfg=CFG):
    report = v2.evaluate(contigs, reads, cfg)
    v2.validate(report)
    return report


class VersionTwoIsUntouchedTests(unittest.TestCase):
    def test_pinned_evaluator_digest_still_matches_the_proof_family(self):
        digest = hashlib.sha256(Path(v2.__file__).read_bytes()).hexdigest()
        self.assertEqual(
            digest,
            proof.SCIENCE["benchmarks.read_metrics_paired_consistency"])

    def test_one_complete_v2_report_is_byte_identical(self):
        frozen = json.loads(
            '{"config": {"adapter_trim_min": 0, "insert_max": 100, '
            '"insert_min": 10, "k": 31, "likelihood_base_budget": 2000000, '
            '"max_assembly_bases": 1000000, "max_pairs": 1000, '
            '"max_unique_windows": 500000, "min_pairs": 3, "min_q": 15, '
            '"noise": 0.01, "seed_blocks": 4, "seeded_candidate_budget": 1000000}, '
            '"counts": {"adapter_trimmed_mates": 0, "ambiguous_pair_bases": 0, '
            '"ambiguous_pairs": 0, "different_sequence_pairs": 0, '
            '"distinct_molecules": 1, "duplicate_pairs": 0, '
            '"insert_incompatible_pairs": 0, "mate_concordant_pairs": 1, '
            '"no_mate_pairs": 0, "one_mate_pairs": 0, "pairs": 1, '
            '"placed_pairs": 1, "placements_1": 1, "placements_2": 0, '
            '"placements_3_4": 0, "placements_5_8": 0, "placements_9_plus": 0, '
            '"same_strand_only_pairs": 0, "unique_pairs": 1}, '
            '"policy": "read-metrics-paired-consistency-v2", '
            '"qualification_claim": false, '
            '"schema": "read-metrics-paired-consistency-v2", '
            '"status": "measured", "values": '
            '{"ambiguous_placement_fraction": 0.0, '
            '"joint_placement_fraction": 1.0, '
            '"mate_concordant_fraction": 1.0, '
            '"unique_placement_fraction": 1.0}}')
        self.assertEqual(evaluate_v2([TRUTH], [inward()]), frozen)


class PhysicalPlacementTests(unittest.TestCase):
    def test_palindromic_fragment_on_self_reverse_complement_counts_once(self):
        # TTACGTGG and its reverse complement CCACGTAA both carry ACGT at
        # position 2; both strand representations describe one locus.
        cfg = replace(Config(), insert_min=4, insert_max=4, adapter_trim_min=0)
        read = pair("ACGT", "ACGT")
        old = evaluate_v2(["TTACGTGG"], [read], cfg)
        new = evaluate_v3(["TTACGTGG"], [read], cfg)
        self.assertEqual(old["counts"]["ambiguous_pairs"], 1)
        self.assertEqual(old["counts"]["placements_2"], 1)
        self.assertEqual(new["counts"]["unique_pairs"], 1)
        self.assertEqual(new["counts"]["ambiguous_pairs"], 0)
        self.assertEqual(new["counts"]["placements_1"], 1)
        self.assertEqual(new["counts"]["placement_representations"], 2)
        # Only the ambiguity bucket changes: the pair is placed either way.
        self.assertEqual(old["values"]["joint_placement_fraction"],
                         new["values"]["joint_placement_fraction"])
        self.assertEqual(old["values"]["mate_concordant_fraction"],
                         new["values"]["mate_concordant_fraction"])
        self.assertEqual(new["values"]["unique_placement_fraction"], 1)
        self.assertEqual(new["values"]["ambiguous_placement_fraction"], 0)

    def test_legitimate_repeat_stays_ambiguous(self):
        # Two distinct loci are genuine ambiguity, not a strand duplicate.
        old = evaluate_v2([TRUTH + TRUTH], [inward()])
        new = evaluate_v3([TRUTH + TRUTH], [inward()])
        self.assertEqual(old["counts"]["placements_2"], 1)
        self.assertEqual(new["counts"]["placements_2"], 1)
        self.assertEqual(new["counts"]["ambiguous_pairs"], 1)
        self.assertEqual(new["counts"]["unique_pairs"], 0)
        self.assertEqual(new["counts"]["placement_representations"], 2)

    def test_mirror_symmetric_repeat_keeps_distinct_loci(self):
        # The two loci are mirror images of each other on one strand view.
        # Choosing the smaller interval blindly would merge them into one
        # placement; canonicalizing onto the canonical strand keeps two.
        repeat = "AAATTTTGGACGTACAAATTTTGG"
        cfg = replace(Config(), insert_min=9, insert_max=9, adapter_trim_min=0)
        read = pair("AAA", "CC")
        old = evaluate_v2([repeat], [read], cfg)
        new = evaluate_v3([repeat], [read], cfg)
        self.assertEqual(old["counts"]["placements_2"], 1)
        self.assertEqual(old["counts"]["ambiguous_pairs"], 1)
        self.assertEqual(new["counts"]["placements_2"], 1)
        self.assertEqual(new["counts"]["ambiguous_pairs"], 1)
        self.assertEqual(new["counts"]["unique_pairs"], 0)
        self.assertEqual(new["counts"]["placement_representations"], 2)
        # The reverse-complement assembly view reports the same multiplicity.
        self.assertEqual(evaluate_v3([rc(repeat)], [read], cfg)["counts"],
                         new["counts"])

    def test_self_reverse_complement_assembly_keeps_ambiguity(self):
        # An assembly equal to its own reverse complement cannot
        # distinguish one locus seen from opposite strands ([0, 4) mirrored
        # is [4, 8)) from a tandem repeat of two loci. Collapsing mirror
        # intervals here would also merge the distinct loci in the
        # mirror-symmetric fixture above, so version 3 conservatively
        # keeps the ambiguity: placements_2, not placements_1.
        contig = "ACGTACGT"
        self.assertEqual(rc(contig), contig)
        cfg = replace(Config(), insert_min=4, insert_max=4, adapter_trim_min=0)
        read = pair("ACGT", "ACGT")
        old = evaluate_v2([contig], [read], cfg)
        new = evaluate_v3([contig], [read], cfg)
        self.assertEqual(old["counts"]["placements_2"], 1)
        self.assertEqual(new["counts"]["placements_2"], 1)
        self.assertEqual(new["counts"]["ambiguous_pairs"], 1)
        self.assertEqual(new["counts"]["unique_pairs"], 0)
        self.assertEqual(new["counts"]["placement_representations"], 2)
        self.assertEqual(new["values"]["joint_placement_fraction"], 1)
        self.assertEqual(new["values"]["mate_concordant_fraction"], 1)
        self.assertEqual(new["values"]["unique_placement_fraction"], 0)
        self.assertEqual(new["values"]["ambiguous_placement_fraction"], 1)

    def test_two_variants_are_each_unique(self):
        variant = list(TRUTH)
        variant[10] = "A" if TRUTH[10] != "A" else "C"
        variant = "".join(variant)

        def inward_on(seq):
            return pair(seq[:20], rc(seq[30:50]))

        old = evaluate_v2([TRUTH, variant], [inward_on(TRUTH), inward_on(variant)])
        new = evaluate_v3([TRUTH, variant], [inward_on(TRUTH), inward_on(variant)])
        self.assertEqual(new["counts"]["placed_pairs"], 2)
        self.assertEqual(new["counts"]["unique_pairs"], 2)
        self.assertEqual(new["values"]["joint_placement_fraction"], 1)
        self.assertEqual(old["values"]["joint_placement_fraction"],
                         new["values"]["joint_placement_fraction"])

    def test_reverse_complement_assembly_has_identical_report(self):
        one = evaluate_v3([TRUTH], [inward()])
        other = evaluate_v3([rc(TRUTH)], [inward()])
        self.assertEqual(one["counts"], other["counts"])
        self.assertEqual(one["values"], other["values"])

    def test_duplicates_unmapped_and_ambiguous_are_unchanged(self):
        read = inward()
        old = evaluate_v2([TRUTH], [read, read, read])
        new = evaluate_v3([TRUTH], [read, read, read])
        self.assertEqual(new["counts"]["distinct_molecules"], 1)
        self.assertEqual(new["counts"]["duplicate_pairs"], 2)
        for key in old["counts"]:
            self.assertEqual(old["counts"][key], new["counts"][key])
        unmapped = pair(OTHER[:20], rc(OTHER[30:50]))
        old_unmapped = evaluate_v2([TRUTH], [unmapped])
        new_unmapped = evaluate_v3([TRUTH], [unmapped])
        self.assertEqual(new_unmapped["counts"]["no_mate_pairs"], 1)
        for key in old_unmapped["counts"]:
            self.assertEqual(old_unmapped["counts"][key],
                             new_unmapped["counts"][key])
        ambiguous = pair("N" + TRUTH[1:20], rc(TRUTH[30:50]))
        old_ambiguous = evaluate_v2([TRUTH], [ambiguous])
        new_ambiguous = evaluate_v3([TRUTH], [ambiguous])
        self.assertEqual(new_ambiguous["counts"]["ambiguous_pair_bases"], 1)
        for key in old_ambiguous["counts"]:
            self.assertEqual(old_ambiguous["counts"][key],
                             new_ambiguous["counts"][key])

    def test_empty_assembly_is_zero_and_no_reads_is_missing(self):
        empty = evaluate_v3([], [inward()])
        self.assertEqual(empty["status"], "measured")
        self.assertEqual(empty["values"]["joint_placement_fraction"], 0)
        no_reads = evaluate_v3([TRUTH], [])
        self.assertEqual(no_reads["status"], "no_reads")
        self.assertTrue(all(value is None for value in no_reads["values"].values()))
        self.assertEqual(no_reads["counts"]["placement_representations"], 0)

    def test_insert_bounds_and_same_strand_are_unchanged(self):
        cfg = replace(CFG, insert_min=100, insert_max=200)
        old = evaluate_v2([TRUTH], [inward()], cfg)
        new = evaluate_v3([TRUTH], [inward()], cfg)
        self.assertEqual(new["counts"]["insert_incompatible_pairs"], 1)
        for key in old["counts"]:
            self.assertEqual(old["counts"][key], new["counts"][key])
        same = pair(TRUTH[:20], TRUTH[30:50])
        old_same = evaluate_v2([TRUTH], [same])
        new_same = evaluate_v3([TRUTH], [same])
        self.assertEqual(new_same["counts"]["same_strand_only_pairs"], 1)
        for key in old_same["counts"]:
            self.assertEqual(old_same["counts"][key], new_same["counts"][key])

    def test_bucket_saturation_stays_a_lower_bound(self):
        repeat = "ACGT" * 50
        read = pair("ACGT" * 5, rc("ACGT" * 5))
        report = evaluate_v3([repeat], [read])
        self.assertEqual(report["counts"]["placements_9_plus"], 1)
        self.assertEqual(report["counts"]["ambiguous_pairs"], 1)
        self.assertGreaterEqual(report["counts"]["placement_representations"],
                                report["counts"]["placements_9_plus"])

    def test_joint_and_concordant_fractions_match_v2_on_fixed_cases(self):
        cases = [
            ([TRUTH], [inward()]),
            ([TRUTH + TRUTH], [inward()]),
            ([TRUTH, OTHER], [inward()]),
            (["TTACGTGG"], [pair("ACGT", "ACGT")]),
            ([TRUTH], [pair(TRUTH[:20], TRUTH[30:50])]),
            ([TRUTH], [pair(OTHER[:20], rc(OTHER[30:50]))]),
            ([], [inward()]),
        ]
        for contigs, reads in cases:
            with self.subTest(contigs=contigs):
                old = evaluate_v2(contigs, reads)
                new = evaluate_v3(contigs, reads)
                self.assertEqual(old["values"]["joint_placement_fraction"],
                                 new["values"]["joint_placement_fraction"])
                self.assertEqual(old["values"]["mate_concordant_fraction"],
                                 new["values"]["mate_concordant_fraction"])
                self.assertEqual(old["counts"]["distinct_molecules"],
                                 new["counts"]["distinct_molecules"])
                for key in ("pairs", "distinct_molecules", "duplicate_pairs",
                            "adapter_trimmed_mates", "ambiguous_pair_bases",
                            "one_mate_pairs", "different_sequence_pairs",
                            "same_strand_only_pairs", "insert_incompatible_pairs",
                            "no_mate_pairs", "mate_concordant_pairs"):
                    self.assertEqual(old["counts"][key], new["counts"][key])
                # v3 can only turn ambiguity into uniqueness, never the reverse.
                self.assertLessEqual(new["counts"]["ambiguous_pairs"],
                                     old["counts"]["ambiguous_pairs"])
                self.assertGreaterEqual(new["counts"]["unique_pairs"],
                                        old["counts"]["unique_pairs"])

    def test_fixture_cases_agree_on_fractions(self):
        for seed in range(20261209, 20261215):
            with self.subTest(seed=seed):
                genome, cfg, pairs, _ = fixtures.oracle_case(seed)
                old = evaluate_v2([genome], pairs, cfg)
                new = evaluate_v3([genome], pairs, cfg)
                self.assertEqual(old["values"]["joint_placement_fraction"],
                                 new["values"]["joint_placement_fraction"])
                self.assertEqual(old["values"]["mate_concordant_fraction"],
                                 new["values"]["mate_concordant_fraction"])
                self.assertLessEqual(new["counts"]["ambiguous_pairs"],
                                     old["counts"]["ambiguous_pairs"])
                self.assertGreaterEqual(new["counts"]["placement_representations"],
                                        sum(new["counts"][key] for key in v3.PLACEMENT_BUCKETS))


class VersionSelectionTests(unittest.TestCase):
    def test_v2_report_validates_under_v3(self):
        v3.validate(evaluate_v2([TRUTH], [inward()]))

    def test_relabelled_or_hybrid_reports_fail_closed(self):
        old = evaluate_v2([TRUTH], [inward()])
        new = evaluate_v3([TRUTH], [inward()])
        with self.assertRaises(ValueError):
            v3.validate({**old, "schema": v3.SCHEMA, "policy": v3.POLICY})
        with self.assertRaises(ValueError):
            v2.validate({**new, "schema": v2.SCHEMA, "policy": v2.POLICY})
        with self.assertRaises(ValueError):
            v3.validate({**new, "counts": old["counts"]})
        with self.assertRaises(ValueError):
            v3.validate({**new, "counts": {**new["counts"],
                                           "placement_representations": 0}})

    def test_v3_validation_rejects_tampering(self):
        report = evaluate_v3([TRUTH], [inward()])
        for change in (
            {"values": {**report["values"], "joint_placement_fraction": 0}},
            {"values": {**report["values"], "ambiguous_placement_fraction": 2}},
            {"counts": {**report["counts"], "placed_pairs": 2}},
            {"counts": {**report["counts"], "unique_pairs": 0}},
            {"qualification_claim": True},
            {"schema": "wrong"},
            {"policy": "wrong"},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                v3.validate({**report, **change})

    def test_v3_sampling_record_is_checked(self):
        report = evaluate_v3([TRUTH], [inward()])
        report["sampling"] = {"method": "bottom-k", "original_pair_count": 1}
        v3.validate(report)
        for sampling in ({"method": "prefix", "original_pair_count": 1},
                         {"method": "bottom-k", "original_pair_count": 0},
                         "nonsense"):
            with self.subTest(sampling=sampling), self.assertRaises(ValueError):
                v3.validate({**report, "sampling": sampling})

    def test_v3_report_is_privacy_safe(self):
        report = evaluate_v3([TRUTH], [inward()])
        text = json.dumps(report, sort_keys=True)
        for secret in (TRUTH, "I" * 20, "/tmp", "fastq"):
            self.assertNotIn(secret, text)


if __name__ == "__main__":
    unittest.main()
