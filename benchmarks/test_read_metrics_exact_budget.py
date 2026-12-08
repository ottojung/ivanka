"""Prove refusal accounting matches the frozen evaluator exactly."""
from dataclasses import replace
from itertools import repeat
import random
import unittest
from unittest.mock import patch

from benchmarks import read_metrics_exact_budget as budget
from benchmarks import read_metrics_exact_factorized as scalar
from benchmarks.read_metrics_oracle import Config, rc


class BudgetTests(unittest.TestCase):
    def test_randomized_preflight_results_equal_complete_scalar(self):
        rng=random.Random(12901)
        for _ in range(200):
            seqs=["".join(rng.choices("ACGTN",k=rng.randint(1,70))) for _ in range(5)]
            assemblies=[[],seqs[:2],seqs[1:4],seqs,[seqs[0],rc(seqs[0])]]
            pairs=[tuple(("".join(rng.choices("ACGTN",k=n)),
                          "".join(rng.choices("!#I~",k=n)))
                         for n in (rng.randint(1,20),rng.randint(1,20)))
                   for _ in range(rng.randint(0,8))]
            lo=rng.randint(1,20)
            cfg=replace(Config(),insert_min=lo,insert_max=rng.randint(lo,70),
                        max_pairs=10,noise=rng.choice([.01,.2,.7]))
            budgets=[rng.choice([0,500,3000,10**7]) for _ in assemblies]
            expected=[scalar.evaluate(a,pairs,cfg,cell_budget=b,compare_seeded=False)
                      for a,b in zip(assemblies,budgets,strict=True)]
            for shared in (True,False):
                self.assertEqual(budget.evaluate_many(assemblies,pairs,cfg,budgets=budgets,
                                                      shared=shared),expected)

    def test_refusal_skips_all_placement_work_and_keeps_prefix_charge(self):
        seq="ACGT"*100
        pairs=[(("ACGT","IIII"),("ACGT","IIII"))]*10
        cfg=replace(Config(),insert_min=4,insert_max=20)
        charge=2*((len(seq)-3)*8+len(seq))
        cap=2*charge
        expected=scalar.evaluate([seq],pairs,cfg,cell_budget=cap,compare_seeded=False)
        self.assertEqual(expected["charged_cells"],3*charge)
        with patch.object(scalar,"oriented_log_sum",side_effect=AssertionError("placement evaluated")):
            for shared in (True,False):
                self.assertEqual(budget.evaluate_many([[seq]],pairs,cfg,budgets=[cap],
                                                      shared=shared),[expected])

    def test_all_pairs_validated_even_after_refusal(self):
        cfg=replace(Config(),insert_min=4,insert_max=20,max_pairs=2)
        pair=(("ACGT","IIII"),("ACGT","IIII"))
        with self.assertRaisesRegex(ValueError,"invalid paired"):
            budget.evaluate_many([["ACGT"*10]],[pair,(("ACGT","I"),pair[1])],cfg,budgets=[0])
        with self.assertRaisesRegex(ValueError,"pair budget"):
            budget.evaluate_many([["ACGT"*10]],repeat(pair),cfg,budgets=[0])

    def test_adapter_lengths_and_exact_threshold(self):
        cfg=replace(Config(),insert_min=4,insert_max=80)
        read="ACGT"+"AGATCGGAAGAG"
        pairs=[((read,"I"*len(read)),("ACGT","IIII"))]
        seqs=["ACGT"*20]
        result=scalar.evaluate(seqs,pairs,cfg,cell_budget=10**6,compare_seeded=False)
        charge=result["charged_cells"]
        for shared in (True,False):
            self.assertEqual(budget.evaluate_many([seqs],pairs,cfg,budgets=[charge],shared=shared),[{**result,"cell_budget":charge}])
            refused=budget.evaluate_many([seqs],pairs,cfg,budgets=[charge-1],shared=shared)[0]
            self.assertEqual(refused["charged_cells"],charge)
            self.assertEqual(refused["exact_status"],"budget_exceeded")
