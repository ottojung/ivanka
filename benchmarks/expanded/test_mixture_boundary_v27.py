"""Focused tests for the v27 boundary-referent aggregation and decision."""
import unittest

from .mixture_boundary_v27 import BOUNDARY, REGIONS, SEEDS, decide, fractions

PASS = {"V": True}
FAIL = {"V": False}


def row(abundance, pair_abundance):
    return {"abundance": abundance, "pair_abundance": pair_abundance}


class Fractions(unittest.TestCase):
    def test_empty_is_zero(self):
        self.assertEqual(fractions([]), (0.0, 0.0))

    def test_boundary_is_inclusive_for_both_currencies(self):
        self.assertEqual(fractions([row(BOUNDARY, BOUNDARY)]), (1.0, 1.0))

    def test_below_boundary_counts_neither(self):
        self.assertEqual(fractions([row(0.1499, 0.1499)]), (0.0, 0.0))


class Decide(unittest.TestCase):
    def test_invalid_wins(self):
        verdict, _ = decide(FAIL, [row(1, 0)] * 4, [row(0, 0)])
        self.assertEqual(verdict, "INVALID")

    def test_needs_three_independent_free_probes(self):
        verdict, _ = decide(PASS, [row(1, 0)] * 2, [row(0, 0)])
        self.assertEqual(verdict, "INCONCLUSIVE-NO-INDEPENDENT")

    def test_molecule_semantics(self):
        f = [row(1, 0)] * 4
        z = [row(0, 0)]
        self.assertEqual(decide(PASS, f, z)[0], "MOLECULE-SEMANTICS")

    def test_pair_semantics(self):
        f = [row(0, 1)] * 4
        z = [row(1, 0)]
        self.assertEqual(decide(PASS, f, z)[0], "PAIR-SEMANTICS")

    def test_both_separate(self):
        f = [row(1, 1)] * 4
        z = [row(0, 0)]
        self.assertEqual(decide(PASS, f, z)[0], "BOTH-SEPARATE")

    def test_neither_separates(self):
        f = [row(1, 0)] * 4
        z = [row(1, 1)]
        self.assertEqual(decide(PASS, f, z)[0], "NEITHER-SEPARATES")

    def test_mixed_when_only_fractional_gap(self):
        f = [row(1, 0), row(0, 0), row(0, 0), row(0, 0)]
        z = [row(0, 0)]
        self.assertEqual(decide(PASS, f, z)[0], "MIXED")


class Panel(unittest.TestCase):
    def test_declared_panel_shape(self):
        self.assertEqual(len(SEEDS), 12)
        self.assertEqual(sorted(REGIONS), list(SEEDS))
        for start, end in REGIONS.values():
            self.assertGreaterEqual(start, 0)
            self.assertGreaterEqual(end - start, 270)


if __name__ == "__main__":
    unittest.main()
