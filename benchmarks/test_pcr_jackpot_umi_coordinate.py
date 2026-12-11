"""Tests for the distinct-coordinate UMI experiment decision rule and dense panel."""
import json
import tempfile
import unittest
from pathlib import Path

from benchmarks.expanded import pcr_jackpot_umi_coordinate as native
from benchmarks.expanded.synthetic import PCR_JACKPOT_UMI_MODE, generate_case


def passing_deltas():
    return {
        "jackpot": [-200.0] * 16,
        "clonal": [-150.0] * 16,
        "independent": [0.0] * 16,
        "coordinate-collision": [-150.0] * 16,
        "umi-collision": [-100.0] * 16,
        "umi-error": [0.0] * 16,
        "jackpot-dense": [0.0] * 16,
        "independent-dense": [200.0] * 16,
    }


class DecideTests(unittest.TestCase):
    def test_passing_deltas_are_go(self):
        go, reasons = native.decide(passing_deltas(), True, True)
        self.assertTrue(go)
        self.assertEqual(reasons, [])

    def test_identity_or_arm_failure_is_no_go(self):
        go, reasons = native.decide(passing_deltas(), False, False)
        self.assertFalse(go)
        self.assertIn("identity-byte-identity-failed", reasons)
        self.assertIn("nonzero-arm-exit", reasons)

    def test_clonal_and_jackpot_must_be_suppressed(self):
        deltas = passing_deltas()
        deltas["clonal"] = [0.0] * 16
        deltas["jackpot"] = [0.0] * 16
        go, reasons = native.decide(deltas, True, True)
        self.assertFalse(go)
        self.assertIn("clonal-not-suppressed", reasons)
        self.assertIn("jackpot-not-suppressed", reasons)

    def test_dense_positive_must_improve_without_regression(self):
        deltas = passing_deltas()
        deltas["independent-dense"] = [10.0] * 16
        go, reasons = native.decide(deltas, True, True)
        self.assertFalse(go)
        self.assertIn("independent-dense-not-improved", reasons)
        deltas["independent-dense"] = [100.0] * 15 + [-1.0]
        go, reasons = native.decide(deltas, True, True)
        self.assertFalse(go)
        self.assertIn("independent-dense-not-improved", reasons)

    def test_coordinate_collision_suppression_is_declared_tradeoff(self):
        deltas = passing_deltas()
        deltas["coordinate-collision"] = [-200.0] * 16
        go, reasons = native.decide(deltas, True, True)
        self.assertTrue(go, reasons)
        deltas["coordinate-collision"] = [100.0] * 16
        go, reasons = native.decide(deltas, True, True)
        self.assertFalse(go)
        self.assertIn("coordinate-collision-profit", reasons)

    def test_collision_pools_must_not_profit(self):
        deltas = passing_deltas()
        deltas["umi-collision"] = [100.0] * 16
        deltas["umi-error"] = [100.0] * 16
        go, reasons = native.decide(deltas, True, True)
        self.assertFalse(go)
        self.assertIn("umi-collision-profit", reasons)
        self.assertIn("umi-error-profit", reasons)


class DenseGeneratorTests(unittest.TestCase):
    def test_default_panel_keeps_standard_case_name_and_count(self):
        with tempfile.TemporaryDirectory() as temp:
            data = generate_case(temp, "pcr_jackpot", 960, 13,
                                 umi_mode=PCR_JACKPOT_UMI_MODE,
                                 umi_pool="independent")
            self.assertEqual(data["umi_molecule_count"], 13)
            self.assertTrue((Path(temp) / "pcr_jackpot-independent-s960").is_dir())

    def test_dense_panel_has_one_distinct_umi_per_molecule(self):
        with tempfile.TemporaryDirectory() as temp:
            data = generate_case(temp, "pcr_jackpot", 960, 26,
                                 umi_mode=PCR_JACKPOT_UMI_MODE,
                                 umi_pool="independent", umi_molecules=26)
            self.assertEqual(data["umi_molecule_count"], 26)
            self.assertEqual(data["pairs"], 26)
            self.assertTrue(
                (Path(temp) / "pcr_jackpot-independent-m26-s960").is_dir())
            labels = json.loads(
                (Path(temp) / "pcr_jackpot-independent-m26-s960"
                 / "hidden-truth" / "molecule-labels.json").read_text())
            self.assertEqual(len({row["umi"] for row in labels["molecules"]}), 26)


if __name__ == "__main__":
    unittest.main()
