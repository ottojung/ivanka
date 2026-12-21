"""Tests for the reporting-only uncovered depth attribution.

Every score below is an exact retained value from the authenticated readbacks
(original-seven registry ``08e8a033`` for the ``da795bbd`` generation,
``p2-alpha7-uncovered.json`` ``659787c1`` for alpha.7).  Thresholds are the real
repository rule, imported rather than re-implemented.
"""

import unittest

from benchmarks.expanded.gate_metrics import sample_bounds
from benchmarks.uncovered_depth_attribution import attribute, tie_band

SIX = ["iva", "abyss", "haploflow", "megahit", "spades", "velvet"]


def violation(candidate, rivals):
    return bool(sample_bounds("case", {"score": candidate},
                              {t: {"score": s} for t, s in rivals.items()},
                              multi=False, competitors=set(), ram_rivals={}))


class TestAttribute(unittest.TestCase):
    def test_r006_is_depth_robust(self):
        # all six rivals 191/191, candidate 188/188
        out = attribute(candidate_uncovered=188.0, candidate_covered=188.0,
                        rivals_uncovered={t: 191.0 for t in SIX},
                        rivals_covered={t: 191.0 for t in SIX},
                        is_violation=violation)
        self.assertTrue(out["violation_uncovered"])
        self.assertFalse(out["rival_extension_cause"])
        self.assertTrue(out["depth_robust"])
        self.assertEqual(out["rival_extensions"], {})

    def test_r042_alpha7_is_rival_extension(self):
        # alpha.7 candidate 179/179; rivals megahit and iva 208/102, spades and
        # velvet 179/179, haploflow 204/70.
        rivals_u = {"megahit": 208.0, "iva": 208.0, "spades": 179.0,
                    "velvet": 179.0, "haploflow": 204.0}
        rivals_c = {"megahit": 102.0, "iva": 102.0, "spades": 179.0,
                    "velvet": 179.0, "haploflow": 70.0}
        out = attribute(candidate_uncovered=179.0, candidate_covered=179.0,
                        rivals_uncovered=rivals_u, rivals_covered=rivals_c,
                        is_violation=violation)
        self.assertTrue(out["violation_uncovered"])
        self.assertTrue(out["rival_extension_cause"])
        self.assertFalse(out["depth_robust"])
        self.assertEqual(out["candidate_extension"], 0.0)
        self.assertEqual(out["rival_extensions"]["megahit"], 106.0)

    def test_r042_da795bbd_is_masked_by_candidate_extension(self):
        # da795bbd candidate 208/102: no uncovered violation, but the covered
        # diagnostic violates; the candidate's own extension hides it.
        rivals_u = {"megahit": 208.0, "iva": 208.0, "spades": 179.0,
                    "velvet": 179.0, "haploflow": 204.0}
        rivals_c = {"megahit": 102.0, "iva": 102.0, "spades": 179.0,
                    "velvet": 179.0, "haploflow": 70.0}
        out = attribute(candidate_uncovered=208.0, candidate_covered=102.0,
                        rivals_uncovered=rivals_u, rivals_covered=rivals_c,
                        is_violation=violation)
        self.assertFalse(out["violation_uncovered"])
        self.assertTrue(out["violation_covered"])
        self.assertTrue(out["masked_by_candidate_extension"])
        self.assertEqual(out["candidate_extension"], 106.0)

    def test_r193_is_depth_robust(self):
        rivals_u = {"abyss": 420.0, "iva": 420.0, "megahit": 428.0,
                    "haploflow": 426.0, "velvet": 420.0}
        rivals_c = {"abyss": 420.0, "iva": 420.0, "megahit": 426.0,
                    "haploflow": 424.0, "velvet": 420.0}
        out = attribute(candidate_uncovered=418.0, candidate_covered=418.0,
                        rivals_uncovered=rivals_u, rivals_covered=rivals_c,
                        is_violation=violation)
        self.assertTrue(out["depth_robust"])
        self.assertFalse(out["rival_extension_cause"])


class TestTieBand(unittest.TestCase):
    def test_r193_inside_one_percent(self):
        band = tie_band(418.0, best=428.0, worst=420.0)
        self.assertTrue(band["inside_band"])
        self.assertAlmostEqual(band["binding"], 2.0 / 420.0)

    def test_r024_outside_one_percent(self):
        band = tie_band(185.0, best=220.0, worst=203.0)
        self.assertFalse(band["inside_band"])
        self.assertAlmostEqual(band["binding"], (9 * 220 - 10 * 185) / (9 * 220))

    def test_no_firing_has_no_binding_margin(self):
        band = tie_band(500.0, best=400.0, worst=300.0)
        self.assertIsNone(band["binding"])
        self.assertFalse(band["inside_band"])


if __name__ == "__main__":
    unittest.main()
