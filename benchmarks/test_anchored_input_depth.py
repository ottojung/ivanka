"""Tests for the evaluation-only conservative input depth diagnostic."""
import gzip
import random
import tempfile
import unittest
from pathlib import Path

import numpy as np

from benchmarks.expanded import anchored_input_depth as a


class AnchoredDepthTest(unittest.TestCase):
    def setUp(self):
        rng = random.Random(8)
        self.truth = bytes(rng.choice(b"ACGT") for _ in range(180))
        self.seq = self.truth[20:110]
        self.q = b"I" * len(self.seq)

    def test_reverse_coordinate_and_quality(self):
        rev = self.seq.translate(a.RC)[::-1]
        quality = bytearray(self.q)
        quality[10] = 33
        total, placed, assigned, depth = a.count_reads(
            [self.truth], [(self.seq, bytes(quality)), (rev, self.q)], k=15)
        self.assertEqual((total, placed, assigned), (2, 2, [2]))
        expected = np.zeros(180, dtype=np.int64)
        expected[20:110] = 2
        expected[30] = 1
        np.testing.assert_array_equal(depth[0], expected)

    def test_duplicate_truth_is_ambiguous(self):
        total, placed, assigned, depth = a.count_reads(
            [self.truth, self.truth], [(self.seq, self.q)], k=15)
        self.assertEqual((total, placed, assigned), (1, 0, [0, 0]))
        self.assertEqual(sum(int(d.sum()) for d in depth), 0)

    def test_mismatch_not_counted(self):
        seq = bytearray(self.seq)
        seq[7] = next(b for b in b"ACGT" if b != seq[7])
        _, placed, _, depth = a.count_reads([self.truth], [(bytes(seq), self.q)], k=15)
        self.assertEqual(placed, 1)
        self.assertEqual(int(depth[0].sum()), len(seq) - 1)
        self.assertEqual(depth[0][27], 0)

    def test_disagreeing_anchors_refused(self):
        index, oriented = a.index_truths([self.truth], k=15)
        seq = self.truth[10:40] + self.truth[80:110]
        self.assertIsNone(a.placement(seq, index, oriented, k=15))

    def test_bad_mate_order_refused(self):
        with tempfile.TemporaryDirectory() as path:
            folder = Path(path)
            (folder / "reads").mkdir()
            for name, read_id in zip(a.MATES, (b"first", b"second"), strict=True):
                with gzip.open(folder / name, "wb") as f:
                    f.write(b"@" + read_id + b"\nACGT\n+\nIIII\n")
            with self.assertRaisesRegex(ValueError, "mates"):
                list(a.paired_ends(folder))

    def test_low_quality_is_not_depth(self):
        _, placed, _, depth = a.count_reads(
            [self.truth], [(self.seq, b"!" * len(self.seq))], k=15)
        self.assertEqual(placed, 1)
        self.assertEqual(int(depth[0].sum()), 0)


if __name__ == "__main__":
    unittest.main()
