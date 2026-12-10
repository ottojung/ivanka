import math
import random
import unittest
from dataclasses import replace

import numpy as np

from benchmarks import read_metrics_exact_factorized as f
from benchmarks import read_metrics_oracle as o


class ExactFactorizedTests(unittest.TestCase):
    def test_every_window_width_and_tail(self):
        for n in range(1,20):
            values=np.array([-1300.,-2000.,-math.inf,0.,-700.]*4)[:n]
            for width in range(1,n+1):
                with self.subTest(n=n,width=width):
                    expected=[np.logaddexp.reduce(values[i:i+width]) for i in range(n)]
                    np.testing.assert_allclose(f.forward_log_windows(values,width),expected,
                                               rtol=1e-14,atol=1e-12)

    def test_emission_windows_match_scalar(self):
        seq="ACNTGACTNAC"
        read="ATNG"
        quality="!I5~"
        np.testing.assert_allclose(f.emission_windows(seq,read,quality),
            [o.emission(read,quality,seq[i:i+len(read)]) for i in range(len(seq)-len(read)+1)],
            rtol=1e-14,atol=1e-12)

    def test_oriented_range_sum_matches_fragment_enumeration(self):
        rng=random.Random(20261207)
        for _ in range(80):
            length=rng.randint(1,24)
            seq="".join(rng.choices("ACGTN",k=length))
            a,b=rng.randint(1,8),rng.randint(1,8)
            left=("".join(rng.choices("ACGTN",k=a)),"".join(rng.choices("!#I~",k=a)))
            right=("".join(rng.choices("ACGTN",k=b)),"".join(rng.choices("!#I~",k=b)))
            lo=rng.randint(1,14)
            cfg=replace(o.Config(),insert_min=lo,insert_max=rng.randint(lo,26))
            direct=-math.inf
            for span in range(max(a,b,cfg.insert_min),min(length,cfg.insert_max)+1):
                for start in range(length-span+1):
                    score=o.emission(left[0],left[1],seq[start:start+a])
                    score+=o.emission(right[0],right[1],o.rc(seq[start+span-b:start+span]))
                    direct=o.logadd(direct,score)
            with self.subTest(length=length,a=a,b=b,insert=(cfg.insert_min,cfg.insert_max)):
                actual=f.oriented_log_sum(seq,left,right,cfg)
                if direct == -math.inf:
                    self.assertEqual(actual,-math.inf)
                else:
                    self.assertAlmostEqual(actual,direct,places=11)

    def test_random_small_exact_oracle(self):
        rng=random.Random(381)
        for _ in range(150):
            seqs=["".join(rng.choices("ACGTN",k=rng.randint(1,22))) for _ in range(rng.randrange(5))]
            a,b=(rng.randint(1,8) for _ in range(2))
            left=("".join(rng.choices("ACGTN",k=a)),"".join(rng.choices("!#I~",k=a)))
            right=("".join(rng.choices("ACGTN",k=b)),"".join(rng.choices("!#I~",k=b)))
            lo=rng.randint(1,15)
            cfg=replace(o.Config(),insert_min=lo,insert_max=rng.randint(lo,28),noise=rng.choice([.01,.2,.8]))
            counts=[o.fragment_count(s,a,b,cfg) for s in seqs]
            self.assertAlmostEqual(f.exact_pair_nll(seqs,left,right,cfg,counts),
                                   o.pair_nll(seqs,left,right,cfg,counts),places=11)

    def test_log_space_extreme_and_all_ambiguous(self):
        cfg=replace(o.Config(),insert_min=200,insert_max=200)
        for base in ("A","N"):
            seq="C"*200
            left=(base*200,"~"*200)
            right=(base*200,"~"*200)
            count=[o.fragment_count(seq,200,200,cfg)]
            self.assertAlmostEqual(f.exact_pair_nll([seq],left,right,cfg,count),
                                   o.pair_nll([seq],left,right,cfg,count),places=10)

    def test_experiment_matches_oracle_and_preserves_seeded(self):
        seq="ACGTGCCATGATCTGATCATACGTA"
        pairs=[(("ACGTG","IIIII"),(o.rc(seq[8:14]),"IIIIII")),
               (("NNNNN","!!!!!"),("NNN","!!!")),
               (("CCCCCC","IIIIII"),("TTTT","IIII"))]
        cfg=replace(o.Config(),insert_min=4,insert_max=18,k=3,max_pairs=3,adapter_trim_min=0)
        expect=o.evaluate([seq],pairs,cfg)["values"]
        actual=f.evaluate([seq,o.rc(seq)],pairs,cfg)
        self.assertEqual(actual["components"],1)
        self.assertEqual(actual["pairs"],3)
        self.assertAlmostEqual(actual["exact_mean_pair_nll"],expect["oracle_mean_pair_nll"],places=11)
        self.assertEqual(actual["seeded_mean_pair_nll_upper_bound"],expect["seeded_mean_pair_nll_upper_bound"])
        self.assertGreaterEqual(actual["mean_seed_truncation_gap"],0.)
        self.assertFalse(actual["qualification_claim"])

    def test_budget_exhaustion_not_partial_average(self):
        cfg=replace(o.Config(),insert_min=4,insert_max=8,seeded_candidate_budget=0)
        pair=(("ACGT","IIII"),("ACGT","IIII"))
        result=f.evaluate(["ACGTACGT"],[pair,pair],cfg,cell_budget=0)
        self.assertEqual(result["pairs"],2)
        self.assertEqual(result["exact_status"],"budget_exceeded")
        self.assertEqual(result["seeded_status"],"budget_exceeded")
        self.assertIsNone(result["exact_mean_pair_nll"])
        self.assertIsNone(result["seeded_mean_pair_nll_upper_bound"])
        self.assertIsNone(result["mean_seed_truncation_gap"])
        empty=f.evaluate([],[],cfg)
        self.assertEqual(empty["exact_status"],"no_reads")
        self.assertIsNone(empty["exact_mean_pair_nll"])
        pure=f.evaluate([], [pair],cfg,cell_budget=0)
        self.assertAlmostEqual(pure["exact_mean_pair_nll"],8*math.log(4))
        self.assertEqual(pure["mean_seed_truncation_gap"],0.)

    def test_validation(self):
        cfg=replace(o.Config(),max_pairs=1)
        for invalid in (True,-1,1.5):
            with self.assertRaises(ValueError):
                f.evaluate([],[],cfg,cell_budget=invalid)
        with self.assertRaises(ValueError):
            f.evaluate(["Z"],[],cfg)
        with self.assertRaises(ValueError):
            f.evaluate([],[(("ACG","II"),("AC","II"))],cfg)
        pair=(("A","I"),("C","I"))
        with self.assertRaises(ValueError):
            f.evaluate([], [pair,pair],cfg)


    def test_clamp_and_pure_noise_conventions(self):
        cfg=replace(o.Config(),insert_min=4,insert_max=8)
        seq="ACGTACGT"
        counts=[o.fragment_count(seq,4,3,cfg)]
        all_n=(("NNNN","!!!!"),("NNN","!!!"))
        # The observed-N marginalization saturates the mixture at one; the
        # rounding clamp reports zero rather than a negative zero region.
        self.assertEqual(o.pair_nll([seq],*all_n,cfg,counts),0.0)
        self.assertEqual(f.exact_pair_nll([seq],*all_n,cfg,counts),0.0)
        # No feasible fragment uses the pure-noise convention k*log(4), not
        # the 1% noise component of the mixture, which is log(100) higher.
        short="A"
        self.assertEqual(o.fragment_count(short,4,3,cfg),0)
        pair=(("ACGT","IIII"),("TTT","III"))
        self.assertAlmostEqual(f.exact_pair_nll([short],*pair,cfg,[0]),7*math.log(4))
        self.assertAlmostEqual(o.pair_nll([short],*pair,cfg,[0]),7*math.log(4))

    def test_analytic_measured_nll_closed_form(self):
        # Documented model: uniform over every feasible fragment and strand,
        # Phred substitution emissions, and a 1% noise mixture whose noise
        # term is 4^-called over the called read bases. Fixing the insert to
        # the contig length leaves exactly one fragment per strand, so the
        # marginal is a closed form written here from the documented
        # constants, never read back from the implementation under test.
        cfg = replace(o.Config(), insert_min=4, insert_max=4)
        e = 10 ** (-40 / 10)  # "I" is Q40, inside the documented Q2-Q60 clamp
        cases = (
            # contig, left, right, forward log emission, reverse log emission,
            # called read bases in the noise component
            ("AACG", ("AA", "II"), ("CG", "II"),
             4 * math.log1p(-e), 4 * math.log(e / 3), 4),
            # Observed N contributes no emission and no noise-component base.
            ("AACG", ("AN", "II"), ("CG", "II"),
             3 * math.log1p(-e), 3 * math.log(e / 3), 3),
            # Expected N emits uniform ACGT (-log 4) in either strand.
            ("ANCG", ("AA", "II"), ("CG", "II"),
             3 * math.log1p(-e) - math.log(4),
             3 * math.log(e / 3) - math.log(4), 4),
        )
        for contig, left, right, forward, reverse, called in cases:
            with self.subTest(contig=contig, left=left, right=right):
                counts = [o.fragment_count(contig, len(left[0]), len(right[0]), cfg)]
                self.assertEqual(counts, [1])
                total = np.logaddexp(forward, reverse) - math.log(2 * 1 * 1)
                expected = max(0.0, -np.logaddexp(
                    math.log1p(-cfg.noise) + total,
                    math.log(cfg.noise) - called * math.log(4)))
                self.assertAlmostEqual(
                    f.exact_pair_nll([contig], left, right, cfg, counts),
                    expected, places=12)
        # Explicit reads for the remaining cases: do not inherit the loop
        # variables from the last case above.
        left, right = ("AA", "II"), ("CG", "II")
        # Two viable components: the normalizer divides each by 2*n*viable.
        contigs = ["AACG", "TTTT"]
        counts = [o.fragment_count(seq, 2, 2, cfg) for seq in contigs]
        self.assertEqual(counts, [1, 1])
        total = np.logaddexp(
            np.logaddexp(4 * math.log1p(-e), 4 * math.log(e / 3)),
            np.logaddexp(4 * math.log(e / 3),
                         2 * math.log1p(-e) + 2 * math.log(e / 3))
        ) - math.log(2 * 1 * 2)
        expected = max(0.0, -np.logaddexp(
            math.log1p(-cfg.noise) + total, math.log(cfg.noise) - 4 * math.log(4)))
        self.assertAlmostEqual(
            f.exact_pair_nll(contigs, left, right, cfg, counts), expected, places=12)
        # A 5 nt contig admits two starts at the 4 nt insert, so the
        # fragment count n enters the normalizer as well.
        contig = "AACGT"
        counts = [o.fragment_count(contig, 2, 2, cfg)]
        self.assertEqual(counts, [2])
        total = np.logaddexp(
            np.logaddexp(4 * math.log1p(-e), math.log1p(-e) + 3 * math.log(e / 3)),
            np.logaddexp(math.log1p(-e) + 3 * math.log(e / 3), 4 * math.log(e / 3))
        ) - math.log(2 * 2 * 1)
        expected = max(0.0, -np.logaddexp(
            math.log1p(-cfg.noise) + total, math.log(cfg.noise) - 4 * math.log(4)))
        self.assertAlmostEqual(
            f.exact_pair_nll([contig], left, right, cfg, counts), expected, places=12)

    def test_exact_only_does_not_run_seeded_and_preserves_full_marginal(self):
        from unittest.mock import patch
        seq="ACGTACGTACGT"
        pairs=[(("ACGT","IIII"),("ACGT","IIII"))]
        cfg=replace(o.Config(),insert_min=4,insert_max=12)
        both=f.evaluate([seq],pairs,cfg)
        with patch.object(f,"seeded_pair_stats",side_effect=AssertionError("approximation invoked")):
            exact=f.evaluate([seq],pairs,cfg,compare_seeded=False)
        self.assertEqual(exact["exact_mean_pair_nll"],both["exact_mean_pair_nll"])
        self.assertEqual(exact["charged_cells"],both["charged_cells"])
        self.assertEqual(exact["seeded_status"],"not_requested")
        self.assertIsNone(exact["seeded_mean_pair_nll_upper_bound"])
        self.assertIsNone(exact["mean_seed_truncation_gap"])
