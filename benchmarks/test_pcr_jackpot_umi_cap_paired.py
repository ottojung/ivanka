"""Bounded unit tests for the v5 paired dense-panel runner logic.

No assembler arm is run: the tests cover the structural classifier, the
binding decision and the seal verification on synthetic files.
"""
import hashlib
import tempfile
import unittest
from pathlib import Path

from benchmarks.expanded.pcr_jackpot_umi_cap_paired import (
    classify, decide, verify_seal)


def write_fasta(path, sequences):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(f">c{i}\n{sequence}\n"
                            for i, sequence in enumerate(sequences)))


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class ClassifyTest(unittest.TestCase):
    def test_identical(self):
        with tempfile.TemporaryDirectory() as tmp:
            a = Path(tmp) / "a.fasta"
            b = Path(tmp) / "b.fasta"
            write_fasta(a, ["ACGT" * 40])
            write_fasta(b, ["ACGT" * 40])
            relation = classify(a, b)
            self.assertFalse(relation["diff"])
            self.assertTrue(relation["orientation_equal"])
            self.assertTrue(relation["kmer_equal"])
            self.assertFalse(relation["exchange"])

    def test_reverse_complement_is_orientation_equal(self):
        sequence = ("ACGTTGCA" * 20) + "GGTTAACC"
        complement = sequence.translate(str.maketrans("ACGT", "TGCA"))[::-1]
        with tempfile.TemporaryDirectory() as tmp:
            a = Path(tmp) / "a.fasta"
            b = Path(tmp) / "b.fasta"
            write_fasta(a, [sequence])
            write_fasta(b, [complement])
            relation = classify(a, b)
            self.assertTrue(relation["diff"])
            self.assertTrue(relation["orientation_equal"])
            self.assertTrue(relation["kmer_equal"])
            self.assertFalse(relation["exchange"])

    def test_repeat_path_exchange(self):
        # Same circular content linearised at two cuts: the k-mer set is equal
        # but the canonical contig differs.
        a = "A" * 300 + "T" * 50
        b = "A" * 200 + "T" * 50
        with tempfile.TemporaryDirectory() as tmp:
            pa = Path(tmp) / "a.fasta"
            pb = Path(tmp) / "b.fasta"
            write_fasta(pa, [a])
            write_fasta(pb, [b])
            relation = classify(pa, pb)
            self.assertTrue(relation["diff"])
            self.assertFalse(relation["orientation_equal"])
            self.assertTrue(relation["kmer_equal"])
            self.assertTrue(relation["exchange"])
            self.assertEqual(relation["lost_kmers"], 0)


def row(pool, delta, ladder=False, cap_identical=True, no_loss=True):
    return {"pool": pool, "delta64": delta, "cap_ladder": ladder,
            "cap_deltas_identical": cap_identical,
            "exchange_no_loss": no_loss}


def panel(jackpot):
    rows = [row("jackpot-dense", value) for value in jackpot]
    rows += [row("independent-dense", 100.0) for _ in range(24)]
    return rows


class DecideTest(unittest.TestCase):
    def test_go(self):
        go, reasons = decide(panel([0.0] * 24), True, True, True, True)
        self.assertTrue(go)
        self.assertEqual(reasons, [])

    def test_jackpot_regression(self):
        values = [0.0] * 16 + [-300.0] * 8
        go, reasons = decide(panel(values), True, True, True, True)
        self.assertFalse(go)
        self.assertIn("jackpot-dense-regression", reasons)

    def test_independent_not_improved(self):
        rows = [row("jackpot-dense", 0.0) for _ in range(24)]
        rows += [row("independent-dense", 100.0) for _ in range(23)]
        rows += [row("independent-dense", -1.0)]
        go, reasons = decide(rows, True, True, True, True)
        self.assertFalse(go)
        self.assertIn("independent-dense-not-improved", reasons)

    def test_cap_dependence(self):
        rows = panel([0.0] * 24)
        rows[0] = row("jackpot-dense", 0.0, ladder=True, cap_identical=False)
        go, reasons = decide(rows, True, True, True, True)
        self.assertFalse(go)
        self.assertIn("cap-dependence-above-64", reasons)

    def test_exchange_with_evidence_loss(self):
        rows = panel([0.0] * 24)
        rows[0] = row("jackpot-dense", -100.0, no_loss=False)
        go, reasons = decide(rows, True, True, True, True)
        self.assertFalse(go)
        self.assertIn("exchange-with-evidence-loss", reasons)

    def test_integrity_reasons(self):
        go, reasons = decide(panel([0.0] * 24), False, False, False, False)
        self.assertFalse(go)
        for name in ("identity-byte-identity-failed", "nonzero-arm-exit",
                     "missing-output", "seal-mismatch"):
            self.assertIn(name, reasons)

    def test_pooled_mean(self):
        # G6 is implied by G2+G3; it is reported together with a failed G3.
        rows = panel([-50.0] * 24)
        for row_value in rows:
            if row_value["pool"] == "independent-dense":
                row_value["delta64"] = -20.0
        go, reasons = decide(rows, True, True, True, True)
        self.assertFalse(go)
        self.assertIn("independent-dense-not-improved", reasons)
        self.assertIn("pooled-safe-mean-below-minus-10", reasons)


class SealTest(unittest.TestCase):
    def test_seal_roundtrip_and_tamper(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            target = out / "on64" / "case.fasta"
            target.parent.mkdir(parents=True)
            target.write_text(">c0\nACGT\n")
            digest = sha256(target)
            (out / "SEAL.sha256").write_text(f"{digest}  on64/case.fasta\n")
            records = {("on64", "case"): {"rc": 0, "sha256": digest}}
            self.assertTrue(verify_seal(out, records))
            target.write_text(">c0\nACGA\n")
            self.assertFalse(verify_seal(out, records))
            records[("on64", "other")] = {"rc": 0, "sha256": digest}
            target.write_text(">c0\nACGT\n")
            self.assertFalse(verify_seal(out, records))


if __name__ == "__main__":
    unittest.main()
