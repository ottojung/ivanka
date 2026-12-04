import itertools
import math
import random
import unittest
from dataclasses import replace

import numpy as np

from benchmarks import read_metrics_insert_crossfit as ins
from benchmarks import read_metrics_crossfit as base
from benchmarks.read_metrics_oracle import Config, rc, fragment_count, pair_nll


class InsertCrossfitTests(unittest.TestCase):
    def setUp(self):
        rng=random.Random(53)
        self.seq="".join(rng.choices("ACGT",k=160))
        self.cfg=Config(k=5,insert_min=16,insert_max=39,max_pairs=100,
                        adapter_trim_min=0,seed_blocks=4,seeded_candidate_budget=1000000)
        self.pairs=[]
        for _ in range(80):
            start=rng.randrange(121)
            frag=self.seq[start:start+36]
            self.pairs.append(((frag[:12],"I"*12),(rc(frag[-12:]),"I"*12)))

    def test_bins_partition_range_and_fragment_counts(self):
        for lo,hi in ((1,1),(10,14),(16,39),(100,800)):
            cfg=replace(self.cfg,insert_min=lo,insert_max=hi)
            bins=ins.insert_bins(cfg)
            self.assertEqual([x for a,b in bins for x in range(a,b+1)],list(range(lo,hi+1)))
            self.assertEqual(sum(fragment_count(self.seq,12,12,replace(cfg,insert_min=a,insert_max=b))
                                 for a,b in bins),fragment_count(self.seq,12,12,cfg))

    def test_matches_separate_seeded_bin_components(self):
        bins=ins.insert_bins(self.cfg)
        left,right=self.pairs[0]
        actual=ins.component_bins(self.seq,left,right,self.cfg,bins,[1000000])
        expected=[base.component_log_probability(self.seq,left,right,
                   replace(self.cfg,insert_min=a,insert_max=b),[1000000]) for a,b in bins]
        np.testing.assert_allclose(actual,expected,atol=1e-12)
        for (a,b),loss in zip(bins,actual):
            cfg=replace(self.cfg,insert_min=a,insert_max=b)
            n=fragment_count(self.seq,len(left[0]),len(right[0]),cfg)
            exact=pair_nll([self.seq],left,right,cfg,[n])
            mixed=math.exp(loss)*(1-cfg.noise)+math.exp(base.noise_log_probability(left,right))*cfg.noise
            self.assertGreaterEqual(-math.log(mixed)+1e-10,exact)

    def test_subnormalized_each_bin(self):
        cfg=replace(self.cfg,insert_min=2,insert_max=3,seed_blocks=1)
        bins=ins.insert_bins(cfg)
        sums=np.zeros(len(bins))
        for a,b in itertools.product("ACGT",repeat=2):
            sums+=np.exp(ins.component_bins("ACGT",(a,"I"),(b,"I"),cfg,bins,[1000]))
        self.assertTrue(np.all(sums<=1+1e-12))
        self.assertTrue(np.all(sums>.99))

    def test_fits_insert_distribution_and_invariant_to_exact_duplicates(self):
        result=ins.evaluate([self.seq],self.pairs,self.cfg)
        self.assertEqual(result["status"],"measured")
        self.assertLess(result["joint_heldout_nll_upper_bound"],
                        result["abundance_only_heldout_nll_upper_bound"])
        self.assertTrue(all(f["joint"]["bin_weights"][-1]>.7 for f in result["folds"]))
        self.assertEqual(result,ins.evaluate([self.seq,rc(self.seq)],self.pairs,self.cfg))

    def test_fit_excludes_heldout_fold(self):
        # Training and held-out distributions are deliberately opposite.
        matrix=np.array([[[-2.,-30.]],[[-30.,-2.]]]*10)
        report=ins.crossfit(matrix,np.full(20,-60.),.01)
        self.assertGreater(report["joint_heldout_nll_upper_bound"],
                           report["uniform_nll_upper_bound"])
        self.assertTrue(all(f["train_pairs"]==f["heldout_pairs"]==10 for f in report["folds"]))

    def test_no_reads_empty_assembly_and_budget(self):
        self.assertEqual(ins.evaluate([self.seq],[],self.cfg)["status"],"insufficient_pairs")
        empty=ins.evaluate([],self.pairs,self.cfg)
        self.assertAlmostEqual(empty["joint_heldout_nll_upper_bound"],24*math.log(4))
        self.assertEqual(ins.evaluate([self.seq],self.pairs,replace(self.cfg,seeded_candidate_budget=0))["status"],
                         "budget_exceeded")
        left,right=self.pairs[0]
        self.assertEqual(ins.component_bins("AC",left,right,self.cfg,ins.insert_bins(self.cfg),[0]),
                         [base.noise_log_probability(left,right)]*6)
