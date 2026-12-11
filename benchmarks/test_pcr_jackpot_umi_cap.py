"""Tests for the cap-sensitivity decision rule and broadened UMI inserts."""
import json
import tempfile
import unittest
from pathlib import Path

from benchmarks.expanded import pcr_jackpot_umi_cap as cap
from benchmarks.expanded.synthetic import PCR_JACKPOT_UMI_MODE, generate_case


def passing_deltas():
    return {
        "jackpot": [-200.0] * 16,
        "jackpot-broad": [-200.0] * 16,
        "clonal": [-150.0] * 16,
        "independent": [0.0] * 16,
        "coordinate-collision": [-150.0] * 16,
        "umi-collision": [-100.0] * 16,
        "umi-error": [0.0] * 16,
        "jackpot-dense": [0.0] * 16,
        "jackpot-dense-broad": [0.0] * 16,
        "independent-dense": [200.0] * 16,
        "independent-dense-broad": [200.0] * 16,
    }


def core_deltas(jackpot=-200.0, clonal=-150.0, dense=0.0, independent=200.0):
    return {"jackpot": [jackpot] * 8, "clonal": [clonal] * 8,
            "jackpot-dense": [dense] * 8,
            "independent-dense": [independent] * 8}


class PrimaryDecideTests(unittest.TestCase):
    def test_passing_deltas_are_go(self):
        go, reasons = cap.decide_primary(passing_deltas(), True, True)
        self.assertTrue(go)
        self.assertEqual(reasons, [])

    def test_identity_or_arm_failure_is_no_go(self):
        go, reasons = cap.decide_primary(passing_deltas(), False, False)
        self.assertFalse(go)
        self.assertIn("identity-byte-identity-failed", reasons)
        self.assertIn("nonzero-arm-exit", reasons)

    def test_broad_jackpot_must_be_suppressed(self):
        deltas = passing_deltas()
        deltas["jackpot-broad"] = [0.0] * 16
        go, reasons = cap.decide_primary(deltas, True, True)
        self.assertFalse(go)
        self.assertIn("jackpot-broad-not-suppressed", reasons)

    def test_dense_positive_must_improve_without_regression(self):
        deltas = passing_deltas()
        deltas["independent-dense-broad"] = [10.0] * 16
        go, reasons = cap.decide_primary(deltas, True, True)
        self.assertFalse(go)
        self.assertIn("independent-dense-broad-not-improved", reasons)
        deltas["independent-dense-broad"] = [100.0] * 15 + [-1.0]
        go, reasons = cap.decide_primary(deltas, True, True)
        self.assertFalse(go)
        self.assertIn("independent-dense-broad-not-improved", reasons)

    def test_coordinate_collision_suppression_is_declared_tradeoff(self):
        deltas = passing_deltas()
        deltas["coordinate-collision"] = [-200.0] * 16
        go, reasons = cap.decide_primary(deltas, True, True)
        self.assertTrue(go, reasons)
        deltas["coordinate-collision"] = [100.0] * 16
        go, reasons = cap.decide_primary(deltas, True, True)
        self.assertFalse(go)
        self.assertIn("coordinate-collision-profit", reasons)


class SensitivityDecideTests(unittest.TestCase):
    def test_core_separation_requires_all_four_pools(self):
        self.assertEqual(cap.core_separates(core_deltas()), (True, []))
        self.assertFalse(cap.core_separates(core_deltas(jackpot=0.0))[0])
        self.assertFalse(cap.core_separates(core_deltas(clonal=0.0))[0])
        self.assertFalse(cap.core_separates(core_deltas(dense=-80.0))[0])
        self.assertFalse(cap.core_separates(core_deltas(independent=10.0))[0])

    def test_go_requires_robust_mid_caps_and_failure_at_1024(self):
        core = {32: (False, []), 128: (True, []), 256: (True, []),
                512: (True, []), 1024: (False, [])}
        self.assertEqual(cap.decide_sensitivity(True, core), (True, []))
        self.assertEqual(cap.separating_caps(core), [128, 256, 512])

    def test_go_fails_when_primary_or_bracket_fails(self):
        core = {32: (False, []), 128: (True, []), 256: (True, []),
                512: (True, []), 1024: (True, [])}
        go, reasons = cap.decide_sensitivity(True, core)
        self.assertFalse(go)
        self.assertIn("cap-1024-still-separating", reasons)
        go, reasons = cap.decide_sensitivity(False, core)
        self.assertFalse(go)
        self.assertIn("primary-panel-no-go", reasons)
        core[128] = (False, [])
        go, reasons = cap.decide_sensitivity(True, core)
        self.assertIn("cap-128-not-separating", reasons)


class BroadInsertGeneratorTests(unittest.TestCase):
    def test_default_umi_case_keeps_fixed_270_insert(self):
        with tempfile.TemporaryDirectory() as temp:
            data = generate_case(temp, "pcr_jackpot", 960, 13,
                                 umi_mode=PCR_JACKPOT_UMI_MODE,
                                 umi_pool="independent")
            self.assertNotIn("umi_insert_range", data)
            labels = json.loads(
                (Path(temp) / "pcr_jackpot-independent-s960"
                 / "hidden-truth" / "molecule-labels.json").read_text())
            self.assertEqual({row["fragment_insert"]
                              for row in labels["molecules"]}, {270})

    def test_broad_inserts_are_recorded_and_bounded(self):
        with tempfile.TemporaryDirectory() as temp:
            data = generate_case(temp, "pcr_jackpot", 1056, 2000,
                                 umi_mode=PCR_JACKPOT_UMI_MODE,
                                 umi_pool="jackpot", umi_insert_range=(180, 284))
            self.assertEqual(data["umi_insert_range"], [180, 284])
            labels = json.loads(
                (Path(temp) / "pcr_jackpot-jackpot-s1056"
                 / "hidden-truth" / "molecule-labels.json").read_text())
            inserts = [row["fragment_insert"] for row in labels["molecules"]]
            self.assertEqual(len(inserts), 13)
            self.assertTrue(all(180 <= value <= 284 for value in inserts))

    def test_broad_inserts_require_umi_mode(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaises(ValueError):
                generate_case(temp, "pcr_jackpot", 960, 2000,
                              umi_insert_range=(180, 284))


if __name__ == "__main__":
    unittest.main()
