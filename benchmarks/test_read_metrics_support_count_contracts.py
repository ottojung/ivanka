"""Impossible support counts are refused at the unpinned snapshot boundary.

The k-mer and continuity evaluators are pinned by their proof families'
SCIENCE digests, so their public validators cannot be tightened for retained
proofs without a versioned science revision.  The stage-policy boundary
re-checks the documented count identities that follow from each evaluator's
construction.  Genuine reports (current and retained v2) still pass; a
tampered count that ``evaluate`` can never produce fails closed.  Synthetic
fixtures only; no patient reads.
"""
import copy
import unittest

from benchmarks import read_metrics_continuity as continuity
from benchmarks import read_metrics_kmer_support as kmer
from benchmarks import read_metrics_paired_consistency as paired
from benchmarks import read_metrics_stage_policy as stage
from benchmarks.read_metrics_oracle import Config, rc

GENOME = ("ACGTTGCAAGTCCTAGGATCCGATCGATCGGCTAACGTTAGCATCGATCGTAGCTAGCTAGCATCGATCGATCGT"
          "AGCTAGCATCGATCGTAGCTAGCTAGCATCGATCGATCGTAGCTAGCATCGAT")
PAIRS = [((GENOME[i:i + 12], "I" * 12), (rc(GENOME[i + 3:i + 15]), "I" * 12))
         for i in range(0, len(GENOME) - 14)]
CFG = Config(k=5, min_q=15, min_pairs=2, adapter_trim_min=0, max_pairs=1000,
             insert_min=16, insert_max=16)


def retained_v2(report, schema, policy, extra_counts, values):
    """The same evidence under its retained schema, without current-only keys."""
    old = copy.deepcopy(report)
    old["schema"], old["policy"] = schema, policy
    for key in extra_counts:
        del old["counts"][key]
    old["values"] = {key: old["values"][key] for key in values}
    return old


class SupportCountContractTests(unittest.TestCase):
    def setUp(self):
        self.kmer = kmer.evaluate([GENOME], PAIRS, CFG)
        kmer.validate(self.kmer)
        self.continuity = continuity.evaluate([GENOME], PAIRS, CFG)
        continuity.validate(self.continuity)
        self.paired = paired.evaluate([GENOME], PAIRS, CFG)
        paired.validate(self.paired)

    def kmer_stages(self, report):
        return stage.v2_snapshot_values({"covered": report,
                                         "uncovered": report})

    def continuity_stages(self, report):
        return stage.v2_continuity_snapshot_values({"covered": report,
                                                    "uncovered": report})

    def paired_stages(self, report):
        return stage.v2_paired_consistency_snapshot_values(
            {"covered": report, "uncovered": report})

    def test_genuine_reports_pass_the_boundary(self):
        self.assertEqual(set(self.kmer_stages(self.kmer)),
                         {f"{s}_{k}" for s in ("covered", "uncovered")
                          for k in stage.V2_SNAPSHOT_KEYS})
        self.assertEqual(set(self.continuity_stages(self.continuity)),
                         {f"{s}_{k}" for s in ("covered", "uncovered")
                          for k in stage.V2_CONTINUITY_SNAPSHOT_KEYS})
        self.assertEqual(set(self.paired_stages(self.paired)),
                         {f"{s}_{k}" for s in ("covered", "uncovered")
                          for k in stage.V2_PAIRED_CONSISTENCY_SNAPSHOT_KEYS})

    def test_kmer_adapter_trim_count_exceeds_sampled_mates(self):
        bad = copy.deepcopy(self.kmer)
        bad["counts"]["adapter_trimmed_mates"] = 2 * bad["counts"]["pairs"] + 1
        kmer.validate(bad)  # the pinned evaluator accepts it
        with self.assertRaisesRegex(ValueError, "adapter trim count exceeds"):
            self.kmer_stages(bad)

    def test_kmer_no_read_sample_cannot_reject_read_windows(self):
        empty = kmer.evaluate([GENOME], [], CFG)
        kmer.validate(empty)
        bad = copy.deepcopy(empty)
        bad["counts"]["read_rejected_windows"] = 7
        kmer.validate(bad)  # the pinned evaluator accepts it
        with self.assertRaisesRegex(ValueError, "no-read sample rejects"):
            self.kmer_stages(bad)

    def test_kmer_non_short_contig_needs_a_window(self):
        bad = copy.deepcopy(self.kmer)
        self.assertGreater(bad["counts"]["assembly_contigs"],
                           bad["counts"]["assembly_short_contigs"])
        bad["counts"].update(
            assembly_kmers=0, assembly_kmers_absent=0,
            assembly_kmers_low_depth=0, assembly_kmers_reliable=0,
            assembly_ambiguous_windows=0, shared_kmers=0,
            reliable_read_kmers=0)
        bad["values"] = {"molecule_kmer_recall": None,
                         "molecule_kmer_precision": None,
                         "assembly_kmer_observed_fraction": None,
                         "read_kmer_reliable_fraction": 0}
        kmer.validate(bad)  # the pinned evaluator accepts it
        with self.assertRaisesRegex(ValueError, "contig has no window"):
            self.kmer_stages(bad)

    def test_continuity_adapter_trim_count_exceeds_sampled_mates(self):
        bad = copy.deepcopy(self.continuity)
        bad["counts"]["adapter_trimmed_mates"] = 2 * bad["counts"]["pairs"] + 1
        continuity.validate(bad)  # the pinned evaluator accepts it
        with self.assertRaisesRegex(ValueError, "adapter trim count exceeds"):
            self.continuity_stages(bad)

    def test_continuity_no_read_sample_cannot_reject_read_windows(self):
        empty = continuity.evaluate([GENOME], [], CFG)
        continuity.validate(empty)
        bad = copy.deepcopy(empty)
        bad["counts"]["read_rejected_windows"] = 7
        continuity.validate(bad)  # the pinned evaluator accepts it
        with self.assertRaisesRegex(ValueError, "no-read sample rejects"):
            self.continuity_stages(bad)

    def test_continuity_supported_words_are_exactly_covered_and_credited(self):
        supported = self.continuity["counts"]["supported_assembly_kmers"]
        self.assertGreater(supported, 0)
        covered = copy.deepcopy(self.continuity)
        covered["counts"]["covered_reliable_read_kmers"] = 0
        covered["values"]["read_word_covered_fraction"] = 0
        continuity.validate(covered)  # the pinned evaluator accepts it
        with self.assertRaisesRegex(ValueError, "differ from credit"):
            self.continuity_stages(covered)
        credited = copy.deepcopy(self.continuity)
        credited["counts"]["credited_novel_kmers"] = supported - 1
        self.assertGreaterEqual(credited["counts"]["credited_segments"], 1)
        continuity.validate(credited)  # the pinned evaluator accepts it
        with self.assertRaisesRegex(ValueError, "differ from credit"):
            self.continuity_stages(credited)

    def test_paired_mate_concordance_must_match_its_classes(self):
        # One foreign pair guarantees an unplaced class to move a count from.
        foreign = (("AAATTTAAAT", "I" * 10), ("CCCGGGCCCG", "I" * 10))
        base = paired.evaluate([GENOME], PAIRS + [foreign], CFG)
        paired.validate(base)
        bad = copy.deepcopy(base)
        counts = bad["counts"]
        donor = next(key for key in ("different_sequence_pairs",
                                    "one_mate_pairs", "no_mate_pairs")
                     if counts[key])
        counts[donor] -= 1
        counts["same_strand_only_pairs"] += 1
        paired.validate(bad)  # the pinned evaluator accepts it
        with self.assertRaisesRegex(ValueError, "mate concordance differs"):
            self.paired_stages(bad)

    def test_retained_v2_genuine_reports_still_pass(self):
        old_kmer = retained_v2(
            self.kmer, kmer.V2_SCHEMA, kmer.V2_POLICY,
            ("assembly_contigs", "assembly_short_contigs"),
            ("molecule_kmer_recall", "molecule_kmer_precision",
             "assembly_kmer_observed_fraction", "read_kmer_reliable_fraction"))
        kmer.validate(old_kmer)
        self.kmer_stages(old_kmer)
        old_continuity = retained_v2(
            self.continuity, continuity.V2_SCHEMA, continuity.V2_POLICY,
            ("observed_junctions", "supported_junctions"),
            continuity.V2_VALUES)
        continuity.validate(old_continuity)
        self.continuity_stages(old_continuity)

    def test_retained_v2_reports_are_still_checked(self):
        old_kmer = retained_v2(
            self.kmer, kmer.V2_SCHEMA, kmer.V2_POLICY,
            ("assembly_contigs", "assembly_short_contigs"),
            ("molecule_kmer_recall", "molecule_kmer_precision",
             "assembly_kmer_observed_fraction", "read_kmer_reliable_fraction"))
        old_kmer["counts"]["adapter_trimmed_mates"] = 2 * old_kmer["counts"]["pairs"] + 1
        kmer.validate(old_kmer)
        with self.assertRaisesRegex(ValueError, "adapter trim count exceeds"):
            self.kmer_stages(old_kmer)
        old_continuity = retained_v2(
            self.continuity, continuity.V2_SCHEMA, continuity.V2_POLICY,
            ("observed_junctions", "supported_junctions"),
            continuity.V2_VALUES)
        old_continuity["counts"]["credited_novel_kmers"] -= 1
        continuity.validate(old_continuity)
        with self.assertRaisesRegex(ValueError, "differ from credit"):
            self.continuity_stages(old_continuity)


if __name__ == "__main__":
    unittest.main()
