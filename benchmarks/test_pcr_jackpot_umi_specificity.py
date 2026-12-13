"""Truth-blind transform and plan tests for the v10 specificity matrix."""
import unittest

from benchmarks.expanded import pcr_jackpot_umi_specificity as specificity
from benchmarks.expanded import pcr_jackpot_umi_specificity_analysis as analysis


class TransformTests(unittest.TestCase):
    def test_split_labels_are_unique_and_avoid_every_original(self):
        originals = {"ACGTACGTACGT", "TGCATGCATGCA"}
        label = specificity.split_labels(originals)
        produced = [label(index, "ignored") for index in range(2000)]
        self.assertEqual(len(set(produced)), len(produced))
        self.assertFalse(set(produced) & originals)

    def test_split_top_changes_only_the_top_molecule(self):
        counts = {"AAAA": 8, "CCCC": 3}
        label = specificity.split_top_labels(counts, "AAAA")
        self.assertEqual(label(0, "CCCC"), "CCCC")
        first = [label(index, "AAAA") for index in range(8)]
        self.assertEqual(set(first), {"ACGTACGTACGT", "TGCATGCATGCA"})
        self.assertEqual(first.count("ACGTACGTACGT"), 4)

    def test_merge_puts_every_pair_in_one_molecule(self):
        label = specificity.merge_labels("AAAA")
        self.assertEqual({label(index, umi) for index, umi in
                          ((0, "AAAA"), (1, "CCCC"), (2, "GGGG"))}, {"AAAA"})

    def test_plan_has_79_unique_arms_and_the_declared_composition(self):
        plan = specificity.plan_arms()
        self.assertEqual(len(plan), 79)
        self.assertEqual(len(set(plan)), 79)
        self.assertEqual(sum(arm[0] == "off" for arm in plan), 18)
        self.assertEqual(sum(arm[1] == "NOUMI" for arm in plan), 2)
        self.assertEqual(sum(arm[1] == "MERGE" for arm in plan), 15)


class DecisionTests(unittest.TestCase):
    def passing(self):
        identity = {"valid": True, "i1": True, "i2": True}
        pos = {16: 0.0, 32: 0.0, 64: 0.0, 128: 0.0}
        dense = {}
        for seed in specificity.DENSE_SEEDS:
            dense.update({("EXACT", seed, 16): -10000.0,
                          ("EXACT", seed, 64): 0.0,
                          ("EXACT", seed, 128): 0.0,
                          ("SPLIT", seed, 16): -20.0,
                          ("SPLIT", seed, 32): -10.0,
                          ("SPLIT", seed, 64): -10.0,
                          ("SPLIT", seed, 128): -10.0,
                          ("SPLIT-TOP", seed, 16): -500.0,
                          ("SPLIT-TOP", seed, 32): -10.0})
        sparse = {(name, seed, cap): (-10000.0 if name == "EXACT" else -10.0)
                  for name in specificity.SPARSE_TRANSFORMS
                  for seed in specificity.SPARSE_SEEDS
                  for cap in specificity.SPARSE_CAPS}
        return identity, pos, dense, sparse

    def test_passing_matrix_is_go(self):
        go, reasons, _ = analysis.decide(*self.passing())
        self.assertTrue(go)
        self.assertEqual(reasons, [])

    def test_zero_margin_names_cap_not_molecule_specific(self):
        identity, pos, dense, sparse = self.passing()
        dense[("SPLIT", specificity.DENSE_SEEDS[0], 16)] = -10000.0
        go, reasons, _ = analysis.decide(identity, pos, dense, sparse)
        self.assertFalse(go)
        self.assertIn("cap-not-molecule-specific", reasons)

    def test_sparse_split_suppression_names_sparse_failure(self):
        identity, pos, dense, sparse = self.passing()
        sparse[("SPLIT", specificity.SPARSE_SEEDS[0], 128)] = -500.0
        go, reasons, _ = analysis.decide(identity, pos, dense, sparse)
        self.assertFalse(go)
        self.assertIn("sparse-discrimination-failed", reasons)


if __name__ == "__main__":
    unittest.main()
