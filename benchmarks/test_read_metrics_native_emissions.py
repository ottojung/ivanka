"""Opt-in native experiment; build only in a disposable test directory."""
from dataclasses import replace
from pathlib import Path
import random
import shutil
import subprocess
import tempfile
import unittest

import numpy as np
from benchmarks import read_metrics_exact_emissions as fast
from benchmarks import read_metrics_exact_factorized as scalar
from benchmarks import read_metrics_exact_grouped as grouped
from benchmarks import read_metrics_native_emissions as native
from benchmarks.read_metrics_oracle import Config, rc


@unittest.skipUnless(shutil.which("rustc"),"Rust compiler unavailable")
class NativeEmissionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp=tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        output=Path(tmp.name)/"emissions.so"
        subprocess.run(["rustc","--edition=2021","--crate-type","cdylib",
                        "-C","opt-level=3",str(Path(native.__file__).with_suffix(".rs")),
                        "-o",str(output)],check=True,timeout=60)
        cls.kernel=native.Kernel(output)

    def test_windows(self):
        rng=random.Random(83319)
        for _ in range(150):
            n=rng.randint(1,5000)
            k=rng.randint(1,250)
            seq="".join(rng.choices("ACGTN",k=n))
            read="".join(rng.choices("ACGTN",k=k))
            qual="".join(chr(rng.randrange(33,127)) for _ in read)
            actual=self.kernel.windows(fast.encode(seq),fast.lookup(read,qual))
            np.testing.assert_array_equal(actual,scalar.emission_windows(seq,read,qual))

    def test_complete_marginal(self):
        rng=random.Random(52231)
        for _ in range(50):
            contigs=["".join(rng.choices("ACGTN",k=rng.randint(5,100))) for _ in range(5)]
            assemblies=[contigs,contigs[:3],contigs+[rc(contigs[0])],[]]
            pairs=[tuple(("".join(rng.choices("ACGTN",k=n)),
                          "".join(rng.choices("!#I~",k=n)))
                         for n in (rng.randint(1,30),rng.randint(1,30)))
                   for _ in range(4)]
            cfg=replace(Config(),insert_min=5,insert_max=80,max_pairs=4)
            budgets=[rng.choice([1000,10000000]) for _ in assemblies]
            expected=[scalar.evaluate(a,pairs,cfg,cell_budget=b,compare_seeded=False)
                      for a,b in zip(assemblies,budgets,strict=True)]
            self.assertEqual(grouped.evaluate_many(assemblies,pairs,cfg,budgets=budgets,
                             emission_reuse=True,native_kernel=self.kernel.windows),expected)

    def test_bad_encoded_data(self):
        with self.assertRaises(ValueError):
            self.kernel.windows(np.array([0,9],dtype=np.uint8),np.zeros((1,5)))
        with self.assertRaises(ValueError):
            self.kernel.windows(np.array([0,1],dtype=np.uint8),np.full((1,5),np.nan))
        with self.assertRaises(ValueError):
            self.kernel.windows(np.array([0,1],dtype=np.int64),np.zeros((1,5)))
        with self.assertRaises(ValueError):
            grouped.evaluate_many([],[],native_kernel=self.kernel.windows)
