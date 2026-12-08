"""Full exact component matrix and proof equivalence, no truncated sample."""
from dataclasses import replace
import random
import unittest

import numpy as np

from benchmarks import read_metrics_abundance_mle as scalar
from benchmarks import read_metrics_abundance_grouped as grouped
from benchmarks.assembler_bench import abundance_likelihood as m
from benchmarks.read_metrics_oracle import Config,rc
from benchmarks.test_exact_likelihood_publication import base


class GroupedAbundanceTests(unittest.TestCase):
    def test_random_matrix_equivalence_across_batches(self):
        rng=random.Random(29831)
        for _ in range(100):
            seqs=["".join(rng.choices("ACGTN",k=rng.randint(1,100))) for _ in range(5)]
            sets=[seqs,seqs[:2],seqs[1:4],seqs+[rc(seqs[0])],[]]
            pairs=[tuple(("".join(rng.choices("ACGTN",k=n)),
                          "".join(rng.choices("!#I~",k=n)))
                         for n in (rng.randint(1,20),rng.randint(1,20)))
                   for _ in range(rng.randint(0,8))]
            cfg=replace(Config(),insert_min=4,insert_max=80,max_pairs=8)
            expected=[scalar.marginal_matrix(a,pairs,cfg,cell_budget=10**8) for a in sets]
            actual=[m for batch in grouped.marginal_batches(sets,pairs,cfg,
                    cell_budget=10**8,max_group_entries=40) for m in batch]
            for a,b in zip(expected,actual,strict=True):
                self.assertEqual(a[0],b[0])
                self.assertEqual(a[3],b[3])
                for i in (1,2,4):
                    np.testing.assert_array_equal(a[i],b[i])

    def test_refusal_and_validation_before_placement(self):
        cfg=replace(Config(),insert_min=4,insert_max=20,max_pairs=2)
        pairs=[(("ACGT","IIII"),("ACGT","IIII"))]*2
        with self.assertRaisesRegex(ValueError,"matrix budget"):
            list(grouped.marginal_batches([["ACGT"*20]],pairs,cfg,max_group_entries=1))
        with self.assertRaisesRegex(ValueError,"cell budget"):
            list(grouped.marginal_batches([["ACGT"*20]],pairs,cfg,cell_budget=1))
        with self.assertRaisesRegex(ValueError,"invalid paired"):
            list(grouped.marginal_batches([["ACGT"*20]],[pairs[0],(("ACGT","I"),pairs[0][1])],cfg))

    def test_proof_equivalence(self):
        rng=random.Random(28849)
        for _ in range(25):
            seqs=["".join(rng.choices("ACGTN",k=rng.randint(80,160))) for _ in range(3)]
            pairs=[tuple(("".join(rng.choices("ACGTN",k=n)),
                          "".join(rng.choices("!#I~",k=n)))
                         for n in (rng.randint(1,12),rng.randint(1,12))) for _ in range(2)]
            requests=[(base(tool),"covered",assembly) for tool,assembly in
                      zip(("ivanka","iva","spades","megahit"),(seqs,seqs[:2],seqs[1:],[]),strict=True)]
            expected=[m.evaluate(b,s,a,pairs) for b,s,a in requests]
            self.assertEqual(m.evaluate_many(requests,pairs),expected)
