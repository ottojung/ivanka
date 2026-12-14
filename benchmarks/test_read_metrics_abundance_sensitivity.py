"""Deterministic tests for abundance-likelihood sample-size sensitivity."""
from contextlib import redirect_stdout
from dataclasses import replace
import gzip
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from benchmarks import read_metrics_abundance_sensitivity as sensitivity
from benchmarks.read_metrics_oracle import Config, bounded_fasta, rc

CFG = replace(Config(), k=5, min_q=0, min_pairs=1, insert_min=8,
              insert_max=24, max_pairs=16, max_assembly_bases=10000)
A = "ACGTTGCAGATCGTACCTGA"
B = "GGATTCCATGCTAAGGTTCA"
C = "TTTTGGGGCCCCAAAATTTT"
VALUES = ("abundance_fitted_mean_pair_nll",
          "abundance_cross_fitted_mean_pair_nll",
          "abundance_uniform_mean_pair_nll")


def pair(seq):
    return ((seq, "I" * len(seq)), (rc(seq), "I" * len(seq)))


def reads(seq, count):
    """Distinct overlapping fragments of one sequence."""
    return [pair(seq[offset:offset + 12]) for offset in range(count)]


def report(contigs, sampled, cfg=CFG, sizes=(1, 2, 4)):
    result = sensitivity.evaluate(
        contigs, sampled, len(sampled), cfg, sizes, 10 ** 6, 5)
    sensitivity.validate(result)
    return result


def production(result):
    return {name: summary["production_value"]
            for name, summary in result["summary"].items()}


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
        with self.assertRaises(ValueError):
            sensitivity._sizes(tuple(range(4, 4 + sensitivity.MAX_SIZES)),
                               3, 100)

    def test_invalid_ladders_are_rejected(self):
        for ladder in ((), (1, 1, 2), (2, 1), (0, 1), (True,), ("1",)):
            with self.subTest(ladder=ladder):
                with self.assertRaises(ValueError):
                    sensitivity.evaluate([A], reads(A, 2), 2, CFG, ladder)

    def test_incomplete_ranked_sample_is_rejected(self):
        with self.assertRaises(ValueError):
            sensitivity.evaluate([A], reads(A, 2), 5, CFG, (1, 2))
        result = sensitivity.evaluate(
            [A], reads(A, 2), 5, replace(CFG, max_pairs=2), (1, 2))
        sensitivity.validate(result)

    def test_original_count_below_the_sample_is_rejected(self):
        with self.assertRaises(ValueError):
            sensitivity.evaluate([A], reads(A, 2), 1, CFG, (1, 2))

    def test_boolean_production_size_is_rejected(self):
        with self.assertRaises(ValueError):
            sensitivity.evaluate([A], reads(A, 1), 1,
                                 replace(CFG, max_pairs=True))

    def test_invalid_bounds_are_rejected(self):
        for kwargs in ({"matrix_entries": 0}, {"matrix_entries": True},
                       {"folds": 0}, {"folds": True}, {"folds": 2},
                       {"folds": 3}, {"folds": 8}):
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(ValueError):
                    sensitivity.evaluate([A], reads(A, 2), 2, CFG, (1, 2),
                                         **kwargs)
        # One fold disables the cross-fit; the pinned five-fold split is the
        # default.  The publication boundary refuses every other count.
        for folds in (1, 5):
            result = sensitivity.evaluate(
                [A], reads(A, 2), 2, CFG, (1, 2), 10 ** 6, folds)
            sensitivity.validate(result)


class FounderCaseTests(unittest.TestCase):
    """The twelve named Founder cases, aggregate-only on synthetic fixtures."""

    def test_perfect_sequence_is_measured_at_every_size(self):
        result = report([A], reads(A, 10))
        for size, row in result["rows"].items():
            self.assertEqual(row["mapped"]["status"], "measured")
            for name, value in row["mapped"]["values"].items():
                if name == "abundance_cross_fitted_mean_pair_nll" and int(size) < 2:
                    self.assertIsNone(value)
                    continue
                self.assertIsNotNone(value)
                self.assertGreaterEqual(value, 0.0)

    def test_substitutions_worsen_the_single_component_value(self):
        perfect = production(report([A], reads(A, 10)))
        damaged = A[:5] + ("T" if A[5] != "T" else "A") + A[6:]
        substituted = production(report([A], [pair(damaged)] * 10))
        self.assertGreater(
            substituted["abundance_uniform_mean_pair_nll"],
            perfect["abundance_uniform_mean_pair_nll"])

    def test_deletion_worsens_the_single_component_value(self):
        perfect = production(report([A], reads(A, 10)))
        deleted = production(report([A[:8] + A[12:]], reads(A, 10)))
        self.assertGreater(
            deleted["abundance_uniform_mean_pair_nll"],
            perfect["abundance_uniform_mean_pair_nll"])

    def test_false_join_worsens_the_single_component_value(self):
        perfect = production(report([A], reads(A, 10)))
        joined = production(
            report([A[:10] + "ACGTACGTACGT" + A[10:]], reads(A, 10)))
        self.assertGreater(
            joined["abundance_uniform_mean_pair_nll"],
            perfect["abundance_uniform_mean_pair_nll"])

    def test_fragmented_assembly_is_scored_and_worse_in_sample(self):
        perfect = production(report([A], reads(A, 10)))
        fragments = production(report([A[:12], A[8:]], reads(A, 10)))
        self.assertGreater(
            fragments["abundance_fitted_mean_pair_nll"],
            perfect["abundance_fitted_mean_pair_nll"])

    def test_repeats_are_scored_not_crashed(self):
        motif = "ACGTGCTAACGTGCTAACGTGCTA"
        values = production(report([motif], reads(motif, 10)))
        for value in values.values():
            self.assertIsNotNone(value)
            self.assertGreaterEqual(value, 0.0)

    def test_exact_duplicates_and_reverse_complements_do_not_change_values(self):
        single = production(report([A], reads(A, 10)))
        for contigs in ([A, A], [rc(A)]):
            with self.subTest(contigs=contigs):
                other = production(report(contigs, reads(A, 10)))
                for name in VALUES:
                    self.assertAlmostEqual(other[name], single[name], places=6)

    def test_two_variants_are_explained_better_than_one(self):
        sampled = reads(A, 8) + reads(B, 8)
        one = production(report([A], sampled))
        both = production(report([A, B], sampled))
        self.assertLess(both["abundance_uniform_mean_pair_nll"],
                        one["abundance_uniform_mean_pair_nll"])
        self.assertLess(both["abundance_fitted_mean_pair_nll"],
                        one["abundance_fitted_mean_pair_nll"])

    def test_low_depth_is_measured_without_a_cross_fit(self):
        values = production(report([A], reads(A, 1), sizes=(1,)))
        self.assertIsNotNone(values["abundance_fitted_mean_pair_nll"])
        self.assertIsNotNone(values["abundance_uniform_mean_pair_nll"])
        self.assertIsNone(values["abundance_cross_fitted_mean_pair_nll"])

    def test_no_reads_is_missing_not_zero(self):
        result = report([A], [], cfg=replace(CFG, max_pairs=4), sizes=(1, 2))
        self.assertEqual(result["sizes"], [0])
        row = result["rows"]["0"]
        self.assertEqual(row["mapped"]["status"], "no_reads")
        for value in row["mapped"]["values"].values():
            self.assertIsNone(value)

    def test_unmapped_reads_stay_in_the_denominator(self):
        result = report([A], reads(C, 16))
        row = result["rows"]["16"]
        self.assertEqual(row["mapped"]["counts"]["pairs"], 16)
        self.assertGreater(
            row["mapped"]["values"]["abundance_uniform_mean_pair_nll"],
            production(report([A], reads(A, 16)))
            ["abundance_uniform_mean_pair_nll"])

    def test_absent_artifact_is_not_an_empty_assembly(self):
        with self.assertRaises(FileNotFoundError):
            list(bounded_fasta(Path("/nonexistent/assembly.fasta"), 1000))


class SummaryTests(unittest.TestCase):
    def test_stable_and_dependent_values_are_distinguished(self):
        rows = {
            size: {"value": 2.0 if size < 3 else 1.0}
            for size in (1, 2, 3)
        }
        summary = sensitivity._summary(rows, 3)
        self.assertFalse(summary["value"]["stable"])
        self.assertTrue(summary["value"]["sample_size_dependent"])
        self.assertEqual(summary["value"]["production_value"], 1.0)
        self.assertEqual([(change["from"], change["to"])
                          for change in summary["value"]["changes"]],
                         [(2, 3)])

    def test_missing_values_are_excluded_from_distinct(self):
        rows = {size: {"value": None if size == 2 else 1.5}
                for size in (1, 2, 3)}
        summary = sensitivity._summary(rows, 3)["value"]
        self.assertEqual(summary["distinct"], [1.5])
        self.assertTrue(summary["measured"])
        self.assertTrue(summary["stable"])
        self.assertEqual(summary["missing_sizes"], [2])

    def test_tampered_summary_is_refused(self):
        result = report([A], reads(A, 4))
        result["summary"]["abundance_fitted_mean_pair_nll"]["stable"] = False
        with self.assertRaises(ValueError):
            sensitivity.validate(result)


class ValidationTests(unittest.TestCase):
    def test_json_round_trip_validates(self):
        result = report([A], reads(A, 4))
        sensitivity.validate(json.loads(json.dumps(result)))

    def test_tampered_mapped_value_is_refused(self):
        result = report([A], reads(A, 4))
        result["rows"]["4"]["mapped"]["values"][
            "abundance_fitted_mean_pair_nll"] += 1.0
        with self.assertRaises(ValueError):
            sensitivity.validate(result)

    def test_tampered_raw_configuration_is_refused(self):
        result = report([A], reads(A, 4))
        result["rows"]["4"]["raw"]["config"]["k"] = 5.0
        with self.assertRaises(ValueError):
            sensitivity.validate(result)

    def test_tampered_pair_denominator_is_refused(self):
        result = report([A], reads(A, 4))
        result["rows"]["4"]["raw"]["pairs"] = 3
        with self.assertRaises(ValueError):
            sensitivity.validate(result)

    def test_tampered_feasible_pair_counts_are_refused(self):
        result = report([A], reads(A, 4))
        row = result["rows"]["4"]
        row["raw"]["feasible_pair_counts"][0] = row["raw"]["pairs"] + 1
        with self.assertRaises(ValueError):
            sensitivity.validate(result)

    def test_malformed_size_entry_is_refused_as_value_error(self):
        result = report([A], reads(A, 4))
        result["sizes"] = [[]]
        with self.assertRaises(ValueError):
            sensitivity.validate(result)

    def test_missing_row_is_refused(self):
        result = report([A], reads(A, 4))
        del result["rows"]["2"]
        with self.assertRaises(ValueError):
            sensitivity.validate(result)

    def test_mixed_assembly_components_are_refused(self):
        result = report([A], reads(A, 4))
        row = result["rows"]["2"]
        row["raw"]["components"] += 1
        row["raw"]["feasible_pair_counts"].append(1)
        row["raw"]["matrix_entries"] += row["raw"]["pairs"]
        with self.assertRaises(ValueError):
            sensitivity.validate(result)

    def test_sampling_record_is_optional_and_checked(self):
        result = report([A], reads(A, 4))
        result["sampling"] = {"method": "bottom-k", "original_pair_count": 4}
        sensitivity.validate(result)
        for sampling in ({"method": "top-k", "original_pair_count": 4},
                         {"method": "bottom-k", "original_pair_count": 5},
                         {"method": "bottom-k", "original_pair_count": True},
                         {"method": "bottom-k"}):
            with self.subTest(sampling=sampling):
                tampered = json.loads(json.dumps(result))
                tampered["sampling"] = sampling
                with self.assertRaises(ValueError):
                    sensitivity.validate(tampered)

    def test_requested_sizes_are_recorded_and_checked(self):
        result = report([A], reads(A, 4), sizes=(1, 3))
        self.assertEqual(result["requested_sizes"], [1, 3])
        self.assertEqual(result["sizes"], [1, 3, 4])
        result["requested_sizes"] = [1, 2]
        with self.assertRaises(ValueError):
            sensitivity.validate(result)

    def test_report_is_privacy_safe(self):
        text = json.dumps(report([A], reads(A, 4)))
        for private in (A, B, C, "fastq", "/tmp", "assembly.fasta"):
            self.assertNotIn(private, text)

    def test_policy_description(self):
        described = sensitivity.describe_abundance_sensitivity_policy()
        self.assertEqual(described["schema"], sensitivity.SCHEMA)
        self.assertEqual(described["policy"], sensitivity.POLICY)
        self.assertEqual(described["units"], "nats / pair (mean pair negative log likelihood)")
        self.assertEqual(described["direction"], "lower is better")
        self.assertEqual(described["limitations"], list(sensitivity.LIMITATIONS))


class CommandLineTests(unittest.TestCase):
    def write_case(self, root):
        assembly = root / "assembly.fasta"
        assembly.write_text(">contig\n" + A + "\n")
        for mate in ("1", "2"):
            with gzip.open(root / f"R{mate}.fastq.gz", "wt") as stream:
                for index, fragment in enumerate(
                        (A[0:12], A[1:13], A[2:14], A[3:15])):
                    stream.write(
                        f"@r{index}/{mate}\n{fragment}\n+\n"
                        + "I" * len(fragment) + "\n")
        return assembly

    def test_cli_emits_a_validated_aggregate(self):
        with tempfile.TemporaryDirectory() as root:
            root = Path(root)
            assembly = self.write_case(root)
            argv = ["ivanka-read-abundance-sensitivity",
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
        self.assertEqual(result["sampling"],
                         {"method": "bottom-k", "original_pair_count": 4})
        self.assertEqual(
            result["rows"]["4"]["mapped"]["counts"]["pairs"], 4)

    def test_cli_refuses_an_absent_assembly(self):
        with tempfile.TemporaryDirectory() as root:
            root = Path(root)
            self.write_case(root)
            argv = ["ivanka-read-abundance-sensitivity",
                    "--assembly", str(root / "absent.fasta"),
                    "--reads1", str(root / "R1.fastq.gz"),
                    "--reads2", str(root / "R2.fastq.gz"),
                    "--k", "5", "--min-q", "0", "--sizes", "1,2"]
            with mock.patch("sys.argv", argv):
                with self.assertRaises(FileNotFoundError):
                    sensitivity.main()


if __name__ == "__main__":
    unittest.main()
