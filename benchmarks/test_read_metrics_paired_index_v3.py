"""Differential tests for the exact version 3 occurrence index.

The version 2 indexed implementation stays frozen under its own proof-family
digest. This module is the version 3 arithmetic: it must reproduce the
physical-placement identity of the version 3 scalar evaluator exactly,
including the saturated multiplicity, the strand-representation count and the
classification flags.
"""
from dataclasses import replace
import random
import unittest
from unittest.mock import patch

from benchmarks import read_metrics_paired_consistency as scalar_v2
from benchmarks import read_metrics_paired_consistency_v3 as scalar
from benchmarks import read_metrics_paired_index_v3 as indexed
from benchmarks.read_metrics_oracle import Config, rc
from benchmarks.test_read_metrics_paired_consistency_v3 import (
    CFG, OTHER, TRUTH, inward, pair,
)


class IndexedV3Tests(unittest.TestCase):
    def assert_same_report(self, contigs, reads, cfg=CFG):
        expected = scalar.evaluate(contigs, reads, cfg)
        scalar.validate(expected)
        actual = indexed.evaluate(contigs, reads, cfg)
        self.assertEqual(actual, expected)

    def test_adversarial_fixture_equivalence(self):
        for contigs in ([], [TRUTH], [TRUTH, rc(TRUTH), OTHER], [TRUTH * 10],
                        ["ACGT" * 50], ["A" * 200], ["N" * 50],
                        ["TTACGTGG"], ["AAATTTTGGACGTACAAATTTTGG"],
                        ["ACGTACGT"]):
            for reads in ([], [inward()], [inward(), inward(), pair("N", "A")],
                          [pair("A", "T"), pair("AC", "GT"),
                           pair("ACGT" * 5, "ACGT" * 5)],
                          [pair(TRUTH[:20], OTHER[30:50]),
                           pair(TRUTH[:30], rc(TRUTH[10:40]))],
                          [pair("ACGT", "ACGT")]):
                with self.subTest(contigs=contigs, pairs=len(reads)):
                    self.assert_same_report(contigs, reads)

    def test_physical_placement_fixtures_match_scalar(self):
        cases = [
            (["TTACGTGG"], [pair("ACGT", "ACGT")],
             replace(Config(), insert_min=4, insert_max=4, adapter_trim_min=0)),
            (["AAATTTTGGACGTACAAATTTTGG"], [pair("AAA", "CC")],
             replace(Config(), insert_min=9, insert_max=9, adapter_trim_min=0)),
            (["ACGTACGT"], [pair("ACGT", "ACGT")],
             replace(Config(), insert_min=4, insert_max=4, adapter_trim_min=0)),
            ([TRUTH + TRUTH], [inward()], CFG),
            (["ACGT" * 50], [pair("ACGT" * 5, rc("ACGT" * 5))], CFG),
            ([rc(TRUTH)], [inward()], CFG),
        ]
        for contigs, reads, cfg in cases:
            with self.subTest(contigs=contigs):
                self.assert_same_report(contigs, reads, cfg)

    def test_seeded_random_differential(self):
        rng = random.Random(861044)
        for _ in range(200):
            contigs = ["".join(rng.choices("ACGTN", k=rng.randrange(2, 100)))
                       for _ in range(rng.randrange(1, 6))]
            if rng.randrange(3) == 0:
                contigs += [rc(contigs[0]), contigs[0] * 5]
            reads = []
            for _ in range(rng.randrange(1, 35)):
                a, b = rng.choices(contigs, k=2)
                i, j = rng.randrange(len(a)), rng.randrange(len(b))
                a = a[i:i + rng.randrange(1, 22)]
                b = b[j:j + rng.randrange(1, 22)]
                reads.append(pair(a, rc(b) if rng.randrange(2) else b))
                if rng.randrange(5) == 0:
                    reads.append(reads[-1])
            cfg = replace(CFG, insert_min=rng.randrange(1, 15),
                          insert_max=rng.randrange(15, 100))
            with self.subTest(case=len(contigs)):
                self.assert_same_report(contigs, reads, cfg)

    def test_budget_refuses_without_truncating(self):
        with patch.object(indexed.index, "MAX_WORK", 1):
            with self.assertRaises(indexed.BudgetExceeded):
                indexed.evaluate([TRUTH], [inward()], CFG)
        with patch.object(indexed.index, "MAX_POSITIONS", 2):
            with self.assertRaises(indexed.BudgetExceeded):
                indexed.evaluate(["A" * 100], [pair("A", "T")], CFG)

    def test_long_assembly_recovered_without_changing_scalar_budget(self):
        rng = random.Random(33)
        seq = "".join(rng.choices("ACGT", k=20000))
        reads = [pair(seq[i:i + 100], rc(seq[i + 200:i + 300]))
                 for i in range(1000)]
        with self.assertRaisesRegex(ValueError, "occurrence budget exceeded"):
            scalar.evaluate([seq], reads, Config())
        result = indexed.evaluate([seq], reads, Config())
        self.assertEqual(result["counts"]["placed_pairs"], 1000)
        with patch.object(scalar, "MAX_OCCURRENCE_CHECKS", 500_000_000):
            self.assertEqual(result, scalar.evaluate([seq], reads, Config()))

    def test_report_is_version_three_and_v2_rejects_it(self):
        report = indexed.evaluate([TRUTH], [inward()], CFG)
        self.assertEqual((report["schema"], report["policy"]),
                         (scalar.SCHEMA, scalar.POLICY))
        self.assertIn("placement_representations", report["counts"])
        with self.assertRaises(ValueError):
            scalar_v2.validate(report)


if __name__ == "__main__":
    unittest.main()
