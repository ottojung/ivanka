"""Regression tests for independent shared-minimum alignment weights."""
import tempfile
import unittest
from pathlib import Path

from benchmarks.weighted_alignment import (
    EVIDENCE, ESTIMATOR, MINIMUM, UNMAPPED, WEIGHTED,
    fraction, read_evidence, shared_minimum, weighted_scores, validate_evidence,
    sample_scale, weighted_difference,
)
from benchmarks.expanded.gate_metrics import compare_cohort
from benchmarks.assembler_bench.uncovered_publication import refresh_weighted
from benchmarks.assembler_bench.public_validation import check_weighted


def evidence(unmapped=100, low=0, total=1000):
    return dict(method=ESTIMATOR, raw_reads=1000, unmapped_reads=unmapped,
                total_q15_depth=total, low_q15_depth=low,
                **{k: "a"*64 for k in ("image_sha256", "input_sha256",
                   "conseq_sha256", "nuc_sha256", "remap_counts_sha256")})


class WeightedAlignmentTests(unittest.TestCase):
    def test_estimate(self):
        self.assertAlmostEqual(fraction(evidence(100, 200)), .28)
        self.assertEqual(fraction(evidence(0, 0)), 0)
        self.assertEqual(fraction(evidence(0, 0, 0)), 1)
        with self.assertRaises(ValueError):
            fraction(evidence(1001))
        with self.assertRaises(ValueError):
            validate_evidence(evidence(), image="b"*64)

    def test_roster_and_missingness(self):
        c = dict(ivanka=100, iva=90, abyss=80, remap=200, minia=200)
        u = dict(ivanka=.001, iva=.2, abyss=.1, remap=.0001, minia=.00001)
        self.assertEqual(shared_minimum(c, u), .1)
        self.assertAlmostEqual(weighted_scores(c, .1)["ivanka"], .45)
        self.assertEqual(sample_scale(c), 200)
        self.assertEqual(sample_scale({"iva": 25}), 100)
        self.assertIsNone(shared_minimum(c, {"iva": .2}))
        self.assertEqual(weighted_scores(c, 0)["ivanka"], .5)
        self.assertEqual(weighted_scores(c, 1)["ivanka"], 0)
        self.assertEqual(weighted_scores(c, None), {})
        self.assertEqual(shared_minimum(c, {**u, "iva": 0}), 0)

    def test_weighted_psi_accepts_zero_minimum(self):
        # A genuine zero shared minimum is valid: Q=(1-UM)*C/M is then C/M.
        # It must not be rejected or reinterpreted as an inverse-square score.
        from benchmarks.assembler_bench import psi_matrix
        rows = []
        for name, c in (("a", 120), ("b", 80)):
            rows.append({"id": name, "results": {
                "ivanka": {"status": "success", "diagnostics": {
                    "covered_alignment_score": c,
                    "weighted_covered_alignment_score": c / 120,
                    "minimum_unmapped_to_covered_fraction": 0}},
                "iva": {"status": "success", "diagnostics": {
                    "covered_alignment_score": c - 20,
                    "weighted_covered_alignment_score": (c - 20) / 120,
                    "minimum_unmapped_to_covered_fraction": 0}}}})
        entry = psi_matrix._entry(
            rows, "ivanka", "iva",
            "diagnostic:weighted_covered_alignment_score:higher", len(rows), True)
        self.assertEqual(entry["status"], "dominates")
        self.assertEqual(entry["paired"], len(rows))
        self.assertEqual(entry["observed"]["gains"], len(rows))
        # Row a scales by 120; row b keeps the 100-point floor.
        self.assertAlmostEqual(entry["observed"]["mean_delta"], (1 / 6 + 1 / 5) / 2)
        self.assertTrue(entry["proof"]["positive_all_nonnegative"])

    def test_readback_deduplicates_overlaps_and_respects_cutoff(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            (p/"nuc.csv").write_text("seed,q-cutoff,query.nuc.pos,coverage\n"
                                   "s,15,1,99\ns,15,1,98\ns,15,2,100\n"
                                   "s,20,3,99\nother,15,1,200\n")
            (p/"remap_counts.csv").write_text("type,count\nraw,1000\nunmapped,100\n")
            proof = read_evidence(p, image="a"*64, input_sha256="a"*64,
                                  final_sha256="a"*64)
            self.assertEqual((proof["total_q15_depth"], proof["low_q15_depth"]), (399,99))
            self.assertAlmostEqual(fraction(proof), .1+.9*99/399)

    def test_gate_uses_weighted_difference_and_no_old_cap(self):
        def row(name, c, r, unmapped):
            return {"id": name, "input_sha256": "a"*64, "results": {
                "ivanka": {"status":"success", "score":c},
                "iva": {"status":"success", "score":r, EVIDENCE:evidence(unmapped)}}}
        report = compare_cohort([row("a",200,100,100), row("b",101,100,100),
                                 row("c",10,100,990)], ("iva",), weighted=True)
        self.assertTrue(report["pass"])
        self.assertEqual(report["comparisons"]["iva"]["weighted_alignment_pairs"],3)
        report = compare_cohort([row("a",110,100,0)], ("iva",), weighted=True)
        self.assertTrue(report["pass"])
        self.assertEqual(report["per_case"][0][WEIGHTED]["ivanka"], 1)
        report = compare_cohort([row("a",110,100,1000)], ("iva",), weighted=True)
        self.assertFalse(report["pass"])
        self.assertEqual(report["comparisons"]["iva"]["weighted_alignment_psi"]["ties"], 1)

    def test_strict_all_r_is_not_replaced_by_finite_interval(self):
        # All r in [0,2] are positive, but the single greatest loss
        # dominates as r increases. No new floor or finite interval.
        def row(name, c, r):
            return {"id": name, "input_sha256": "a"*64, "results": {
                "ivanka": {"status":"success", "score":c},
                "iva": {"status":"success", "score":r, EVIDENCE:evidence(0)}}}
        rows = [row(str(i),100,90) for i in range(20)] + [row("loss",60,100)]
        report = compare_cohort(rows, ("iva",), weighted=True)
        proof = report["comparisons"]["iva"]["weighted_alignment_psi"]
        self.assertGreater(proof["psi0"],0)
        self.assertGreater(proof["psi1"],0)
        self.assertGreater(proof["psi2"],0)
        self.assertFalse(proof["positive_all_r_ge_1"])
        self.assertEqual(proof["minimum_exponent"], 1)
        self.assertFalse(report["pass"])
        self.assertEqual(report["per_case"][-1]["errors"], [])
        self.assertAlmostEqual(weighted_difference(60,100,0,100), -.4)

    def test_scale_is_shared_including_nonqualifying_displayed_methods(self):
        c = {"ivanka": 120, "iva": 100, "remap": 150, "minia": 200}
        u = {"ivanka":0, "iva":.25, "remap":0, "minia":0}
        m = shared_minimum(c,u)
        self.assertEqual(m,.25)
        s = weighted_scores(c,m)
        self.assertAlmostEqual(s["ivanka"],.45)
        self.assertAlmostEqual(s["minia"],.75)
        self.assertAlmostEqual(weighted_difference(120,100,m,sample_scale(c)),.075)

    def test_public_roundtrip_and_tamper(self):
        run = {"tools":["ivanka","iva","remap","minia"], "samples":[{"failures":[],
            "diagnostics": {t:{"covered_alignment_score":100} for t in
                            ["ivanka","iva","remap","minia"]},
            EVIDENCE: {"ivanka":evidence(1), "iva":evidence(100),
                       "remap":evidence(1), "minia":evidence(1)}}]}
        refresh_weighted(run)
        diag = run["samples"][0]["diagnostics"]
        for t in run["tools"]:
            self.assertAlmostEqual(diag[t][WEIGHTED],.9)
            self.assertEqual(diag[t][MINIMUM],.1)
        self.assertEqual(diag["iva"][UNMAPPED],.1)
        check_weighted(run)
        diag["iva"][WEIGHTED] += 1
        with self.assertRaises(ValueError):
            check_weighted(run)
