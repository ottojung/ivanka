import unittest
from benchmarks.expanded.reconstructable_calibration import addition_counts, neutral_records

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

    def test_neutral_paired_records(self):
        fragments = [("A","I","T","I")]*6 + [("C","I","G","I")]*6
        a,b = neutral_records(list(fragments),"case")
        self.assertEqual((a,b),neutral_records(list(fragments),"case"))
        self.assertNotEqual([x.splitlines()[1] for x in a],["A"]*6+["C"]*6)
        for i,(x,y) in enumerate(zip(a,b)):
            self.assertEqual(x.split()[0],f"@synthetic:calibration-v2:case:{i:08d}")
            self.assertEqual(y.split()[0],x.split()[0])
            self.assertIn((x.splitlines()[1],y.splitlines()[1]),[("A","T"),("C","G")])
