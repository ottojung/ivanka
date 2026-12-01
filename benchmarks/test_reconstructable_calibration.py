import unittest
from benchmarks.expanded.reconstructable_calibration import addition_counts

class TestCalibration(unittest.TestCase):
    def test_depth_and_mixture(self):
        genomes = ["A"*9000, "C"*9600, "G"*600]
        fractions = [.65,.30,.05]
        counts = addition_counts(genomes, fractions, 180)
        for g, c in zip(genomes[:2], counts[:2]):
            self.assertGreaterEqual(300*c/len(g),179.9)
        for c,f in zip(counts,fractions):
            self.assertLess(abs(c/sum(counts)-f),1/sum(counts))
    def test_single(self):
        self.assertEqual(addition_counts(["A"*9000],[1],180),[5400])
