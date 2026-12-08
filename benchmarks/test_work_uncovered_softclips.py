"""Data-independent controls for the proposed common remapping diagnostic."""
from pathlib import Path
import tempfile
import unittest

from benchmarks.assembler_bench.sam_metrics import summarize_sam
from benchmarks.work_uncovered_softclips import fasta, summarize


class UncoveredSoftclipsTests(unittest.TestCase):
    def test_canonical_fasta(self):
        self.assertEqual(fasta(["tCgA", "TCGA", "ACGTN", "NACGT", "acgtr"]),
                         fasta(["NACGT", "TCGA"]))
        self.assertEqual(fasta(["", ""]), b"")

    def sam(self, records):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.sam"
            path.write_text("".join(records))
            return summarize_sam(path)

    def test_primary_clips_and_unmapped(self):
        result = self.sam([
            "a\t0\tc0\t1\t60\t2S4M\t*\t0\t0\tAACCGG\tIIIIII\n",
            "b\t0\tc0\t1\t60\t6M\t*\t0\t0\tAACCGG\tIIIIII\n",
            "c\t4\t*\t0\t0\t*\t*\t0\t0\tAACCGG\tIIIIII\n",
            "d\t4\t*\t0\t0\t*\t*\t0\t0\tAACCGG\tIIIIII\n",
            "a\t256\tc0\t1\t0\t6M\t*\t0\t0\tAACCGG\tIIIIII\n",
            "a\t2048\tc0\t1\t0\t6M\t*\t0\t0\tAACCGG\tIIIIII\n",
        ])
        r = summarize(result, 2)
        self.assertEqual(r["value"], "500/3")
        self.assertEqual(r["counts"]["primary_mapped_fraction"], 0.5)
        self.assertEqual(r["counts"]["read_bases"], 12)
        with self.assertRaisesRegex(ValueError, "original paired read count"):
            summarize(result, 3)

    def test_zero_denominator_is_not_zero_clipping(self):
        result = self.sam(["a\t4\t*\t0\t0\t*\t*\t0\t0\tA\tI\n"] * 2)
        self.assertIsNone(summarize(result, 1)["value"])
        self.assertEqual(summarize(result, 1)["status"], "no_primary_mapped_bases")

    def test_invalid_cigar(self):
        result = self.sam(["a\t0\tc0\t1\t60\t3M2S1M\t*\t0\t0\tAACCGG\tIIIIII\n"])
        with self.assertRaisesRegex(ValueError, "invalid diagnostic SAM"):
            summarize(result, 1)


if __name__ == "__main__":
    unittest.main()
