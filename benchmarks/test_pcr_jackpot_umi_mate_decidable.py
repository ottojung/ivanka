"""Trace-parsing and decision tests for the mate-decidability mechanism run."""
import unittest

from benchmarks.expanded import pcr_jackpot_umi_mate_decidable as mate


def summary(**overrides):
    base = {"a1_identity": True, "a2_regression": True,
            "a3_cap_not_binding": True, "a4_path_exchange": True,
            "a5_mate_decidability": False,
            "a6_extension_attribution": True, "a7_controls": True}
    base.update(overrides)
    return base


class ParseTests(unittest.TestCase):
    def test_insert_decidability_counts(self):
        lines = ["INSERTTRACE first=150 second=150 decided=1 insert=270",
                 "INSERTTRACE first=150 second=150 decided=0 insert=0",
                 "unrelated"]
        self.assertEqual(mate.parse_insert(lines),
                         {"calls": 2, "decided": 1, "undecided": 1})

    def test_copydist_histogram_and_overflow(self):
        lines = ["COPYDIST entries=4 groups=1:10:2,1:20:65,2:10:3,2:20:1"]
        result = mate.parse_copydist(lines)
        self.assertEqual(result["entries"], 4)
        self.assertEqual(result["max"], 65)
        self.assertEqual(result["over_cap"], 1)
        self.assertEqual(result["hist"], {"1": 1, "2": 1, "3": 1, "65": 1})

    def test_copydist_requires_exactly_one_dump(self):
        self.assertEqual(mate.parse_copydist([])["dumps"], 0)

    def test_copytrace_classifies_solid_rejections(self):
        lines = [
            "COPYTRACE seed k=00 reads=100 entries=2 molecules=1 "
            "coordinates=2 maxcopies=40 groups=1:1:40,1:2:40",
            "COPYTRACE seed k=01 reads=100 entries=2 molecules=2 "
            "coordinates=2 maxcopies=65 groups=1:1:65,2:2:1",
            "COPYTRACE seed k=02 reads=3 entries=2 molecules=2 "
            "coordinates=1 maxcopies=1 groups=1:1:1,2:1:1",
            "COPYTRACE ext step=1 base=A reads=2 entries=1 molecules=1 "
            "coordinates=1 maxcopies=2 groups=1:1:2",
        ]
        result = mate.parse_copytrace(lines)
        self.assertEqual(result["seed_solid"]["total"], 2)
        self.assertEqual(result["seed_solid"]["single"], 1)
        self.assertEqual(result["seed_solid"]["cap"], 1)
        self.assertEqual(result["seed_low"]["total"], 1)
        self.assertEqual(result["ext"]["single"], 1)


class DecisionTests(unittest.TestCase):
    def test_extension_class_is_go(self):
        row = summary()
        self.assertEqual(mate.decided(row), (True, [], "EXT"))

    def test_mate_class_is_go(self):
        row = summary(a5_mate_decidability=True,
                      a6_extension_attribution=False)
        self.assertEqual(mate.decided(row), (True, [], "MATE"))

    def test_cap_class_short_circuits_to_reported_artifact(self):
        row = summary(a3_cap_not_binding=False)
        self.assertEqual(mate.decided(row), (True, [], "CAP"))

    def test_cap_failure_still_names_other_failures(self):
        row = summary(a3_cap_not_binding=False, a2_regression=False)
        self.assertEqual(mate.decided(row),
                         (False, ["a2-target-regression-absent"], "CAP"))

    def test_neither_or_both_is_inconclusive(self):
        self.assertEqual(mate.decided(summary(a6_extension_attribution=False)),
                         (False, ["a5-a6-not-mutually-exclusive"],
                          "INCONCLUSIVE"))
        self.assertEqual(mate.decided(summary(a5_mate_decidability=True)),
                         (False, ["a5-a6-not-mutually-exclusive"],
                          "INCONCLUSIVE"))

    def test_declared_seeds_are_fresh_and_disjoint(self):
        self.assertTrue(set(mate.FRESH_SEEDS).isdisjoint({mate.TARGET_SEED}))
        self.assertNotIn(mate.NOUMI_SEED, mate.FRESH_SEEDS)


if __name__ == "__main__":
    unittest.main()
