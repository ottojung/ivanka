"""Tests for the UMI native experiment decision rule and post hoc scoring."""
import json
from pathlib import Path
import tempfile
import unittest

from benchmarks.expanded import pcr_jackpot_umi_molecule as native


def passing_deltas():
    return {
        "jackpot": [0.0] * 16,
        "clonal": [0.0] * 16,
        "independent": [100.0] * 16,
        "coordinate-collision": [0.0] * 16,
        "umi-collision": [0.0] * 16,
        "umi-error": [0.0] * 16,
    }


class DecideTests(unittest.TestCase):
    def test_passing_deltas_are_go(self):
        go, reasons = native.decide(passing_deltas(), True)
        self.assertTrue(go)
        self.assertEqual(reasons, [])

    def test_identity_failure_is_no_go(self):
        go, reasons = native.decide(passing_deltas(), False)
        self.assertFalse(go)
        self.assertIn("identity-byte-identity-failed", reasons)

    def test_independent_regression_is_no_go(self):
        deltas = passing_deltas()
        deltas["independent"] = [100.0] * 15 + [-1.0]
        go, reasons = native.decide(deltas, True)
        self.assertFalse(go)
        self.assertIn("independent-regression", reasons)

    def test_pool_and_pooled_margins_are_no_go(self):
        deltas = passing_deltas()
        deltas["jackpot"] = [-60.0] * 16
        go, reasons = native.decide(deltas, True)
        self.assertFalse(go)
        self.assertIn("jackpot-mean-delta-below-minus-50", reasons)
        self.assertIn("pooled-non-independent-mean-delta-below-minus-10", reasons)


class PartialCaseTests(unittest.TestCase):
    def test_partial_case_is_regenerated_and_reused(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            case = root / native.case_id("independent", 999)
            (case / "reads").mkdir(parents=True)
            (case / "reads" / "junk").write_text("partial\n")
            made = native.ensure_case(root, "independent", 999)
            self.assertTrue((made / "manifest.json").is_file())
            self.assertFalse((made / "reads" / "junk").exists())
            # A complete case is verified and reused, never regenerated.
            self.assertEqual(native.ensure_case(root, "independent", 999), made)


class ScoreOutputTests(unittest.TestCase):
    def test_single_truth_score_and_union_recovery(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            case = root / "case"
            (case / "hidden-truth").mkdir(parents=True)
            state = 1234567
            alphabet = []
            for _ in range(300):
                state ^= (state << 13) & 0xFFFFFFFF
                state ^= state >> 17
                state ^= (state << 5) & 0xFFFFFFFF
                alphabet.append("ACGT"[state % 4])
            truth = "".join(alphabet)
            (case / "hidden-truth" / "haplotypes.fasta").write_text(
                f">haplotype_1\n{truth}\n")
            (case / "manifest.json").write_text(json.dumps({
                "nominal_fractions": [1.0],
                "hidden_truth_file": "hidden-truth/haplotypes.fasta",
            }) + "\n")
            output = root / "out.fasta"
            output.write_text(f">c1\n{truth[:100]}\n")
            scored = native.score_output(case, output)
            self.assertEqual(scored["contig_count"], 1)
            self.assertAlmostEqual(scored["score"], 10000 * 100 / 300, places=6)
            self.assertGreater(scored["truth31_union_recovery"], 0.2)
            self.assertLess(scored["truth31_union_recovery"], 0.3)

    def test_canonical_kmers_ignore_non_acgt_windows(self):
        words = native.canonical_kmers("ACGTACGTACGT", k=4)
        self.assertTrue(words)
        self.assertEqual(native.canonical_kmers("ACGNACGT", k=4), {"ACGT"})


if __name__ == "__main__":
    unittest.main()
