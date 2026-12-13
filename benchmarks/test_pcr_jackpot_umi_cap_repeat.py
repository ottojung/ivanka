"""Decision-rule and structural-classification tests for the repeat matrix."""
import tempfile
import unittest
from pathlib import Path

from benchmarks.expanded import pcr_jackpot_umi_cap_repeat as repeat


def write_fasta(directory, name, sequences):
    path = Path(directory) / name
    path.write_text("".join(f">c{i} len={len(s)}\n{s}\n"
                            for i, s in enumerate(sequences)))
    return path


def go_row(seed, delta, *, orientation=False, exchange=False):
    return {"seed": seed, "diff": orientation or exchange,
            "orientation_equal": orientation, "exchange": exchange,
            "kmer_equal": True, "delta64": delta, "cap_ladder": True,
            "caps_identical": True, "cap_deltas_identical": True}


class StructuralTests(unittest.TestCase):
    def test_canonical_kmers_is_orientation_invariant(self):
        sequence = "ACGT" * 20
        self.assertEqual(repeat.canonical_kmers(sequence),
                         repeat.canonical_kmers(
                             repeat.reverse_complement(sequence)))

    def test_classify_identical_and_reverse_complement(self):
        sequence = "ACGTTGCA" * 10
        with tempfile.TemporaryDirectory() as directory:
            off = write_fasta(directory, "off.fasta", [sequence])
            same = write_fasta(directory, "same.fasta", [sequence])
            flipped = write_fasta(
                directory, "flip.fasta",
                [repeat.reverse_complement(sequence)])
            self.assertFalse(repeat.classify(off, same)["diff"])
            relation = repeat.classify(off, flipped)
            self.assertTrue(relation["diff"])
            self.assertTrue(relation["orientation_equal"])
            self.assertFalse(relation["exchange"])

    def test_classify_repeat_exchange_keeps_the_kmer_set(self):
        unit = "ACGT" * 10
        other = "TGCA" * 10
        with tempfile.TemporaryDirectory() as directory:
            off = write_fasta(directory, "off.fasta", [unit + other + unit])
            on = write_fasta(directory, "on.fasta", [other + unit + other])
            relation = repeat.classify(off, on)
            self.assertTrue(relation["diff"])
            self.assertFalse(relation["orientation_equal"])
            self.assertTrue(relation["kmer_equal"])
            self.assertTrue(relation["exchange"])
            self.assertEqual(relation["lost_kmers"], 0)


class DecisionTests(unittest.TestCase):
    def test_go_requires_every_declared_condition(self):
        rows = [go_row(seed, 0.0, orientation=True) for seed in range(6)]
        rows.append(go_row(20, -1798.47, exchange=True))
        go, reasons = repeat.decide(rows, True, True, True)
        self.assertTrue(go)
        self.assertEqual(reasons, [])

    def test_each_failure_is_named(self):
        rows = [go_row(seed, 0.0, orientation=True) for seed in range(4)]
        rows.append(go_row(20, -1798.47, exchange=True))
        rows[0]["caps_identical"] = False
        rows[1]["cap_deltas_identical"] = False
        rows[2]["kmer_equal"] = False
        rows[3]["delta64"] = -1.0
        go, reasons = repeat.decide(rows, True, True, True)
        self.assertFalse(go)
        self.assertIn("cap-dependent-output", reasons)
        self.assertIn("cap-dependent-delta", reasons)
        self.assertIn("graph-content-changed", reasons)
        self.assertIn("orientation-not-neutral", reasons)
        self.assertIn("path-variation-not-reproduced", reasons)

    def test_exchange_must_explain_the_regression(self):
        rows = [go_row(seed, 0.0, orientation=True) for seed in range(6)]
        rows.append(go_row(20, -50.0, exchange=True))
        go, reasons = repeat.decide(rows, True, True, True)
        self.assertFalse(go)
        self.assertIn("no-exchange-regression", reasons)
        rows.append(go_row(21, -200.0, orientation=True))
        go, reasons = repeat.decide(rows, True, True, True)
        self.assertFalse(go)
        self.assertIn("unexplained-regression", reasons)

    def test_integrity_failures_are_named(self):
        rows = [go_row(seed, 0.0, orientation=True) for seed in range(6)]
        rows.append(go_row(20, -1798.47, exchange=True))
        go, reasons = repeat.decide(rows, False, False, False)
        self.assertFalse(go)
        self.assertIn("identity-byte-identity-failed", reasons)
        self.assertIn("nonzero-arm-exit", reasons)
        self.assertIn("seal-incomplete", reasons)


class DeclarationTests(unittest.TestCase):
    def test_fresh_seeds_are_disjoint_from_earlier_panels(self):
        self.assertEqual(len(repeat.DENSE_SEEDS), 48)
        self.assertGreater(min(repeat.DENSE_SEEDS), 1103)
        self.assertTrue(set(repeat.CONTROL_SEEDS) <= set(repeat.DENSE_SEEDS))

    def test_gate_constants_are_unchanged(self):
        self.assertEqual(repeat.PRIMARY_CAP, 64)
        self.assertEqual(repeat.DENSE_MOLECULES, 520)
        self.assertEqual(repeat.DENSE_PAIRS, 20000)
        self.assertEqual(repeat.MIN_DIFFERING, 6)
        self.assertEqual(repeat.REGRESSION_MARGIN, -100.0)


if __name__ == "__main__":
    unittest.main()
