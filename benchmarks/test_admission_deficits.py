import random
import sys
from unittest.mock import patch
import unittest

from benchmarks.expanded.admission_deficits import near_miss


class AdmissionDeficitsTests(unittest.TestCase):
    def setUp(self):
        rng = random.Random(7)
        self.truth = "".join(rng.choice("ACGT") for _ in range(200))

    def test_complete_and_short_consensus_are_distinguished(self):
        row = near_miss(self.truth, [self.truth[:179]])
        self.assertFalse(row["witness"])
        self.assertEqual(row["best_called_at_identity"]["called"], 179)
        self.assertIsNone(row["best_identity_at_length"])
        admitted = near_miss(self.truth, [self.truth[:180]])
        self.assertTrue(admitted["witness"])
        self.assertEqual(admitted["best_identity_at_length"]["called"], 180)
        row = near_miss(self.truth, [self.truth[:179], self.truth])
        self.assertTrue(row["witness"])
        self.assertEqual(row["best_called_at_identity"]["called"], 200)
        self.assertEqual(row["best_identity_at_length"]["matches"], 200)

    def test_no_cross_consensus_pooling(self):
        row = near_miss(self.truth, [self.truth[:100], self.truth[100:]])
        self.assertFalse(row["witness"])
        self.assertEqual(row["best_called_at_identity"]["called"], 100)
        self.assertIsNone(row["best_identity_at_length"])

    def test_empty_and_unknown_are_not_witnesses(self):
        row = near_miss(self.truth, ["N" * 200, ""])
        self.assertEqual(row, {"best_called_at_identity": None,
                               "best_identity_at_length": None, "witness": False})

    def test_canonical_biopython_fallback(self):
        with patch.dict(sys.modules, {"parasail": None}):
            row = near_miss(self.truth, [self.truth[:179]])
            self.assertEqual(row["best_called_at_identity"]["called"], 179)
            self.assertEqual(row["best_called_at_identity"]["alignment_backend"], "biopython")
            self.assertFalse(row["witness"])
