"""Deterministic fixtures for the molecule-identity sensitivity report."""
import unittest

from benchmarks import read_metrics_duplicate_identity as identity
from benchmarks.read_metrics_oracle import Config, rc

QUAL = "I" * 60
CFG = Config(k=5, min_q=15, min_pairs=2, insert_min=10, insert_max=40,
             max_pairs=100, adapter_trim_min=0)


def pair(left, right, quality=QUAL):
    return ((left, quality[:len(left)]), (right, quality[:len(right)]))


def row(report, distance):
    return report["variants"][f"hamming_{distance}"]


class MoleculeIdentityTests(unittest.TestCase):
    def test_unrelated_pairs_never_merge(self):
        pairs = [pair("ACGTA" * 4, "TTGCA" * 4),
                 pair("GGGCC" * 4, "AAATT" * 4)]
        report = identity.evaluate(pairs, CFG)
        identity.validate(report)
        self.assertEqual(report["production"]["molecules"], 2)
        for distance in report["distances"]:
            self.assertEqual(row(report, distance)["molecules"], 2)
            self.assertEqual(row(report, distance)["merged_production_molecules"], 0)

    def test_exact_duplicate_is_one_production_molecule(self):
        one = pair("ACGTA" * 4, "TTGCA" * 4)
        report = identity.evaluate([one, one], CFG)
        identity.validate(report)
        self.assertEqual(report["production"]["pairs"], 2)
        self.assertEqual(report["production"]["molecules"], 1)
        self.assertEqual(report["production"]["duplicate_pairs"], 1)
        self.assertEqual(row(report, 0)["molecules"], 1)

    def test_quality_only_difference_merges_at_sequence_distance_zero(self):
        sequence = ("ACGTA" * 4, "TTGCA" * 4)
        pairs = [pair(*sequence, quality="I" * 60),
                 pair(*sequence, quality="5" * 60)]
        report = identity.evaluate(pairs, CFG)
        identity.validate(report)
        self.assertEqual(report["production"]["molecules"], 2)
        self.assertEqual(row(report, 0)["molecules"], 1)
        self.assertEqual(row(report, 0)["merged_production_molecules"], 1)

    def test_one_substitution_merges_only_at_distance_one(self):
        left = "ACGTA" * 4
        pairs = [pair(left, "TTGCA" * 4),
                 pair("ACGTT" + left[5:], "TTGCA" * 4)]
        report = identity.evaluate(pairs, CFG)
        identity.validate(report)
        self.assertEqual(row(report, 0)["molecules"], 2)
        self.assertEqual(row(report, 1)["molecules"], 1)
        self.assertEqual(row(report, 2)["molecules"], 1)

    def test_two_substitutions_need_distance_two(self):
        left = "ACGTA" * 4
        changed = left[:2] + "CC" + left[4:]  # two substitutions
        report = identity.evaluate(
            [pair(left, "TTGCA" * 4), pair(changed, "TTGCA" * 4)], CFG)
        identity.validate(report)
        self.assertEqual(row(report, 1)["molecules"], 2)
        self.assertEqual(row(report, 2)["molecules"], 1)

    def test_deletion_is_never_merged(self):
        pairs = [pair("ACGTA" * 4, "TTGCA" * 4),
                 pair("ACGTA" * 4, ("TTGCA" * 4)[1:])]
        report = identity.evaluate(pairs, CFG)
        identity.validate(report)
        for distance in report["distances"]:
            self.assertEqual(row(report, distance)["molecules"], 2)

    def test_two_variants_stay_distinct_below_their_distance(self):
        first = "ACGTA" * 4
        second = first[:2] + "CC" + first[4:]  # two substitutions
        report = identity.evaluate(
            [pair(first, "TTGCA" * 4), pair(second, "TTGCA" * 4)], CFG)
        identity.validate(report)
        self.assertEqual(row(report, 0)["molecules"], 2)
        self.assertEqual(row(report, 1)["molecules"], 2)
        self.assertEqual(row(report, 2)["molecules"], 1)

    def test_reverse_complement_pair_is_not_strand_canonicalized(self):
        left, right = "ACGTA" * 4, "TTGCA" * 4
        mirrored = pair(rc(right), rc(left))
        report = identity.evaluate([pair(left, right), mirrored], CFG)
        identity.validate(report)
        # The support evaluators do not canonicalize read pairs either.
        self.assertEqual(report["production"]["molecules"], 2)
        self.assertEqual(row(report, 0)["molecules"], 2)

    def test_reliability_loss_is_measured(self):
        sequence = ("ACGTA" * 4, "TTGCA" * 4)
        pairs = [pair(*sequence, quality=quality)
                 for quality in ("I" * 60, "5" * 60, "?" * 60)]
        report = identity.evaluate(pairs, CFG)
        identity.validate(report)
        self.assertGreater(report["production"]["reliable_read_kmers"], 0)
        self.assertEqual(row(report, 0)["reliable_read_kmers"], 0)
        self.assertGreater(row(report, 0)["reliable_lost"], 0)
        self.assertEqual(row(report, 0)["reliable_gained"], 0)

    def test_low_depth_is_a_measured_zero_not_missing(self):
        report = identity.evaluate([pair("ACGTA" * 4, "TTGCA" * 4)], CFG)
        identity.validate(report)
        self.assertEqual(report["status"], "measured")
        self.assertEqual(report["production"]["reliable_read_kmers"], 0)
        self.assertEqual(row(report, 0)["reliable_read_kmers"], 0)
        self.assertEqual(row(report, 0)["reliable_gained"], 0)
        self.assertEqual(row(report, 0)["reliable_lost"], 0)

    def test_no_pairs_is_missing_not_zero(self):
        report = identity.evaluate([], CFG)
        identity.validate(report)
        self.assertEqual(report["status"], "no_reads")
        self.assertIsNone(report["production"]["observed_read_kmers"])
        self.assertIsNone(report["production"]["reliable_read_kmers"])
        for distance in report["distances"]:
            self.assertIsNone(row(report, distance)["observed_read_kmers"])
            self.assertIsNone(row(report, distance)["reliable_read_kmers"])

    def test_no_usable_read_kmer_is_missing_but_components_stay_measured(self):
        pairs = [pair("NNNNN" * 4, "NNNNN" * 4),
                 pair("NNNNN" * 4, "NNNNN" * 4, quality="!" * 60)]
        report = identity.evaluate(pairs, CFG)
        identity.validate(report)
        self.assertEqual(report["status"], "no_usable_reads")
        self.assertIsNone(report["production"]["observed_read_kmers"])
        self.assertEqual(report["production"]["molecules"], 2)
        self.assertEqual(row(report, 0)["molecules"], 1)

    def test_sampling_record_must_match_the_sample(self):
        report = identity.evaluate([pair("ACGTA" * 4, "TTGCA" * 4)], CFG)
        report["sampling"] = {"method": "bottom-k", "original_pair_count": 100}
        with self.assertRaises(ValueError):
            identity.validate(report)
        report["sampling"]["original_pair_count"] = 1
        identity.validate(report)

    def test_ladder_is_bounded_and_includes_the_exact_point(self):
        self.assertEqual(identity._distances((1, 2)), (0, 1, 2))
        self.assertEqual(identity._distances((0,)), (0,))
        for bad in ((1, 1), (2, 1), (5,), (-1,), (), (0,) * 9):
            with self.assertRaises(ValueError):
                identity._distances(bad)

    def test_tampered_reports_fail_validation(self):
        report = identity.evaluate(
            [pair("ACGTA" * 4, "TTGCA" * 4), pair("ACGTA" * 4, "TTGCA" * 4)],
            CFG)
        identity.validate(report)
        for mutate in (
            lambda value: value["production"].update(molecules=5),
            lambda value: value["production"].update(duplicate_pairs=7),
            lambda value: value["variants"]["hamming_0"].update(molecules=5),
            lambda value: value["variants"]["hamming_0"].update(
                merged_production_molecules=9),
            lambda value: value["variants"]["hamming_0"].update(
                reliable_gained=1),
            lambda value: value["variants"]["hamming_0"].update(distance=2),
            lambda value: value["variants"]["hamming_0"].update(
                observed_read_kmers=None),
            lambda value: value.update(status="no_reads"),
        ):
            broken = identity.evaluate(
                [pair("ACGTA" * 4, "TTGCA" * 4),
                 pair("ACGTA" * 4, "TTGCA" * 4)], CFG)
            mutate(broken)
            with self.assertRaises(ValueError):
                identity.validate(broken)

    def test_policy_description_stays_diagnostic(self):
        policy = identity.describe_duplicate_identity_policy()
        self.assertEqual(policy["schema"], identity.SCHEMA)
        self.assertIn("byte-identical", policy["production_identity"])
        self.assertIn("policy choice", policy["direction"])
        self.assertIn("never enter the signed snapshot", policy["publication"])


if __name__ == "__main__":
    unittest.main()
