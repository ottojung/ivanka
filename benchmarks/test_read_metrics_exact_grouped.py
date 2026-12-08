"""Strict equality to the original exact evaluator, not tolerance."""
from dataclasses import replace
from itertools import repeat
import random
import unittest
from unittest.mock import patch

from benchmarks import read_metrics_exact_factorized as scalar
from benchmarks import read_metrics_exact_grouped as grouped
from benchmarks.read_metrics_oracle import Config,rc


class GroupedExactTests(unittest.TestCase):
    def test_randomized_groups_bit_identical_to_scalar(self):
        rng=random.Random(8107)
        for _ in range(100):
            seqs=["".join(rng.choices("ACGTN",k=rng.randint(1,35))) for _ in range(5)]
            assemblies=[[],seqs[:2],seqs[1:4],seqs,[seqs[0],rc(seqs[0])]]
            pairs=[tuple(("".join(rng.choices("ACGTN",k=n)),
                          "".join(rng.choices("!#I~",k=n)))
                         for n in (rng.randint(1,15),rng.randint(1,15)))
                   for _ in range(rng.randint(0,8))]
            lo=rng.randint(1,15)
            cfg=replace(Config(),insert_min=lo,insert_max=rng.randint(lo,40),
                        max_pairs=10,noise=rng.choice([.01,.2,.7]))
            budgets=[rng.choice([0,1000,10**7]) for _ in assemblies]
            expected=[scalar.evaluate(a,pairs,cfg,cell_budget=b,compare_seeded=False)
                      for a,b in zip(assemblies,budgets,strict=True)]
            self.assertEqual(grouped.evaluate_many(assemblies,pairs,cfg,budgets=budgets),
                             expected)

    def test_shared_component_calculated_once_per_pair(self):
        a="ACGT"*10;b="CAGT"*10
        pairs=[(("ACGT","IIII"),("ACGT","IIII"))]*2
        cfg=replace(Config(),insert_min=4,insert_max=20)
        with patch.object(scalar,"oriented_log_sum",wraps=scalar.oriented_log_sum) as call:
            reports=grouped.evaluate_many([[a],[a,b],[b,rc(b)]],pairs,cfg)
        self.assertEqual(call.call_count,2*2*len(pairs))
        for x,y in zip(reports,[[a],[a,b],[b,rc(b)]],strict=True):
            self.assertEqual(x,scalar.evaluate(y,pairs,cfg,compare_seeded=False))

    def test_invalid_inputs_and_bounded_assembly_list(self):
        with self.assertRaisesRegex(ValueError,"assembly count"):
            grouped.evaluate_many(repeat(["ACGT"]),[])
        with self.assertRaises(ValueError):
            grouped.evaluate_many([["Z"]],[])
        with self.assertRaises(ValueError):
            grouped.evaluate_many([["ACGT"]],[],budgets=[True])
        with self.assertRaises(ValueError):
            grouped.evaluate_many([["ACGT"]],[],budgets=[])
        with self.assertRaises(ValueError):
            grouped.evaluate_many([[]],[(("ACGT","I"),("ACGT","IIII"))])
        with self.assertRaises(ValueError):
            grouped.evaluate_many([[]],repeat((("ACGT","IIII"),("ACGT","IIII"))),
                                  replace(Config(),max_pairs=1))
