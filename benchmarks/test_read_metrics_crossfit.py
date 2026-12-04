import itertools
import math
import random
import unittest
from dataclasses import replace

import numpy as np

from benchmarks import read_metrics_crossfit as cross
from benchmarks.read_metrics_oracle import Config, rc
from benchmarks.read_metrics_oracle import evaluate as oracle


class CrossfitTests(unittest.TestCase):
    def setUp(self):
        self.cfg = Config(k=5, insert_min=12, insert_max=24, max_pairs=100,
                          adapter_trim_min=0, seed_blocks=4,
                          seeded_candidate_budget=1000000)
        rng = random.Random(402)
        self.seqs = ["".join(rng.choices("ACGT", k=80)) for _ in range(2)]
        self.pairs = []
        for index in range(100):
            seq = self.seqs[0 if index % 10 != 9 else 1]
            start = rng.randrange(61)
            frag = seq[start:start+20]
            self.pairs.append(((frag[:8], "I"*8), (rc(frag[-8:]), "I"*8)))

    def test_unequal_mixture_and_duplicate_invariance(self):
        # Ensure minority reads are represented in both folds.
        pairs = self.pairs[:90]+self.pairs[90:][::-1]
        result = cross.evaluate(self.seqs, pairs, self.cfg)
        self.assertEqual(result["status"], "measured")
        self.assertLess(result["heldout_nll_upper_bound"],
                        result["uniform_nll_upper_bound"])
        self.assertEqual(result, cross.evaluate(self.seqs+[rc(self.seqs[0])],
                                                pairs, self.cfg))
        omitted = cross.evaluate(self.seqs[:1], pairs, self.cfg)
        self.assertLess(result["heldout_nll_upper_bound"],
                        omitted["heldout_nll_upper_bound"])
        self.assertEqual(sum(f["heldout_pairs"] for f in result["folds"]), 100)

    def test_uniform_equivalence_when_all_components_viable(self):
        cfg = replace(self.cfg, likelihood_base_budget=0)
        original = oracle(self.seqs, self.pairs, cfg)
        fit = cross.evaluate(self.seqs, self.pairs, cfg)
        self.assertAlmostEqual(fit["uniform_nll_upper_bound"],
                               original["values"]["seeded_mean_pair_nll_upper_bound"], places=10)

    def test_component_probability_subnormalization(self):
        cfg = replace(self.cfg, insert_min=2, insert_max=3, seed_blocks=1)
        total = 0.
        for a,b in itertools.product("ACGT", repeat=2):
            left, right = (a, "I"), (b, "I")
            total += math.exp(cross.component_log_probability(
                "ACGT", left, right, cfg, [1000]))
        self.assertGreater(total, .99)
        self.assertLessEqual(total, 1.+1e-12)

    def test_nonviable_component_is_noise(self):
        left,right = self.pairs[0]
        self.assertEqual(cross.component_log_probability(
            "AC",left,right,self.cfg,[0]),cross.noise_log_probability(left,right))

    def test_heldout_fold_is_not_used_in_fit(self):
        noise = np.full(8, -40.)
        matrix = np.array([[-2.,-30.],[-30.,-2.]]*4)
        result = cross.crossfit(matrix, noise, .01)
        # Each training fold contains only the opposite component.
        # Cross-fit must penalize this shift instead of fitting held-out data.
        self.assertGreater(result["heldout_nll_upper_bound"],
                           result["uniform_nll_upper_bound"])
        self.assertTrue(all(f["train_pairs"] == f["heldout_pairs"] == 4
                            for f in result["folds"]))

    def test_empty_and_insufficient(self):
        empty = cross.evaluate([],self.pairs,self.cfg)
        self.assertEqual(empty["heldout_nll_upper_bound"], 16*math.log(4))
        self.assertIsNone(cross.evaluate(self.seqs,self.pairs[:1],self.cfg)
                          ["heldout_nll_upper_bound"])
        self.assertEqual(cross.evaluate([],[],self.cfg)["status"],"insufficient_pairs")

    def test_work_budget(self):
        result = cross.evaluate(self.seqs,self.pairs,
                                replace(self.cfg,seeded_candidate_budget=0))
        self.assertEqual(result["status"],"budget_exceeded")
        self.assertIsNone(result["heldout_nll_upper_bound"])

    def test_all_noise_is_finite(self):
        matrix = np.full((4,2), -np.inf)
        result = cross.crossfit(matrix,np.full(4,-50.),.01)
        self.assertAlmostEqual(result["heldout_nll_upper_bound"],50.-math.log(.01))

    def test_upper_bound_against_exact_single_component(self):
        cfg = replace(self.cfg,max_pairs=2,likelihood_base_budget=1000000)
        pairs = self.pairs[:2]
        seeded = cross.evaluate(self.seqs[:1],pairs,cfg)
        exact = oracle(self.seqs[:1],pairs,cfg)
        self.assertGreaterEqual(seeded["heldout_nll_upper_bound"]+1e-10,
                                exact["values"]["oracle_mean_pair_nll"])


if __name__ == "__main__":
    unittest.main()
