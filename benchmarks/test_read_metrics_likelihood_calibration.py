"""Deterministic tests for the likelihood ground-truth calibration."""
from dataclasses import replace
import gzip
import json
from pathlib import Path
import random
import tempfile
import unittest

from benchmarks import read_metrics_likelihood_calibration as calibration
from benchmarks.read_metrics_oracle import Config, rc

CFG = replace(Config(), k=15, min_pairs=1, insert_min=100, insert_max=400,
              max_pairs=24, max_assembly_bases=4000, adapter_trim_min=0)

_rng = random.Random(20261212)
TRUTH = "".join(_rng.choice("ACGT") for _ in range(800))


def read_pairs(truth, count=24, seed=424242):
    rng = random.Random(seed)
    pairs = []
    for _ in range(count):
        seq = rng.choice(truth)
        length = rng.randint(150, min(300, len(seq)))
        start = rng.randint(0, len(seq) - length)
        fragment = seq[start:start + length]
        left, right = fragment[:50], rc(fragment[-50:])
        pairs.append(((left, "I" * len(left)),
                      (right, "I" * len(right))))
    return pairs


def write_fastq(path, records, mate):
    with gzip.open(path, "wt") as stream:
        for index, (seq, qual) in enumerate(records):
            stream.write(f"@r{index}/{mate}\n{seq}\n+\n{qual}\n")


def make_case(root, truth):
    pairs = read_pairs(truth)
    (root / "reads").mkdir(parents=True)
    (root / "hidden-truth").mkdir()
    write_fastq(root / "reads/R1.fastq.gz", [a for a, _ in pairs], 1)
    write_fastq(root / "reads/R2.fastq.gz", [b for _, b in pairs], 2)
    with (root / "hidden-truth/haplotypes.fasta").open("w") as stream:
        for index, seq in enumerate(truth):
            stream.write(f">truth-{index}\n{seq}\n")
    return root


def rows_for(truth=(TRUTH,)):
    reads = read_pairs(truth)
    return {name: calibration.measure(seqs, reads, CFG)
            for name, seqs in calibration.controls(truth).items()}


class MeasureTests(unittest.TestCase):
    def test_measure_reports_aggregate_families_only(self):
        rows = calibration.measure([TRUTH], read_pairs([TRUTH]), CFG)
        self.assertEqual(set(rows), {"exact", "abundance"})
        self.assertEqual(set(rows["exact"]),
                         {"status", "pairs", "mean_pair_nll"})
        self.assertEqual(set(rows["abundance"]), {
            "status", "pairs", "components", "fitted_mean_pair_nll",
            "cross_fitted_mean_pair_nll", "uniform_mean_pair_nll"})
        text = json.dumps(rows, sort_keys=True)
        self.assertNotIn(TRUTH, text)
        self.assertNotIn(TRUTH[:50], text)

    def test_no_reads_is_missing_not_zero(self):
        rows = calibration.measure([TRUTH], [], CFG)
        self.assertEqual(rows["exact"]["status"], "no_reads")
        self.assertIsNone(rows["exact"]["mean_pair_nll"])
        self.assertEqual(rows["abundance"]["pairs"], 0)
        self.assertIsNone(rows["abundance"]["fitted_mean_pair_nll"])
        self.assertIsNone(rows["abundance"]["uniform_mean_pair_nll"])
        self.assertIsNone(rows["abundance"]["cross_fitted_mean_pair_nll"])

    def test_empty_assembly_with_reads_is_the_pure_noise_model(self):
        rows = calibration.measure([], read_pairs([TRUTH]), CFG)
        self.assertEqual(rows["exact"]["status"], "measured")
        self.assertGreater(rows["exact"]["mean_pair_nll"], 0)
        self.assertEqual(rows["abundance"]["components"], 0)
        # With no components the fitted value is the same pure-noise model,
        # and the publication adapter maps the undefined uniform value to it.
        self.assertAlmostEqual(
            rows["exact"]["mean_pair_nll"],
            rows["abundance"]["fitted_mean_pair_nll"], places=12)
        self.assertAlmostEqual(
            rows["exact"]["mean_pair_nll"],
            rows["abundance"]["uniform_mean_pair_nll"], places=12)

    def test_controls_include_the_extra_random_contig(self):
        names = set(calibration.controls([TRUTH]))
        self.assertIn("extra_random_contig", names)
        self.assertIn("truth", names)
        self.assertEqual(
            calibration.controls([TRUTH])["extra_random_contig"][:-1],
            [TRUTH])


class InvariantTests(unittest.TestCase):
    def test_truth_derived_invariants_hold(self):
        checks = calibration._invariants(rows_for())
        for name, value in checks.items():
            self.assertIs(value, True, name)

    def test_reverse_complement_and_duplicate_are_exact(self):
        rows = rows_for()
        for control in ("reverse_complement", "duplicate_rc"):
            self.assertEqual(rows[control]["exact"], rows["truth"]["exact"],
                             control)
            self.assertEqual(rows[control]["abundance"],
                             rows["truth"]["abundance"], control)

    def test_corrupted_value_is_flagged(self):
        rows = rows_for()
        rows["reverse_complement"]["exact"]["mean_pair_nll"] = 0.0
        self.assertIs(
            calibration._invariants(rows)["reverse_complement_exact"], False)

    def test_corrupted_component_count_is_flagged(self):
        rows = rows_for()
        rows["duplicate_rc"]["abundance"]["components"] += 1
        self.assertIs(calibration._invariants(rows)["duplicate_rc_exact"],
                      False)

    def test_extra_contig_that_explains_the_reads_improves_uniform(self):
        # The extra-contig relation is an observation, not a guarantee: when
        # the reads actually came from the extra contig, spreading uniform
        # weight over it improves the uniform value while every guaranteed
        # invariant still holds.
        controls = calibration.controls([TRUTH])
        extra = controls["extra_random_contig"][-1]
        reads = read_pairs([extra], count=10)
        rows = {name: calibration.measure(seqs, reads, CFG)
                for name, seqs in controls.items()}
        self.assertIs(
            calibration._observed(rows)["extra_contig_uniform_not_better"],
            False)
        for name, value in calibration._invariants(rows).items():
            self.assertIs(value, True, name)

    def test_no_reads_leaves_relations_unavailable(self):
        rows = {name: calibration.measure(seqs, [], CFG)
                for name, seqs in calibration.controls([TRUTH]).items()}
        checks = calibration._invariants(rows)
        self.assertIsNone(checks["reverse_complement_exact"])
        self.assertIsNone(checks["duplicate_rc_exact"])
        observed = calibration._observed(rows)
        self.assertIsNone(observed["extra_contig_uniform_not_better"])
        self.assertIsNone(observed["deletion_exact_not_better"])
        self.assertIsNone(observed["fragmented_held_out_not_better"])


class EndToEndTests(unittest.TestCase):
    def test_calibrate_a_small_case_directory(self):
        truth = [TRUTH, rc(TRUTH)]
        with tempfile.TemporaryDirectory() as tmp:
            case = make_case(Path(tmp) / "case", truth)
            row = calibration.calibration(
                case, replace(CFG, max_pairs=24, max_assembly_bases=10000))
        self.assertEqual(row["case"], "case")
        self.assertEqual(row["sampled_pairs"], 24)
        self.assertEqual(row["original_pairs"], 24)
        self.assertEqual(set(row["controls"]),
                         set(calibration.controls(truth)))
        self.assertIn("one_variant_exact_not_better", row["observed"])
        self.assertEqual(row["config"]["k"], CFG.k)
        text = json.dumps(row, sort_keys=True)
        self.assertNotIn(TRUTH, text)
        self.assertNotIn("reads/", text)

    def test_bounded_fasta_limit_refuses_rather_than_truncates(self):
        with tempfile.TemporaryDirectory() as tmp:
            case = make_case(Path(tmp) / "case", [TRUTH])
            with self.assertRaises(ValueError):
                calibration.calibration(
                    case, replace(CFG, max_assembly_bases=100))


if __name__ == "__main__":
    unittest.main()
