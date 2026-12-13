"""Truth-blind transform and plan tests for the v10 specificity matrix."""
import unittest

from benchmarks.expanded import pcr_jackpot_umi_specificity as specificity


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


if __name__ == "__main__":
    unittest.main()
