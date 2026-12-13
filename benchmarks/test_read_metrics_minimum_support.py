"""Deterministic tests for the minimum-support threshold sensitivity."""
from contextlib import redirect_stdout
from dataclasses import replace
import gzip
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from benchmarks import read_metrics_minimum_support as minimum
from benchmarks.read_metrics_oracle import Config, bounded_fasta, rc

CFG = replace(Config(), k=4, min_q=0, max_pairs=64)
A = "ACGTTGCAGATCGTACCTGA"
B = "GGATTCCATGCTAAGGTTCA"


def pair(seq):
    return ((seq, "I" * len(seq)), (rc(seq), "I" * len(seq)))


def pairs(seqs):
    return [pair(seq) for seq in seqs]


def reads(seq, count):
    """Distinct overlapping fragments of one sequence."""
    return pairs([seq[offset:offset + 12] for offset in range(count)])


def report(contigs, sampled, cfg=CFG, thresholds=minimum.THRESHOLDS):
    result = minimum.evaluate(contigs, sampled, cfg, thresholds)
    minimum.validate(result)
    return result


def outcomes(result, family, value):
    return result["summary"][family][value]["by_threshold"]


class ThresholdLadderTests(unittest.TestCase):
    def test_production_threshold_is_always_evaluated(self):
        result = report([A], reads(A, 2), thresholds=(1, 5))
        self.assertEqual(result["thresholds"], [1, 3, 5])
        self.assertEqual(result["production_threshold"], 3)

    def test_default_ladder_is_reported_sorted(self):
        result = report([A], reads(A, 2))
        self.assertEqual(result["thresholds"],
                         sorted(minimum.THRESHOLDS))

    def test_ladder_is_bounded_after_adding_production(self):
        full = tuple(range(1, minimum.MAX_THRESHOLDS + 1))
        self.assertEqual(report([A], reads(A, 2), thresholds=full)["thresholds"],
                         list(full))
        without_production = tuple(range(4, 4 + minimum.MAX_THRESHOLDS))
        with self.assertRaises(ValueError):
            minimum.evaluate([A], reads(A, 2), CFG, without_production)

    def test_invalid_ladders_are_rejected(self):
        for ladder in ((), (1, 1, 2), (2, 1), (0, 1), (True,), ("1",),
                       tuple(range(1, minimum.MAX_THRESHOLDS + 2))):
            with self.subTest(ladder=ladder):
                with self.assertRaises(ValueError):
                    minimum.evaluate([A], reads(A, 2), CFG, ladder)

    def test_non_integer_production_threshold_is_rejected(self):
        with self.assertRaises(ValueError):
            minimum.evaluate([A], reads(A, 2), replace(CFG, min_pairs=True))


class FounderCaseTests(unittest.TestCase):
    """The twelve requested cases on the sensitivity surface."""

    def test_perfect_sequence_recall_is_one(self):
        result = report([A], reads(A, 2))
        recall = outcomes(result, "kmer", "molecule_kmer_recall")
        self.assertEqual(recall["1"], 1.0)
        self.assertEqual(recall["2"], 1.0)
        # Every read word is in the assembly, so recall is one while available.
        self.assertTrue(all(value == 1.0 for value in recall.values()
                            if value is not None))

    def test_substitutions_never_improve(self):
        damaged = A[:10] + ("G" if A[10] != "G" else "T") + A[11:]
        perfect = report([A], reads(A, 2))
        substituted = report([damaged], reads(A, 2))
        for family, value in (("kmer", "molecule_kmer_recall"),
                              ("kmer", "molecule_kmer_precision"),
                              ("continuity", "longest_supported_segment_nt")):
            with self.subTest(family=family, value=value):
                good = outcomes(perfect, family, value)["1"]
                bad = outcomes(substituted, family, value)["1"]
                self.assertLess(bad, good)

    def test_deletion_shortens_the_longest_segment(self):
        deleted = A[:3] + A[4:]
        perfect = report([A], reads(A, 2))
        damaged = report([deleted], reads(A, 2))
        self.assertLess(
            outcomes(damaged, "continuity", "longest_supported_segment_nt")["1"],
            outcomes(perfect, "continuity", "longest_supported_segment_nt")["1"])

    def test_false_join_has_observed_unsupported_junctions(self):
        crossing = []
        for index in range(9, len(A) + 1):
            word = (A + B)[index:index + 4]
            crossing.append(((word, "IIII"), (rc(word), "IIII")))
            crossing.append(((rc(word), "IIII"), (word, "IIII")))
        sampled = reads(A, 2) + reads(B, 2) + crossing
        result = report([A + B], sampled)
        low = result["families"]["continuity"]["1"]["counts"]
        self.assertGreater(low["observed_junctions"], low["supported_junctions"])
        self.assertLess(
            result["families"]["continuity"]["1"]["values"]["junction_supported_fraction"],
            1.0)
        # At the production threshold the crossing words are no longer
        # reliable, so the false join becomes an unobserved gap instead of an
        # observed unsupported junction.
        high = result["families"]["continuity"]["3"]["counts"]
        self.assertEqual(high["observed_junctions"], high["supported_junctions"])

    def test_fragments_keep_total_but_not_longest(self):
        truth = A + B
        whole = report([truth], reads(truth, 2))
        fragments = report([truth[:16], truth[8:]], reads(truth, 2))
        self.assertGreaterEqual(
            outcomes(fragments, "continuity", "nonredundant_supported_nt")["1"],
            outcomes(whole, "continuity", "nonredundant_supported_nt")["1"])
        self.assertLessEqual(
            outcomes(fragments, "continuity", "longest_supported_segment_nt")["1"],
            outcomes(whole, "continuity", "longest_supported_segment_nt")["1"])

    def test_repeats_are_credited_once(self):
        single = report([A], reads(A, 2))
        repeated = report([A + A], reads(A, 2))
        for threshold in repeated["thresholds"]:
            with self.subTest(threshold=threshold):
                self.assertEqual(
                    outcomes(repeated, "continuity",
                             "nonredundant_supported_nt")[str(threshold)],
                    outcomes(single, "continuity",
                             "nonredundant_supported_nt")[str(threshold)])
        self.assertLessEqual(
            outcomes(repeated, "continuity", "nonredundant_supported_nt")["1"],
            len(A))

    def test_exact_duplicates_do_not_add_support(self):
        one = report([A], reads(A, 2)[:1])
        five = report([A], reads(A, 2)[:1] * 5)
        for family in ("kmer", "continuity"):
            for threshold in one["thresholds"]:
                self.assertEqual(one["families"][family][str(threshold)]["values"],
                                 five["families"][family][str(threshold)]["values"])
        self.assertEqual(one["summary"], five["summary"])

    def test_two_variants_lose_the_weaker_one(self):
        sampled = reads(A, 2) + reads(B, 4)
        result = report([A + B], sampled)
        precision = outcomes(result, "kmer", "molecule_kmer_precision")
        self.assertGreater(precision["2"], precision["3"])
        reliable = outcomes(result, "kmer", "read_kmer_reliable_fraction")
        self.assertEqual([reliable["1"], reliable["2"], reliable["3"]],
                         sorted([reliable["1"], reliable["2"], reliable["3"]],
                                reverse=True))

    def test_low_depth_crosses_the_threshold(self):
        result = report([A], reads(A, 1))
        recall = outcomes(result, "kmer", "molecule_kmer_recall")
        reliable = outcomes(result, "kmer", "read_kmer_reliable_fraction")
        self.assertEqual(recall["1"], 1.0)
        self.assertIsNone(recall["2"])
        self.assertEqual(reliable["1"], 1.0)
        self.assertEqual(reliable["2"], 0.0)

    def test_reverse_complement_is_invariant(self):
        direct = report([A + B], reads(A, 2) + reads(B, 2))
        mirrored = report([rc(A + B)], reads(A, 2) + reads(B, 2))
        self.assertEqual(direct["families"], mirrored["families"])
        self.assertEqual(direct["summary"], mirrored["summary"])

    def test_unmapped_reads_stay_in_the_denominator(self):
        mapped = report([A], reads(A, 2))
        mixed = report([A], reads(A, 2) + reads(B, 2))
        self.assertGreater(
            mixed["families"]["kmer"]["1"]["counts"]["distinct_molecules"],
            mapped["families"]["kmer"]["1"]["counts"]["distinct_molecules"])
        self.assertLess(
            outcomes(mixed, "kmer", "molecule_kmer_recall")["1"],
            outcomes(mapped, "kmer", "molecule_kmer_recall")["1"])

    def test_absent_artifact_is_not_an_empty_assembly(self):
        with tempfile.TemporaryDirectory() as root:
            with self.assertRaises(FileNotFoundError):
                list(bounded_fasta(Path(root) / "absent.fasta", 1000))
        empty = report([], reads(A, 2))
        self.assertEqual(outcomes(empty, "kmer", "molecule_kmer_recall")["1"], 0.0)
        self.assertIsNone(outcomes(empty, "kmer", "molecule_kmer_precision")["1"])
        no_reads = report([A], [])
        for family in ("kmer", "continuity"):
            for value in no_reads["summary"][family]:
                with self.subTest(family=family, value=value):
                    self.assertTrue(all(item is None for item in
                                        outcomes(no_reads, family, value).values()))
        unusable = report([A], pairs(["N" * 12]))
        self.assertIsNone(outcomes(unusable, "kmer", "molecule_kmer_recall")["1"])


class InvariantTests(unittest.TestCase):
    def fixtures(self):
        return (
            ("perfect", [A], reads(A, 3)),
            ("duplicates", [A], reads(A, 2)[:1] * 4),
            ("two-variants", [A + B], reads(A, 2) + reads(B, 4)),
            ("false-join", [A + B], reads(A, 2) + reads(B, 2)),
            ("fragments", [A, B], reads(A + B, 3)),
            ("repeat", [A + A], reads(A, 3)),
            ("deletion", [A[:3] + A[4:]], reads(A, 2)),
            ("unmapped", [A], reads(A, 1) + reads(B, 3)),
            ("empty", [], reads(A, 2)),
            ("no-reads", [A], []),
        )

    def test_support_counts_and_fixed_denominator_fractions_never_increase(self):
        fixed = {
            "kmer": ("molecule_kmer_precision",
                     "assembly_kmer_observed_fraction",
                     "read_kmer_reliable_fraction"),
            "continuity": ("longest_supported_segment_nt",),
        }
        for name, contigs, sampled in self.fixtures():
            result = report(contigs, sampled)
            ladder = result["thresholds"]
            for family in ("kmer", "continuity"):
                for value in result["summary"][family]:
                    with self.subTest(case=name, family=family, value=value):
                        series = [outcomes(result, family, value)[str(item)]
                                  for item in ladder]
                        # Once unavailable, a shrinking reliable set stays
                        # unavailable at every higher threshold.
                        if None in series:
                            self.assertTrue(all(item is None for item in
                                                series[series.index(None):]))
                        if value in fixed[family]:
                            present = [item for item in series
                                       if item is not None]
                            self.assertEqual(present,
                                             sorted(present, reverse=True))
            for family in ("kmer", "continuity"):
                for row in result["families"][family].values():
                    for count in ("reliable_read_kmers", "shared_kmers"):
                        if count in row["counts"]:
                            self.assertLessEqual(
                                row["counts"][count],
                                result["families"][family]["1"]["counts"][count])

    def test_recall_is_not_assumed_monotone(self):
        # A one-molecule foreign region leaves the reliable set at T=2 while
        # the supported assembly words stay, so the ratio can rise.  The
        # summary records the change; no ordering is claimed for it.
        result = report([A], reads(A, 2) + reads(B, 1))
        recall = outcomes(result, "kmer", "molecule_kmer_recall")
        precision = outcomes(result, "kmer", "molecule_kmer_precision")
        self.assertGreater(recall["2"], recall["1"])
        self.assertLess(precision["2"], precision["1"])

    def test_denominators_do_not_depend_on_the_threshold(self):
        for name, contigs, sampled in self.fixtures():
            result = report(contigs, sampled)
            for family in ("kmer", "continuity"):
                rows = result["families"][family].values()
                self.assertEqual(
                    {row["counts"]["pairs"] for row in rows},
                    {next(iter(rows))["counts"]["pairs"]}, name)
                self.assertEqual(
                    {row["counts"]["distinct_molecules"] for row in rows},
                    {next(iter(rows))["counts"]["distinct_molecules"]}, name)

    def test_observed_fraction_is_threshold_independent(self):
        result = report([A + B], reads(A, 2) + reads(B, 2))
        summary = result["summary"]["kmer"]["assembly_kmer_observed_fraction"]
        self.assertTrue(summary["stable"])
        self.assertFalse(summary["threshold_dependent"])
        self.assertEqual(len(summary["distinct"]), 1)

    def test_measured_zero_is_not_missing(self):
        result = report([], reads(A, 2))
        summary = result["summary"]["kmer"]["molecule_kmer_recall"]
        self.assertTrue(summary["measured"])
        self.assertEqual(summary["distinct"], [0.0])

    def test_unavailable_is_not_a_distinct_value(self):
        result = report([A], reads(A, 1))
        summary = result["summary"]["kmer"]["molecule_kmer_recall"]
        self.assertEqual(summary["distinct"], [1.0])
        self.assertIn(None, summary["by_threshold"].values())


class ValidationTests(unittest.TestCase):
    def setUp(self):
        self.result = report([A + B], reads(A, 2) + reads(B, 3))

    def test_json_round_trip_validates(self):
        again = json.loads(json.dumps(self.result))
        self.assertEqual(minimum.validate(again), again)

    def test_one_shot_iterables_score_identically(self):
        contigs = [A + B]
        sampled = reads(A, 2) + reads(B, 3)
        lazy = report(iter(contigs), iter(sampled))
        self.assertEqual(lazy["families"], self.result["families"])
        self.assertEqual(lazy["summary"], self.result["summary"])

    def test_tampered_reports_are_rejected(self):
        def changed(mutate):
            copy = json.loads(json.dumps(self.result))
            mutate(copy)
            return copy

        mutations = (
            lambda item: item.update(schema="other"),
            lambda item: item.update(policy="other"),
            lambda item: item.update(qualification_claim=True),
            lambda item: item.update(thresholds=[1, 3, 2]),
            lambda item: item.update(production_threshold=7),
            lambda item: item["summary"]["kmer"]["molecule_kmer_recall"].update(
                stable=False),
            lambda item: item["families"]["kmer"]["1"]["values"].update(
                molecule_kmer_recall=0.5),
            lambda item: item["families"]["continuity"]["2"]["counts"].update(
                pairs=0),
            lambda item: item["config"].update(k=5),
        )
        for mutate in mutations:
            with self.subTest(mutation=mutate):
                with self.assertRaises(ValueError):
                    minimum.validate(changed(mutate))

    def test_sampling_record_is_optional_and_checked(self):
        with_sampling = json.loads(json.dumps(self.result))
        with_sampling["sampling"] = {
            "method": "bottom-k", "original_pair_count": 5}
        minimum.validate(with_sampling)
        for bad in (4, 6, 0):
            with self.subTest(original_pair_count=bad):
                with_sampling["sampling"]["original_pair_count"] = bad
                with self.assertRaises(ValueError):
                    minimum.validate(with_sampling)
        with_sampling["sampling"] = {
            "method": "prefix", "original_pair_count": 5}
        with self.assertRaises(ValueError):
            minimum.validate(with_sampling)

    def test_summary_tolerates_retained_v2_values(self):
        # A retained v2 continuity row is valid without the v3 junction value;
        # the summary must describe the values that are actually present.
        rows = {
            1: {"values": {"nonredundant_supported_nt": 4,
                           "longest_supported_segment_nt": 4}},
            3: {"values": {"nonredundant_supported_nt": 0,
                           "longest_supported_segment_nt": 0}},
        }
        summary = minimum._summary(rows, 3)
        self.assertEqual(set(summary), {
            "nonredundant_supported_nt", "longest_supported_segment_nt"})
        self.assertTrue(summary["nonredundant_supported_nt"]
                        ["threshold_dependent"])

    def test_different_sample_denominators_are_refused(self):
        other = report([A], reads(A, 2), cfg=replace(CFG, max_pairs=8))
        mixed = json.loads(json.dumps(self.result))
        mixed["families"]["kmer"]["2"] = other["families"]["kmer"]["2"]
        with self.assertRaises(ValueError):
            minimum.validate(mixed)


class PolicyDescriptionTests(unittest.TestCase):
    def test_policy_names_the_declared_minima(self):
        policy = minimum.describe_minimum_support_policy()
        self.assertEqual(policy["schema"], minimum.SCHEMA)
        self.assertEqual(policy["policy"], minimum.POLICY)
        self.assertEqual(policy["support_families"]["kmer"]["production"], 3)
        self.assertEqual(policy["support_families"]["continuity"]["production"], 3)
        self.assertIn("never enter the signed snapshot",
                      policy["publication"])
        self.assertEqual(policy["ladder"]["maximum"], minimum.MAX_THRESHOLDS)


class CommandLineTests(unittest.TestCase):
    def test_cli_emits_a_validated_aggregate(self):
        with tempfile.TemporaryDirectory() as root:
            root = Path(root)
            assembly = root / "assembly.fasta"
            assembly.write_text(">contig\n" + A + "\n")
            for mate in ("1", "2"):
                with gzip.open(root / f"R{mate}.fastq.gz", "wt") as stream:
                    for index, fragment in enumerate(
                            (A[0:12], A[1:13], A[2:14])):
                        stream.write(
                            f"@r{index}/{mate}\n{fragment}\n+\n"
                            + "I" * len(fragment) + "\n")
            argv = ["ivanka-read-min-support", "--assembly", str(assembly),
                    "--reads1", str(root / "R1.fastq.gz"),
                    "--reads2", str(root / "R2.fastq.gz"),
                    "--k", "4", "--min-q", "0", "--thresholds", "1,2,3"]
            output = io.StringIO()
            with mock.patch("sys.argv", argv), redirect_stdout(output):
                minimum.main()
        result = json.loads(output.getvalue())
        minimum.validate(result)
        self.assertEqual(result["thresholds"], [1, 2, 3])
        self.assertEqual(result["sampling"]["method"], "bottom-k")
        # Both families scored the same materialized inputs.
        self.assertIsNotNone(
            result["families"]["continuity"]["1"]["values"]
            ["nonredundant_supported_nt"])


if __name__ == "__main__":
    unittest.main()
