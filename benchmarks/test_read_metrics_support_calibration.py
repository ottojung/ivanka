"""Deterministic tests for the support-metric ground-truth calibration."""
from dataclasses import replace
import gzip
import json
from pathlib import Path
import random
import tempfile
import unittest

from benchmarks import read_metrics_support_calibration as calibration
from benchmarks.read_metrics_oracle import Config, rc

CFG = replace(Config(), max_pairs=100)

TRUTH = ("CACCGGGAAAGCCACTTCCCCTTTGTCGGGAAACAACGAATTACATCAGTGTCAAGCGACGATGCC"
         "TATATCGCACCATCAGGGTTAACCGGTTAGGCCATGGCTAACGTACGTAGGCTAACCGTTA"
         "GGCTAGCTAGCTAAGGCCTAGGCTAACGTTAGGCATCCGATGCTAAGGTTCGACCTTAGCA"
         "GGATCCGTTACGTAGCTAGGCTAACCGGTTACGATCGTAGCTAGGCTAGCATCGATGCATG"
         "CTAGCTAGCATCGATCGATCGTAGCTAGCTAGGCTAACGTAGCTAGCTAGGCTAACGTAGC")


def read_pairs(truth, count=40, seed=7):
    rng = random.Random(seed)
    pairs = []
    for _ in range(count):
        seq = rng.choice(truth)
        length = rng.randint(100, min(300, len(seq)))
        start = rng.randint(0, len(seq) - length)
        fragment = seq[start:start + length]
        left, right = fragment[:50], rc(fragment[-50:])
        pairs.append(((left, "I" * len(left)), (right, "I" * len(right))))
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


class ControlsTests(unittest.TestCase):
    def test_controls_are_truth_derived(self):
        controls = calibration.controls([TRUTH])
        self.assertEqual(set(controls), {
            "truth", "reverse_complement", "duplicate_rc", "fragmented",
            "deletion_10pct", "substitution_1pct"})
        self.assertEqual(controls["truth"], [TRUTH])
        self.assertEqual(controls["reverse_complement"], [rc(TRUTH)])
        self.assertEqual(controls["duplicate_rc"], [TRUTH, rc(TRUTH)])
        first, second = controls["fragmented"]
        self.assertGreaterEqual(len(first), len(TRUTH) // 2)
        self.assertGreaterEqual(len(second), len(TRUTH) // 2)
        self.assertEqual(len(controls["substitution_1pct"][0]), len(TRUTH))
        self.assertLess(len(controls["deletion_10pct"][0]), len(TRUTH))

    def test_two_variants_add_a_one_variant_control(self):
        controls = calibration.controls([TRUTH, rc(TRUTH)])
        self.assertEqual(controls["one_variant"], [TRUTH])

    def test_short_sequence_fragments_do_not_crash(self):
        controls = calibration.controls(["ACGTACGTAC"])
        self.assertTrue(all(controls["fragmented"]))

    def test_empty_sequence_controls_do_not_crash(self):
        controls = calibration.controls([""])
        self.assertEqual(controls["substitution_1pct"], [""])
        self.assertEqual(controls["fragmented"], [""])


class MeasureTests(unittest.TestCase):
    def test_measure_reports_aggregate_families_only(self):
        rows = calibration.measure([TRUTH], read_pairs([TRUTH]), CFG)
        self.assertEqual(set(rows), {"kmer", "continuity", "paired_v2", "paired_v3"})
        text = json.dumps(rows, sort_keys=True)
        self.assertNotIn(TRUTH, text)
        self.assertNotIn(TRUTH[:50], text)
        for name, row in rows.items():
            self.assertEqual(row["status"], "measured", name)
            self.assertEqual(set(row), {"status", "values", "counts"})
            self.assertEqual(set(row["counts"]),
                             set(calibration.COUNT_KEYS[name]))

    def test_paired_v3_keeps_the_v2_refinement(self):
        rows = calibration.measure([TRUTH], read_pairs([TRUTH]), CFG)
        refinement = calibration._paired_refinement(
            rows["paired_v2"], rows["paired_v3"])
        self.assertTrue(all(value is True for value in refinement.values()),
                        {k: v for k, v in refinement.items() if v is not True})


class InvariantTests(unittest.TestCase):
    def rows(self, truth=(TRUTH,)):
        return {name: calibration.measure(seqs, read_pairs(truth), CFG)
                for name, seqs in calibration.controls(truth).items()}

    def test_truth_derived_invariants_hold(self):
        checks = calibration._invariants(self.rows())
        for name, value in checks.items():
            if isinstance(value, dict):
                self.assertTrue(all(v is True for v in value.values()),
                                (name, {k: v for k, v in value.items()
                                        if v is not True}))
            else:
                self.assertIs(value, True, name)

    def test_duplicate_and_reverse_complement_are_exact(self):
        rows = self.rows()
        for control in ("duplicate_rc", "reverse_complement"):
            for family, _ in calibration.FAMILIES:
                self.assertEqual(rows[control][family]["values"],
                                 rows["truth"][family]["values"],
                                 (control, family))

    def test_corrupted_reverse_complement_is_flagged(self):
        rows = self.rows()
        rows["reverse_complement"]["kmer"]["values"] = {
            **rows["reverse_complement"]["kmer"]["values"],
            "molecule_kmer_recall": 0.0}
        checks = calibration._invariants(rows)
        self.assertIs(checks["reverse_complement_exact"], False)

    def test_corrupted_paired_counts_are_flagged(self):
        rows = self.rows()
        counts = rows["truth"]["paired_v3"]["counts"]
        rows["truth"]["paired_v3"]["counts"] = {
            **counts, "placed_pairs": counts["placed_pairs"] + 1}
        checks = calibration._invariants(rows)
        self.assertIs(checks["truth_paired_refinement"]["placed_equal"], False)

    def test_corrupted_status_and_counts_are_flagged(self):
        rows = self.rows()
        rows["reverse_complement"]["kmer"]["status"] = "no_reads"
        self.assertIs(calibration._invariants(rows)["reverse_complement_exact"],
                      False)
        rows = self.rows()
        counts = rows["duplicate_rc"]["continuity"]["counts"]
        rows["duplicate_rc"]["continuity"]["counts"] = {
            **counts, "runs": counts["runs"] + 1}
        self.assertIs(calibration._invariants(rows)["duplicate_rc_exact"], False)

    def test_no_reads_leaves_unavailable_values_not_zero(self):
        rows = calibration.measure([TRUTH], [], CFG)
        self.assertIsNone(rows["kmer"]["values"]["molecule_kmer_recall"])
        self.assertIsNone(rows["paired_v3"]["values"]["joint_placement_fraction"])
        self.assertEqual(rows["paired_v3"]["counts"]["pairs"], 0)
        checks = calibration._invariants(
            {name: rows for name in calibration.controls([TRUTH])})
        self.assertIsNone(checks["deletion_recall_not_higher"])
        self.assertIsNone(checks["fragmented_paired_not_higher"])
        self.assertIsNone(checks["deletion_paired_not_higher"])
        self.assertIsNone(checks["substitution_paired_not_higher"])
        self.assertIsNone(checks["reverse_complement_exact"])
        self.assertIsNone(checks["duplicate_rc_exact"])
        self.assertIsNone(checks["fragmented_kmer_exact"])
        self.assertIsNone(checks["truth_paired_refinement"]["joint_equal"])
        self.assertIsNone(checks["truth_paired_refinement"]["unique_not_lower"])


class EndToEndTests(unittest.TestCase):
    def test_calibrate_a_small_case_directory(self):
        truth = [TRUTH, rc(TRUTH)]
        with tempfile.TemporaryDirectory() as tmp:
            case = make_case(Path(tmp) / "case", truth)
            row = calibration.calibrate(
                case, replace(CFG, max_pairs=100, max_assembly_bases=10000))
        self.assertEqual(row["case"], "case")
        self.assertEqual(row["sampled_pairs"], 40)
        self.assertEqual(row["original_pairs"], 40)
        self.assertEqual(set(row["controls"]), set(calibration.controls(truth)))
        self.assertIn("one_variant_paired_not_higher", row["checks"])
        text = json.dumps(row, sort_keys=True)
        self.assertNotIn(TRUTH, text)
        self.assertNotIn("reads/", text)

    def test_bounded_fasta_limit_refuses_rather_than_truncates(self):
        with tempfile.TemporaryDirectory() as tmp:
            case = make_case(Path(tmp) / "case", [TRUTH])
            with self.assertRaises(ValueError):
                calibration.calibrate(
                    case, replace(CFG, max_assembly_bases=100))


if __name__ == "__main__":
    unittest.main()
