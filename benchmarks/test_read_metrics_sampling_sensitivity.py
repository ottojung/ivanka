"""Deterministic tests for the original-pair sample-size sensitivity."""
from contextlib import redirect_stdout
from dataclasses import replace
import gzip
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from benchmarks import read_metrics_sampling_sensitivity as sensitivity
from benchmarks.read_metrics_oracle import (
    Config, bounded_fasta, original_pair_sample, rc,
)

CFG = replace(Config(), k=5, min_q=0, min_pairs=1, insert_min=8,
              insert_max=24, max_pairs=32, max_assembly_bases=10000)
A = "ACGTTGCAGATCGTACCTGA"
B = "GGATTCCATGCTAAGGTTCA"


def pair(seq):
    return ((seq, "I" * len(seq)), (rc(seq), "I" * len(seq)))


def pairs(seqs):
    return [pair(seq) for seq in seqs]


def reads(seq, count):
    """Distinct overlapping fragments of one sequence."""
    return pairs([seq[offset:offset + 12] for offset in range(count)])


def report(contigs, sampled, cfg=CFG, sizes=(1, 2, 4), cell_budget=10**8):
    result = sensitivity.evaluate(
        contigs, sampled, len(sampled), cfg, sizes, cell_budget)
    sensitivity.validate(result)
    return result


def values(result, family, value):
    return result["summary"][family][value]["by_size"]


class SizeLadderTests(unittest.TestCase):
    def test_production_size_is_always_evaluated(self):
        result = report([A], reads(A, 4), sizes=(1, 2))
        self.assertEqual(result["sizes"], [1, 2, 4])
        self.assertEqual(result["production_size"], 4)

    def test_ladder_is_clamped_to_the_available_sample(self):
        result = report([A], reads(A, 3), sizes=(2, 100))
        self.assertEqual(result["sizes"], [2, 3])
        self.assertEqual(result["available_pairs"], 3)
        self.assertEqual(result["original_pair_count"], 3)

    def test_default_ladder_is_reported_for_a_small_sample(self):
        result = report([A], reads(A, 2), sizes=sensitivity.SIZES)
        self.assertEqual(result["sizes"], [2])

    def test_ladder_is_bounded(self):
        full = tuple(range(1, sensitivity.MAX_SIZES + 1))
        self.assertEqual(
            sensitivity._sizes(full, sensitivity.MAX_SIZES,
                               sensitivity.MAX_SIZES), full)
        with self.assertRaises(ValueError):
            sensitivity._sizes(
                tuple(range(1, sensitivity.MAX_SIZES + 2)),
                sensitivity.MAX_SIZES, sensitivity.MAX_SIZES)
        # The cap applies after the production size joins the ladder: 32
        # requested sizes omitting production would evaluate 33 rows.
        with self.assertRaises(ValueError):
            sensitivity._sizes(tuple(range(4, 4 + sensitivity.MAX_SIZES)),
                               3, 100)

    def test_invalid_ladders_are_rejected(self):
        for ladder in ((), (1, 1, 2), (2, 1), (0, 1), (True,), ("1",)):
            with self.subTest(ladder=ladder):
                with self.assertRaises(ValueError):
                    sensitivity.evaluate([A], reads(A, 2), 2, CFG, ladder)

    def test_incomplete_ranked_sample_is_rejected(self):
        # The source has five pairs but only two were supplied.
        with self.assertRaises(ValueError):
            sensitivity.evaluate([A], reads(A, 2), 5, CFG, (1, 2))
        # The complete sample for max_pairs=2 is two of the five pairs.
        result = sensitivity.evaluate(
            [A], reads(A, 2), 5, replace(CFG, max_pairs=2), (1, 2))
        sensitivity.validate(result)

    def test_original_count_below_the_sample_is_rejected(self):
        with self.assertRaises(ValueError):
            sensitivity.evaluate([A], reads(A, 2), 1, CFG, (1, 2))

    def test_non_integer_production_size_is_rejected(self):
        with self.assertRaises(ValueError):
            sensitivity.evaluate([A], reads(A, 2), 2,
                                 replace(CFG, max_pairs=True))


class NestedSampleTests(unittest.TestCase):
    def write_reads(self, root, count):
        for mate in ("1", "2"):
            with gzip.open(root / f"R{mate}.fastq.gz", "wt") as stream:
                for index, fragment in enumerate(
                        (A[0:12], A[1:13], A[2:14], A[3:15], A[4:16],
                         A[5:17], A[6:18], A[7:19], A[8:20], B[0:12])[:count]):
                    stream.write(
                        f"@r{index}/{mate}\n{fragment}\n+\n"
                        + "I" * len(fragment) + "\n")

    def test_smaller_samples_are_prefixes_of_the_larger_sample(self):
        with tempfile.TemporaryDirectory() as root:
            root = Path(root)
            self.write_reads(root, 10)
            path1, path2 = root / "R1.fastq.gz", root / "R2.fastq.gz"
            full, total = original_pair_sample(path1, path2, 10)
            self.assertEqual(total, 10)
            for size in (1, 3, 7, 10):
                with self.subTest(size=size):
                    smaller, _ = original_pair_sample(path1, path2, size)
                    self.assertEqual(smaller, full[:size])
            result = sensitivity.evaluate(
                [A], full, total, replace(CFG, max_pairs=10), (1, 3, 10))
            self.assertEqual(result["sizes"], [1, 3, 10])


class FounderCaseTests(unittest.TestCase):
    """The twelve requested cases on the sample-size sensitivity surface."""

    def test_perfect_sequence_recall_is_one_at_every_size(self):
        result = report([A], reads(A, 4))
        for value in values(result, "kmer", "molecule_kmer_recall").values():
            self.assertEqual(value, 1.0)

    def test_substitutions_never_improve(self):
        damaged = A[:10] + ("G" if A[10] != "G" else "T") + A[11:]
        sampled = reads(A, 4)
        perfect = report([A], sampled)
        substituted = report([damaged], sampled)
        for family, value in (("kmer", "molecule_kmer_recall"),
                              ("kmer", "molecule_kmer_precision"),
                              ("continuity", "longest_supported_segment_nt")):
            with self.subTest(family=family, value=value):
                good = values(perfect, family, value)["4"]
                bad = values(substituted, family, value)["4"]
                self.assertLessEqual(bad, good)

    def test_deletion_shortens_the_longest_segment(self):
        deleted = A[:3] + A[4:]
        sampled = reads(A, 4)
        perfect = report([A], sampled)
        damaged = report([deleted], sampled)
        self.assertLessEqual(
            values(damaged, "continuity", "longest_supported_segment_nt")["4"],
            values(perfect, "continuity", "longest_supported_segment_nt")["4"])

    def test_false_join_has_observed_unsupported_junctions(self):
        crossing = []
        for index in range(9, len(A) + 1):
            word = (A + B)[index:index + 5]
            crossing.append(((word, "IIIII"), (rc(word), "IIIII")))
            crossing.append(((rc(word), "IIIII"), (word, "IIIII")))
        sampled = reads(A, 2) + reads(B, 2) + crossing
        result = report([A + B], sampled, sizes=(1, 2, 4))
        observed = [row["counts"]["observed_junctions"]
                    for row in result["families"]["continuity"].values()]
        supported = [row["counts"]["supported_junctions"]
                     for row in result["families"]["continuity"].values()]
        self.assertTrue(any(o > s for o, s in zip(observed, supported)))

    def test_fragments_keep_total_but_not_longest(self):
        truth = A + B
        sampled = reads(truth, 4)
        whole = report([truth], sampled)
        fragments = report([truth[:16], truth[8:]], sampled)
        self.assertGreaterEqual(
            values(fragments, "continuity", "nonredundant_supported_nt")["4"],
            values(whole, "continuity", "nonredundant_supported_nt")["4"])
        self.assertLessEqual(
            values(fragments, "continuity", "longest_supported_segment_nt")["4"],
            values(whole, "continuity", "longest_supported_segment_nt")["4"])

    def test_repeats_are_credited_once(self):
        sampled = reads(A, 4)
        single = report([A], sampled)
        repeated = report([A + A], sampled)
        for size in repeated["sizes"]:
            with self.subTest(size=size):
                self.assertEqual(
                    values(repeated, "continuity",
                           "nonredundant_supported_nt")[str(size)],
                    values(single, "continuity",
                           "nonredundant_supported_nt")[str(size)])
        self.assertLessEqual(
            values(repeated, "continuity", "nonredundant_supported_nt")["4"],
            len(A))

    def test_exact_duplicates_do_not_add_support(self):
        one = report([A], reads(A, 1), sizes=(1,))
        five = report([A], reads(A, 1) * 5, sizes=(1, 2, 4))
        for family in sensitivity.FAMILIES:
            for value, entry in one["summary"][family].items():
                with self.subTest(family=family, value=value):
                    self.assertEqual(
                        entry["production_value"],
                        five["summary"][family][value]["production_value"])

    def test_two_variants_are_both_measured(self):
        result = report([A + B], reads(A, 2) + reads(B, 4))
        precision = values(result, "kmer", "molecule_kmer_precision")
        self.assertTrue(any(value is not None for value in precision.values()))

    def test_low_depth_is_distinct_from_absent(self):
        low = report([A], reads(A, 1), cfg=replace(CFG, min_pairs=2))
        recall = values(low, "kmer", "molecule_kmer_recall")
        self.assertIsNone(recall["1"])
        absent = report([A], [], sizes=(1,))
        self.assertEqual(absent["sizes"], [0])
        self.assertTrue(all(value is None
                            for value in values(absent, "kmer",
                                                "molecule_kmer_recall").values()))

    def test_reverse_complement_is_invariant(self):
        sampled = reads(A, 2) + reads(B, 2)
        direct = report([A + B], sampled)
        mirrored = report([rc(A + B)], sampled)
        self.assertEqual(direct["summary"], mirrored["summary"])

    def test_unmapped_reads_stay_in_the_denominator(self):
        foreign = [((B[offset:offset + 12], "I" * 12),
                    (B[offset:offset + 12], "I" * 12))
                   for offset in range(4)]
        sampled = reads(A, 2) + foreign
        result = report([A], sampled)
        self.assertLess(
            values(result, "kmer", "molecule_kmer_recall")["6"], 1.0)
        row = result["families"]["paired"]["6"]
        self.assertEqual(row["counts"]["distinct_molecules"], 6)
        # The two A molecules place; all four foreign molecules stay in the
        # denominator, so the fraction is a measured third, not missing.
        self.assertEqual(
            values(result, "paired", "joint_placement_fraction")["6"],
            2 / 6)

    def test_absent_empty_and_no_reads_differ(self):
        with tempfile.TemporaryDirectory() as root:
            with self.assertRaises(FileNotFoundError):
                list(bounded_fasta(Path(root) / "absent.fasta",
                                   CFG.max_assembly_bases))
        empty = report([], reads(A, 4))
        self.assertEqual(values(empty, "kmer", "molecule_kmer_recall")["4"], 0)
        self.assertIsNone(values(empty, "kmer", "molecule_kmer_precision")["4"])
        self.assertEqual(values(empty, "paired",
                                "joint_placement_fraction")["4"], 0.0)
        self.assertIsNotNone(values(empty, "exact", "exact_mean_pair_nll")["4"])
        no_reads = report([A], [])
        self.assertEqual(no_reads["sizes"], [0])
        for family in sensitivity.FAMILIES:
            for value, entry in no_reads["summary"][family].items():
                with self.subTest(family=family, value=value):
                    self.assertIsNone(entry["production_value"])
                    self.assertFalse(entry["measured"])

    def test_exact_budget_refusal_is_missing_not_zero(self):
        result = report([A], reads(A, 4), cell_budget=0)
        exact = result["summary"]["exact"]["exact_mean_pair_nll"]
        seeded = result["summary"]["exact"][
            "seeded_mean_pair_nll_upper_bound"]
        self.assertFalse(exact["measured"])
        self.assertTrue(all(value is None
                            for value in exact["by_size"].values()))
        self.assertTrue(seeded["measured"])
        self.assertEqual(
            result["families"]["exact"]["4"]["exact_status"],
            "budget_exceeded")


class SummaryTests(unittest.TestCase):
    def test_stable_and_dependent_values_are_distinguished(self):
        result = report([A + B], reads(A, 2) + reads(B, 4) + reads(A, 2))
        recall = result["summary"]["kmer"]["molecule_kmer_recall"]
        self.assertIn("stable", recall)
        self.assertEqual(recall["stable"], len(recall["distinct"]) <= 1)
        self.assertEqual(recall["sample_size_dependent"],
                         len(recall["distinct"]) > 1)
        self.assertEqual(recall["production_size"], 8)
        self.assertEqual(recall["production_value"], recall["by_size"]["8"])
        self.assertEqual(recall["changes"], [
            change for change in recall["changes"]
            if change["from_value"] != change["to_value"]])
        # Both kinds occur in this family: recall is stable at one while
        # precision moves with the sample size.
        self.assertTrue(recall["stable"])
        self.assertTrue(
            result["summary"]["kmer"]["molecule_kmer_precision"]
            ["sample_size_dependent"])
        self.assertTrue(any(entry["stable"] for entry
                            in result["summary"]["kmer"].values()))
        self.assertTrue(any(entry["sample_size_dependent"] for entry
                            in result["summary"]["kmer"].values()))

    def test_missing_values_are_excluded_from_distinct(self):
        summary = sensitivity._summary(
            {1: {"x": None}, 2: {"x": 0.0}}, 2)["x"]
        self.assertEqual(summary["distinct"], [0.0])
        self.assertTrue(summary["measured"])
        self.assertEqual(summary["missing_sizes"], [1])
        self.assertFalse(summary["sample_size_dependent"])

    def test_tampered_summary_is_refused(self):
        result = report([A], reads(A, 4))

        def flip_size(entry):
            key = sorted(entry["by_size"])[0]
            entry["by_size"][key] = (
                123.456 if entry["by_size"][key] != 123.456 else 0.0)

        for mutate in (
                lambda item: flip_size(
                    item["summary"]["kmer"]["molecule_kmer_recall"]),
                lambda item: item["summary"]["kmer"]["molecule_kmer_recall"]
                .update(distinct=[]),
                lambda item: flip_size(
                    item["summary"]["exact"]["exact_mean_pair_nll"]),
                lambda item: item["summary"]["continuity"][
                    "longest_supported_segment_nt"].update(
                        stable=not item["summary"]["continuity"][
                            "longest_supported_segment_nt"]["stable"]),
        ):
            changed = json.loads(json.dumps(result))
            mutate(changed)
            with self.subTest(mutation=mutate):
                with self.assertRaises(ValueError):
                    sensitivity.validate(changed)


class ValidationTests(unittest.TestCase):
    def setUp(self):
        self.result = report([A + B], reads(A, 2) + reads(B, 2))

    def test_json_round_trip_validates(self):
        sensitivity.validate(json.loads(json.dumps(self.result)))

    def test_tampered_rows_and_config_are_refused(self):
        mutations = (
            lambda item: item["families"]["kmer"]["1"]["values"].update(
                molecule_kmer_recall=0.5),
            lambda item: item["families"]["kmer"]["2"]["counts"].update(
                pairs=0),
            lambda item: item["families"]["kmer"]["1"]["config"].update(
                max_pairs=99),
            lambda item: item["families"]["continuity"]["2"]["config"].update(
                k=4),
            lambda item: item["families"]["paired"]["1"].update(
                qualification_claim=True),
            lambda item: item["families"]["exact"]["2"].update(
                exact_status="invented"),
            lambda item: item["config"].update(k=6),
            lambda item: item.update(sizes=[1]),
        )
        for mutate in mutations:
            changed = json.loads(json.dumps(self.result))
            mutate(changed)
            with self.subTest(mutation=mutate):
                with self.assertRaises(ValueError):
                    sensitivity.validate(changed)

    def test_mixed_sample_denominators_are_refused(self):
        other = report([A], reads(A, 2), cfg=replace(CFG, max_pairs=2))
        mixed = json.loads(json.dumps(self.result))
        mixed["families"]["kmer"]["1"] = other["families"]["kmer"]["1"]
        with self.assertRaises(ValueError):
            sensitivity.validate(mixed)

    def test_mixed_sample_with_same_config_is_refused(self):
        # Same configuration, sizes and pair counts, but a different sample:
        # four distinct molecules against one molecule repeated four times.
        # Only the cross-family sample identity can refuse this mix.
        cfg = replace(CFG, max_pairs=4)
        distinct = report([A], reads(A, 4), cfg=cfg, sizes=(1, 2, 4))
        duplicated = report([A], reads(A, 1) * 4, cfg=cfg, sizes=(1, 2, 4))
        self.assertEqual(
            duplicated["families"]["kmer"]["4"]["counts"]["distinct_molecules"],
            1)
        self.assertEqual(
            distinct["families"]["paired"]["4"]["counts"]["distinct_molecules"],
            4)
        mixed = json.loads(json.dumps(distinct))
        mixed["families"]["kmer"] = duplicated["families"]["kmer"]
        mixed["summary"]["kmer"] = duplicated["summary"]["kmer"]
        with self.assertRaises(ValueError):
            sensitivity.validate(mixed)

    def test_exact_row_inconsistencies_are_refused(self):
        result = report([A], reads(A, 4))

        def refresh(changed):
            changed["summary"]["exact"] = sensitivity._family_summary(
                {"exact": changed["families"]["exact"]})["exact"]
            return changed

        def drop_max_gap(changed):
            del changed["families"]["exact"]["4"]["max_pair_seed_truncation_gap"]

        def inflate_cells(changed):
            changed["families"]["exact"]["4"]["charged_cells"] = 10**18

        def drop_mean_gap(changed):
            changed["families"]["exact"]["4"]["mean_seed_truncation_gap"] = None

        def seeded_no_reads(changed):
            row = changed["families"]["exact"]["4"]
            row["seeded_status"] = "no_reads"
            row["seeded_mean_pair_nll_upper_bound"] = None

        for mutate in (drop_max_gap, inflate_cells, drop_mean_gap,
                       seeded_no_reads):
            with self.subTest(mutation=mutate.__name__):
                changed = refresh(json.loads(json.dumps(result)))
                mutate(changed)
                changed = refresh(changed)
                with self.assertRaises(ValueError):
                    sensitivity.validate(changed)

    def test_boolean_production_size_is_refused(self):
        small = report([A], reads(A, 1), sizes=(1,))
        self.assertEqual(small["available_pairs"], 1)
        changed = json.loads(json.dumps(small))
        changed["production_size"] = True
        with self.assertRaises(ValueError):
            sensitivity.validate(changed)

    def test_oracle_status_and_count_inconsistencies_are_refused(self):
        result = report([A], reads(A, 4))

        def refresh(changed):
            changed["summary"]["oracle"] = sensitivity._family_summary(
                {"oracle": changed["families"]["oracle"]})["oracle"]
            return changed

        def fake_refusal(changed):
            changed["families"]["oracle"]["4"]["likelihood_status"] = (
                "budget_exceeded")

        def inflate_shared(changed):
            row = changed["families"]["oracle"]["4"]
            row["counts"]["shared_kmers"] = (
                row["counts"]["reliable_kmers"] + 1)

        def drop_tolerant(changed):
            changed["families"]["oracle"]["4"]["counts"][
                "tolerant_compatible_pairs"] = None

        def fake_fraction(changed):
            changed["families"]["oracle"]["4"]["values"][
                "read_kmer_recall"] = 0.5

        for mutate in (fake_refusal, inflate_shared, drop_tolerant,
                       fake_fraction):
            with self.subTest(mutation=mutate.__name__):
                changed = refresh(json.loads(json.dumps(result)))
                mutate(changed)
                changed = refresh(changed)
                with self.assertRaises(ValueError):
                    sensitivity.validate(changed)

    def test_boolean_sampling_count_is_refused(self):
        small = report([A], reads(A, 1), sizes=(1,))
        changed = json.loads(json.dumps(small))
        changed["sampling"] = {
            "method": "bottom-k", "original_pair_count": True}
        with self.assertRaises(ValueError):
            sensitivity.validate(changed)

    def test_requested_sizes_are_recorded_and_checked(self):
        result = report([A], reads(A, 4), sizes=(1, 2, 100))
        self.assertEqual(result["requested_sizes"], [1, 2, 100])
        self.assertEqual(result["sizes"], [1, 2, 4])
        changed = json.loads(json.dumps(result))
        changed["requested_sizes"] = [2, 4]
        with self.assertRaises(ValueError):
            sensitivity.validate(changed)

    def test_sampling_record_is_optional_and_checked(self):
        with_sampling = json.loads(json.dumps(self.result))
        with_sampling["sampling"] = {
            "method": "bottom-k", "original_pair_count": 4}
        sensitivity.validate(with_sampling)
        for bad in (3, 5):
            with self.subTest(original_pair_count=bad):
                with_sampling["sampling"]["original_pair_count"] = bad
                with self.assertRaises(ValueError):
                    sensitivity.validate(with_sampling)
        with_sampling["sampling"] = {
            "method": "prefix", "original_pair_count": 4}
        with self.assertRaises(ValueError):
            sensitivity.validate(with_sampling)

    def test_report_is_privacy_safe(self):
        sampled = reads(A, 2) + reads(B, 2)
        text = json.dumps(report([A + B], sampled))
        for left, _ in sampled:
            self.assertNotIn(left[0], text)
        self.assertNotIn(str(Path.cwd()), text)

    def test_policy_description(self):
        policy = sensitivity.describe_sampling_sensitivity_policy()
        self.assertEqual(policy["schema"], sensitivity.SCHEMA)
        self.assertEqual(policy["policy"], sensitivity.POLICY)
        self.assertEqual(set(policy["families"]), set(sensitivity.FAMILIES))
        self.assertEqual(policy["ladder"]["maximum"], sensitivity.MAX_SIZES)
        self.assertIn("never enter the signed snapshot",
                      policy["publication"])


class CommandLineTests(unittest.TestCase):
    def test_cli_emits_a_validated_aggregate(self):
        with tempfile.TemporaryDirectory() as root:
            root = Path(root)
            assembly = root / "assembly.fasta"
            assembly.write_text(">contig\n" + A + "\n")
            for mate in ("1", "2"):
                with gzip.open(root / f"R{mate}.fastq.gz", "wt") as stream:
                    for index, fragment in enumerate(
                            (A[0:12], A[1:13], A[2:14], A[3:15])):
                        stream.write(
                            f"@r{index}/{mate}\n{fragment}\n+\n"
                            + "I" * len(fragment) + "\n")
            argv = ["ivanka-read-sampling-sensitivity",
                    "--assembly", str(assembly),
                    "--reads1", str(root / "R1.fastq.gz"),
                    "--reads2", str(root / "R2.fastq.gz"),
                    "--k", "5", "--min-q", "0", "--sizes", "1,2,4"]
            output = io.StringIO()
            with mock.patch("sys.argv", argv), redirect_stdout(output):
                sensitivity.main()
        result = json.loads(output.getvalue())
        sensitivity.validate(result)
        self.assertEqual(result["sizes"], [1, 2, 4])
        self.assertEqual(result["sampling"]["method"], "bottom-k")
        self.assertEqual(result["sampling"]["original_pair_count"], 4)
        self.assertIsNotNone(
            result["families"]["continuity"]["4"]["values"]
            ["nonredundant_supported_nt"])


if __name__ == "__main__":
    unittest.main()
