"""Data-independent controls for the uncovered-gap soft-clip split."""
import tempfile
import unittest
from pathlib import Path

from assembler_bench.sam_metrics import summarize_sam
from produce_exact_coverage import generate, split_uncovered


class SoftClipSpansTest(unittest.TestCase):
    def sam(self, records):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.sam"
            path.write_text("".join(records))
            return summarize_sam(path, clip_spans=True)

    def test_terminal_clips_merge_and_nonprimary_do_not_count(self):
        result = self.sam([
            "@SQ\tSN:c0\tLN:20\n",
            "a\t0\tc0\t3\t60\t2S4M\t*\t0\t0\tAACCGG\tIIIIII\n",
            "b\t0\tc0\t5\t60\t4M2S\t*\t0\t0\tAACCGG\tIIIIII\n",
            "c\t0\tc0\t6\t60\t4M2S\t*\t0\t0\tAACCGG\tIIIIII\n",
            "d\t0\tc1\t1\t60\t6M\t*\t0\t0\tAACCGG\tIIIIII\n",
            "e\t0\tc1\t2\t60\t2H6M3H\t*\t0\t0\tAACCGG\tIIIIII\n",
            "f\t256\tc0\t1\t0\t2S4M\t*\t0\t0\tAACCGG\tIIIIII\n",
            "g\t2048\tc0\t1\t0\t4M2S\t*\t0\t0\tAACCGG\tIIIIII\n",
            "h\t4\t*\t0\t0\t*\t*\t0\t0\tAACCGG\tIIIIII\n",
        ])
        # a clips [0, 2); b clips [8, 10); c clips [9, 11) -> merged [8, 11).
        # c1 is present with no clips, while secondary, supplementary,
        # unmapped and hard-clipped records contribute nothing.
        self.assertEqual(result["reference_soft_clip_spans"],
                         {"c0": {"length": 20, "spans": [[0, 2], [8, 11]]},
                          "c1": {"length": None, "spans": []}})

    def test_spans_are_opt_in(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.sam"
            path.write_text("a\t0\tc0\t3\t60\t2S4M\t*\t0\t0\tAACCGG\tIIIIII\n")
            self.assertNotIn("reference_soft_clip_spans",
                             summarize_sam(path))


class UncoveredSplitTest(unittest.TestCase):
    def test_split_sums_to_zero_count_and_fully_clipped_gap_is_interior_zero(self):
        depths = [0, 0, 0, 5, 5, 5, 5, 5, 0, 0]
        result = split_uncovered(depths, [[0, 2], [8, 10]])
        self.assertEqual(result, {"soft_clipped_zero_count": 4,
                                  "interior_zero_count": 1})
        self.assertEqual(sum(result.values()), sum(d == 0 for d in depths))
        self.assertEqual(split_uncovered([0] * 10, [[0, 10]]),
                         {"soft_clipped_zero_count": 10,
                          "interior_zero_count": 0})

    def test_edge_overhang_is_clamped_and_inverted_span_rejected(self):
        # A right clip at the last contig base legitimately overhangs.
        self.assertEqual(split_uncovered([0, 0, 5], [[0, 2], [2, 9]]),
                         {"soft_clipped_zero_count": 2,
                          "interior_zero_count": 0})
        with self.assertRaisesRegex(ValueError, "reference span"):
            split_uncovered([0], [[1, 0]])

    def test_generate_defaults_to_null_and_uses_matching_spans(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            conseq = root / "conseq.csv"
            conseq.write_text(
                "seed,consensus-percent-cutoff,sequence\nc0,MAX,ACGTACGTAC\n")
            fastq = root / "reads.fastq"
            fastq.write_text("")

            def calculate(*args, **kwargs):
                return ({"longest_MAX": [0, 0, 1, 1, 1, 1, 1, 1, 0, 0]},
                        {"longest_MAX": [0, 0, 0, 1, 1, 1, 1, 1, 0, 0]},
                        None)

            common = (fastq, fastq, conseq)
            self.assertEqual(
                (generate(*common, root / "a.csv", calculate=calculate)
                 ["soft_clipped_zero_count"],
                 generate(*common, root / "b.csv", calculate=calculate)
                 ["interior_zero_count"]), (None, None))
            result = generate(
                *common, root / "c.csv", calculate=calculate,
                soft_clip_spans={"c0": {"length": 10,
                                       "spans": [[0, 2], [8, 10]]}})
            self.assertEqual((result["soft_clipped_zero_count"],
                              result["interior_zero_count"]), (4, 0))
            for name, clipped in (
                    ("other", {"length": 10, "spans": [[0, 2]]}),
                    ("c0", {"length": 9, "spans": [[0, 2]]})):
                other = generate(*common, root / (name + "x.csv"),
                                 calculate=calculate,
                                 soft_clip_spans={name: clipped})
                self.assertIsNone(other["soft_clipped_zero_count"])
                self.assertIsNone(other["interior_zero_count"])


if __name__ == "__main__":
    unittest.main()
