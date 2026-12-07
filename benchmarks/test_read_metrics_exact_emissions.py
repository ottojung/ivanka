from dataclasses import replace
import random
import unittest

import numpy as np
from benchmarks import read_metrics_exact_emissions as fast
from benchmarks import read_metrics_exact_factorized as scalar
from benchmarks import read_metrics_exact_grouped as grouped
from benchmarks.read_metrics_oracle import Config,rc


class EmissionTests(unittest.TestCase):
    def test_windows_bit_identical_in_both_execution_shapes(self):
        rng=random.Random(92871)
        for n in (1,4,10,100,450,4100,5000):
            for length in (1,3,20,100,250):
                seq="".join(rng.choices("ACGTN",k=n))
                read="".join(rng.choices("ACGTN",k=length))
                q="".join(chr(rng.randrange(33,127)) for _ in read)
                table=fast.lookup(read,q)
                expected=scalar.emission_windows(seq,read,q)
                for cap in (19,100_000,fast.MAX_MATRIX_CELLS):
                    actual=fast.windows(fast.encode(seq),table,max_cells=cap)
                    np.testing.assert_array_equal(actual,expected)

    def test_full_marginals_equal_scalar_for_random_sets(self):
        rng=random.Random(8318)
        for _ in range(100):
            seqs=["".join(rng.choices("ACGTN",k=rng.randint(5,100))) for _ in range(6)]
            assemblies=[seqs[:2],seqs[1:4],seqs[3:],seqs+[rc(seqs[0])],[]]
            pairs=[tuple(("".join(rng.choices("ACGTN",k=n)),
                          "".join(rng.choices("!#I~",k=n)))
                         for n in (rng.randint(1,30),rng.randint(1,30)))
                   for _ in range(5)]
            cfg=replace(Config(),insert_min=5,insert_max=80,max_pairs=5)
            budgets=[rng.choice([1000,10000000]) for _ in assemblies]
            expected=[scalar.evaluate(a,pairs,cfg,cell_budget=b,compare_seeded=False)
                      for a,b in zip(assemblies,budgets,strict=True)]
            self.assertEqual(grouped.evaluate_many(assemblies,pairs,cfg,
                             budgets=budgets,emission_reuse=True),expected)
