import itertools
import unittest
from fractions import Fraction
from decimal import Decimal,localcontext
from benchmarks.assembler_bench import exact_psi as p
from benchmarks.assembler_bench.mixture_canonical import vector,certificate


class ExactPsi(unittest.TestCase):
    def test_directed_power_bounds(self):
        with localcontext() as ctx:
            ctx.prec=100
            for v,r in itertools.product((Fraction(0),Fraction(1,3),Fraction(9,10),Fraction(1)),
                                         (Fraction(0),Fraction(1,2),Fraction(5,8),Fraction(9),Fraction(123,16))):
                a=(v.numerator*p.UNIT//v.denominator,p.ceildiv(v.numerator*p.UNIT,v.denominator))
                lo,hi=p.power(a,r)
                expected=Decimal(1) if r==0 else (Decimal(v.numerator)/Decimal(v.denominator))**(
                    Decimal(r.numerator)/Decimal(r.denominator))
                self.assertLessEqual(Decimal(lo)/p.UNIT,expected)
                self.assertGreaterEqual(Decimal(hi)/p.UNIT,expected)

    def test_cancellation_and_majority(self):
        self.assertEqual(certificate([1,-1,0])["status"],"does-not-dominate")
        self.assertEqual(certificate([2,-1,0])["status"],"does-not-dominate")
        self.assertEqual(certificate([1,1,-2])["status"],"does-not-dominate")
        self.assertEqual(certificate([2,2,-1,0])["status"],"dominates")

    def test_late_negative(self):
        # Positive at 0,1,2; eventual negative remains conclusive.
        c=certificate([0.6]*20+[-0.9])
        self.assertEqual(c["status"],"does-not-dominate")
        self.assertEqual(c["proof"]["certificate"],"negative_largest_uncancelled_term")
        self.assertEqual(c["proof"]["psi_at_positive_infinity"],"0")

    def test_non_tail_positive(self):
        # One big gain, one medium loss, and two small gains. At every r
        # the big gain alone exceeds the loss, yet a stricter case with
        # two medium losses needs interval bounds.
        c=certificate([4,1,1,1,-3,-3])
        self.assertEqual(c["status"],"dominates")
        self.assertEqual(c["proof"]["certificate"],"exact_outward_dyadic_interval_bounds")

    def test_vector_order_and_ties(self):
        a=certificate([2,1,-1,0,2]);b=certificate([2,0,-1,2,1])
        self.assertEqual(a,b)
        self.assertNotEqual(a["vector"],certificate([2,1,-1,2])["vector"])

    def test_random_small_no_false_proof(self):
        import random
        rng=random.Random(941)
        for _ in range(200):
            vals=[rng.randrange(-10,11)/7 for _ in range(7)]
            proof=p.exact_grouped(vector(vals))
            if proof["positive_all_nonnegative"]:
                for r in (0,.125,.5,1,2,3,8,32,64):
                    self.assertGreater(sum((1 if v>0 else -1)*abs(v)**r for v in vals if v),0)

    def test_tangency_not_strict(self):
        # (2**r-2)**2 is zero at r=1.
        c=certificate([4]+[1]*4+[-2]*4)
        self.assertEqual(c["status"],"does-not-dominate")
        self.assertEqual(c["proof"]["negative_witness_r"],1)

    def test_unresolved_budget_never_positive(self):
        from unittest.mock import patch
        with patch.object(p,"MAX_NODES",0):
            proof=p.exact_grouped(vector([4,1,1,1,-3,-3]))
        self.assertTrue(proof["proof_incomplete"])
        self.assertFalse(proof["positive_all_nonnegative"])
