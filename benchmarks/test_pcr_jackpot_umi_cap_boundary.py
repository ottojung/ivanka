"""Decision-rule and declaration tests for the cap-boundary matrix."""
import unittest

from benchmarks.expanded import pcr_jackpot_umi_cap_boundary as boundary


def passing_core():
    decisions = {cap: (True, []) for cap in boundary.CAPS}
    decisions[16] = (False, ["lower-boundary"])
    return decisions


def passing_dense():
    return {panel: {cap: (True, []) for cap in boundary.DENSE_CAPS}
            for panel in boundary.DENSE_PANELS}


class DecisionTests(unittest.TestCase):
    def test_required_hits_is_the_v2_majority_bound(self):
        self.assertEqual(boundary.required_hits([0] * 8), 7)
        self.assertEqual(boundary.required_hits([0] * 16), 14)

    def test_suppressed_uses_mean_and_majority(self):
        self.assertTrue(boundary.suppressed([-120] * 8))
        self.assertFalse(boundary.suppressed([-120] * 6 + [0] * 2))
        self.assertFalse(boundary.suppressed([-90] * 8))
        self.assertFalse(boundary.suppressed([0] * 8))
        mixed = [-200] * 6 + [0] * 2
        self.assertTrue(boundary.suppressed(mixed))
        self.assertFalse(boundary.suppressed(mixed, strict=True))

    def test_dense_survives_boundary(self):
        self.assertTrue(boundary.dense_survives([-50] * 8))
        self.assertFalse(boundary.dense_survives([-400] * 8))

    def test_independent_improved_requires_no_negative_case(self):
        self.assertTrue(boundary.independent_improved([50] * 8))
        self.assertFalse(boundary.independent_improved([50] * 7 + [-1]))
        self.assertFalse(boundary.independent_improved([50] * 6 + [0] * 2))
        self.assertFalse(boundary.independent_improved([0] * 8))

    def test_boundary_passes_with_declared_shape(self):
        go, reasons = boundary.decide_boundary(
            True, passing_core(), passing_dense())
        self.assertTrue(go)
        self.assertEqual(reasons, [])

    def test_boundary_names_each_failure(self):
        core = passing_core()
        core[96] = (False, ["jackpot-not-suppressed"])
        core[16] = (True, [])
        dense = passing_dense()
        dense["depth"][128] = (False, ["jackpot-dense-regression"])
        dense["width"][64] = (False, ["independent-not-improved"])
        go, reasons = boundary.decide_boundary(False, core, dense)
        self.assertFalse(go)
        self.assertEqual(reasons, [
            "primary-panel-no-go", "cap-96-not-separating",
            "cap-16-still-separating", "depth-panel-not-surviving-at-128",
            "width-panel-not-surviving-at-64"])

    def test_primary_rule_passes_a_clean_panel(self):
        deltas = {pool: [0] * 16 for pool in
                  ("clonal", "jackpot", "jackpot-dense", "independent-dense",
                   "independent", "coordinate-collision", "umi-collision",
                   "umi-error")}
        deltas["clonal"] = [-150] * 16
        deltas["jackpot"] = [-350] * 16
        deltas["independent-dense"] = [8000] * 16
        go, reasons = boundary.decide_primary(deltas, True, True)
        self.assertTrue(go)
        self.assertEqual(reasons, [])

    def test_primary_rule_names_a_collision_profit(self):
        deltas = {pool: [0] * 16 for pool in
                  ("clonal", "jackpot", "jackpot-dense", "independent-dense",
                   "independent", "coordinate-collision", "umi-collision",
                   "umi-error")}
        deltas["clonal"] = [-150] * 16
        deltas["jackpot"] = [-350] * 16
        deltas["independent-dense"] = [8000] * 16
        deltas["umi-collision"] = [60] * 16
        go, reasons = boundary.decide_primary(deltas, True, True)
        self.assertFalse(go)
        self.assertEqual(reasons, ["umi-collision-profit"])


class DeclarationTests(unittest.TestCase):
    def test_declared_seeds_are_fresh_and_disjoint(self):
        seeds = {pool: set(spec["seeds"])
                 for pool, spec in boundary.POOLS.items()}
        self.assertGreaterEqual(min(min(values) for values in seeds.values()),
                                1072)
        self.assertTrue(seeds["jackpot-depth"].isdisjoint(
            seeds["jackpot-width"]))
        self.assertTrue(seeds["jackpot-depth"].isdisjoint(seeds["jackpot"]))
        self.assertEqual(boundary.SWEEP_SEEDS, boundary.CORE_SEEDS[:8])

    def test_case_names_are_unique_per_declared_case(self):
        names = [boundary.case_name(pool, seed)
                 for pool, spec in boundary.POOLS.items()
                 for seed in spec["seeds"]]
        self.assertEqual(len(names), 160)
        self.assertEqual(len(names), len(set(names)))

    def test_expected_total_follows_the_generator(self):
        self.assertEqual(boundary.expected_total(
            boundary.POOLS["independent-dense"]), 520)
        self.assertEqual(boundary.expected_total(
            boundary.POOLS["jackpot-width"]), 40000)
        self.assertEqual(boundary.expected_total(
            boundary.POOLS["independent-width"]), 1040)

    def test_sweep_pools_cover_every_sweep_seed(self):
        expected = {pool for pool, spec in boundary.POOLS.items()
                    if spec["seeds"] == boundary.CORE_SEEDS}
        self.assertEqual(set(boundary.SWEEP_POOLS), expected)
        self.assertEqual(len(boundary.SWEEP_POOLS), 8)
        for pool in boundary.SWEEP_POOLS:
            self.assertTrue(set(boundary.SWEEP_SEEDS)
                            <= set(boundary.POOLS[pool]["seeds"]))

    def test_caps_cover_both_boundaries(self):
        self.assertLessEqual({16, 64, 96, 128}, set(boundary.CAPS))
        self.assertEqual(boundary.PRIMARY_CAP, 64)


if __name__ == "__main__":
    unittest.main()
