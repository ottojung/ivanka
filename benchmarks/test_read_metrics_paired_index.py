"""Differential tests for the exact experimental occurrence index."""
from dataclasses import replace
import random
import unittest
from unittest.mock import patch

from benchmarks import read_metrics_paired_index as indexed
from benchmarks import read_metrics_paired_consistency as scalar
from benchmarks.read_metrics_oracle import Config, occurrences, rc
from benchmarks.test_read_metrics_paired_consistency import TRUTH, OTHER, CFG, pair, inward


class IndexedTests(unittest.TestCase):
    def test_exact_positions_with_overlapping_prefixes_and_short_reads(self):
        sequences = ["ACACACAC", "A" * 20 + "C", "ACGTNACGT"]
        patterns = ["A", "ACA", "ACAC", "A"*16, "A"*16+"C", "ACGT"]
        result = indexed.occurrence_index(sequences, patterns, indexed.Budget())
        for p in patterns:
            expected = {sid: list(occurrences(s, p)) for sid, s in enumerate(sequences)
                        if p in s}
            self.assertEqual(result.get(p, {}), expected)

    def test_adversarial_fixture_equivalence(self):
        for contigs in ([], [TRUTH], [TRUTH, rc(TRUTH), OTHER], [TRUTH*10],
                        ["ACGT"*50], ["A"*200], ["N"*50]):
            for reads in ([], [inward()], [inward(), inward(), pair("N","A")],
                          [pair("A", "T"), pair("AC", "GT"), pair("ACGT"*5,"ACGT"*5)],
                          [pair(TRUTH[:20],OTHER[30:50]), pair(TRUTH[:30],rc(TRUTH[10:40]))]):
                with self.subTest(length=sum(map(len,contigs)), pairs=len(reads)):
                    self.assertEqual(indexed.evaluate(contigs,reads,CFG),
                                     scalar.evaluate(contigs,reads,CFG))

    def test_seeded_random_differential(self):
        rng = random.Random(861043)
        for _ in range(400):
            contigs = ["".join(rng.choices("ACGTN",k=rng.randrange(2,100)))
                       for _ in range(rng.randrange(1,6))]
            if rng.randrange(3)==0:
                contigs += [rc(contigs[0]), contigs[0]*5]
            reads = []
            for _ in range(rng.randrange(1,35)):
                a,b = rng.choices(contigs,k=2)
                i,j = rng.randrange(len(a)),rng.randrange(len(b))
                a,b = a[i:i+rng.randrange(1,22)],b[j:j+rng.randrange(1,22)]
                reads.append(pair(a,rc(b) if rng.randrange(2) else b))
                if rng.randrange(5)==0: reads.append(reads[-1])
            cfg=replace(CFG,insert_min=rng.randrange(1,15),insert_max=rng.randrange(15,100))
            self.assertEqual(indexed.evaluate(contigs,reads,cfg),
                             scalar.evaluate(contigs,reads,cfg))

    def test_budget_refuses_without_truncating(self):
        with patch.object(indexed,"MAX_WORK",1):
            with self.assertRaises(indexed.BudgetExceeded):
                indexed.evaluate([TRUTH],[inward()],CFG)
        with patch.object(indexed,"MAX_POSITIONS",2):
            with self.assertRaises(indexed.BudgetExceeded):
                indexed.evaluate(["A"*100],[pair("A","T")],CFG)

    def test_long_assembly_recovered_without_changing_scalar_budget(self):
        rng=random.Random(32)
        seq="".join(rng.choices("ACGT",k=30000))
        reads=[pair(seq[i:i+100],rc(seq[i+200:i+300])) for i in range(1000)]
        cfg=Config()
        with self.assertRaisesRegex(ValueError,"occurrence budget exceeded"):
            scalar.evaluate([seq],reads,cfg)
        result=indexed.evaluate([seq],reads,cfg)
        self.assertEqual(result["counts"]["placed_pairs"],1000)
        # Test-only expanded scalar oracle, not a production fallback.
        with patch.object(scalar,"MAX_OCCURRENCE_CHECKS",500_000_000):
            self.assertEqual(result,scalar.evaluate([seq],reads,cfg))
