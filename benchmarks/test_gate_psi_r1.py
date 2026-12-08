"""Founder 2026-12-08: strict PSI on [1,infinity), not a majority vote."""
import math
import random
import unittest
from unittest.mock import patch

from benchmarks.assembler_bench import exact_psi
from benchmarks.psi_acceptance import certified_gate, summarize, summarize_gate
from benchmarks.expanded.gate_metrics import compare_cohort


class GatePsiR1(unittest.TestCase):
    def test_majority_loss_but_strict_magnitude_dominance(self):
        d = [5000, -10, -10]
        proof = summarize_gate(d)
        self.assertTrue(certified_gate(proof))
        self.assertLess(proof["psi0"], 0)
        self.assertEqual(proof["minimum_exponent"], 1)
        self.assertEqual(proof["certificate"], "exact_nonnegative_weighted_tails")
        self.assertNotIn("positive_all_nonnegative", proof)
        self.assertFalse(summarize(d)["positive_all_nonnegative"])

    def test_zero_mean_and_cancellation_never_pass(self):
        for values in ([2,-1,-1], [0,0], [1,-1,0], [1,-2,-3]):
            self.assertFalse(certified_gate(summarize_gate(values)))
        self.assertEqual(summarize_gate([2,-1,-1])["negative_witness_r"], 1)
        self.assertEqual(summarize_gate([1,-1,0])["zeros_r_ge_1"], "R>=1")

    def test_root_below_one_does_not_block(self):
        self.assertTrue(certified_gate(summarize_gate([4,-1,-1])))
        self.assertFalse(summarize([4,-1,-1])["positive_all_nonnegative"])

    def test_tangent_at_boundary_and_interior(self):
        self.assertFalse(certified_gate(summarize_gate([4]+[1]*4+[-2]*4)))
        # (2^r-4)^2 is zero at r=2.
        self.assertFalse(certified_gate(summarize_gate([4]+[1]*16+[-2]*8)))
        # (2^r-3)^2 is zero at log_2(3), strictly inside the domain.
        self.assertFalse(certified_gate(summarize_gate([4]+[1]*9+[-2]*6)))

    def test_positive_mean_and_square_but_negative_tail(self):
        proof = summarize_gate([.6]*20+[-.9])
        self.assertGreater(proof["psi1"],0)
        self.assertGreater(proof["psi2"],0)
        self.assertFalse(certified_gate(proof))
        self.assertEqual(proof["certificate"], "negative_largest_uncancelled_term")

    def test_non_tail_positive_and_unresolved(self):
        # Positive for r>=1 but weighted cumulative tail at magnitude 3
        # is negative; certify via the independent interval method.
        values = [4, 1, 1, 1, -3, -3]
        proof = summarize_gate(values)
        self.assertTrue(certified_gate(proof))
        self.assertEqual(proof["certificate"],"exact_outward_dyadic_interval_bounds")
        with patch.object(exact_psi,"MAX_NODES",0):
            proof = summarize_gate(values)
        self.assertTrue(proof["proof_incomplete"])
        self.assertFalse(certified_gate(proof))

    def test_domain_and_malformed_proof_refused(self):
        proof = summarize_gate([2, -1])
        for changes in ({"minimum_exponent":0}, {"minimum_exponent":True},
                        {"proof_incomplete":True},{"negative_witness_r":1},
                        {"psi1":0},{"psi1":"1"},{"psi1":float("inf")},
                        {"zeros_r_ge_1":[1]}):
            self.assertFalse(certified_gate({**proof, **changes}))
        self.assertFalse(certified_gate(summarize([2,2,-1])))
        for values in ([], [float("nan")], [float("inf")], [True]):
            with self.assertRaises(ValueError):
                summarize_gate(values)

    def test_random_certificates_never_false_positive_at_sampled_points(self):
        rng = random.Random(617)
        for _ in range(200):
            ds = [rng.randrange(-30,31)/30 for _ in range(9)]
            proof = summarize_gate(ds)
            if certified_gate(proof):
                for r in (1,1.125,1.5,2,3,8,32,64,128):
                    self.assertGreater(math.fsum(math.copysign(abs(v)**r,v) for v in ds),0)

    def test_alignment_ram_and_historical_boundary(self):
        # P1 alignment and complete RAM rows: majority loses but gains
        # outweigh losses. All unchanged individual floors hold.
        def arm(score, rss):
            return {"status":"success","score":score,
                    "peak_sampled_rss_bytes":rss,
                    "ram_origin":"whole_container_sampled_rss_bytes"}
        rows = [{"id":str(i),"results":{"ivanka":arm(1000+d,1000-d),
                                        "iva":arm(1000,1000)}}
                for i,d in enumerate((100,-10,-10))]
        report = compare_cohort(rows, ("iva",), p1=True)
        self.assertTrue(report["pass"])
        self.assertEqual(report["psi_minimum_exponent"],1)
        for axis in ("score","ram"):
            self.assertTrue(certified_gate(report["comparisons"]["iva"][axis+"_psi"]))
        old = compare_cohort(rows, ("iva",), p1=True,historical_psi=True)
        self.assertFalse(old["pass"])
        self.assertEqual(old["psi_minimum_exponent"],0)

    def test_floor_still_blocks_despite_dominance(self):
        rows = [{"id":str(i),"results":{"ivanka":{"status":"success","score":1000+d},
                                        "iva":{"status":"success","score":1000}}}
                for i,d in enumerate((1000,-101,-1))]
        report=compare_cohort(rows,("iva",),p1=True)
        self.assertTrue(certified_gate(report["comparisons"]["iva"]["score_psi"]))
        self.assertIn("1:ivanka_below_90pct_best_competitor",report["errors"])
        self.assertFalse(report["pass"])
