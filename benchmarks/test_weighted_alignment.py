"""Regression tests for independent shared-minimum alignment weights."""
import tempfile
import unittest
from pathlib import Path

from benchmarks.weighted_alignment import (
    EVIDENCE, ESTIMATOR, MINIMUM, UNMAPPED, WEIGHTED,
    fraction, read_evidence, shared_minimum, weighted_scores, validate_evidence,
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
        self.assertAlmostEqual(weighted_scores(c, .1)["ivanka"], 10000)
        self.assertIsNone(shared_minimum(c, {"iva": .2}))
        self.assertEqual(weighted_scores(c, 0), {})
        self.assertEqual(shared_minimum(c, {**u, "iva": 0}), 0)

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
        report = compare_cohort([row("a",110,100,100), row("b",101,100,100),
                                 row("c",10,100,500)], ("iva",), weighted=True)
        self.assertTrue(report["pass"])
        self.assertEqual(report["comparisons"]["iva"]["weighted_alignment_pairs"],3)
        report = compare_cohort([row("a",110,100,0)], ("iva",), weighted=True)
        self.assertIn("a:zero_weight_denominator", report["errors"])

    def test_public_roundtrip_and_tamper(self):
        run = {"tools":["ivanka","iva","remap","minia"], "samples":[{"failures":[],
            "diagnostics": {t:{"covered_alignment_score":100} for t in
                            ["ivanka","iva","remap","minia"]},
            EVIDENCE: {"ivanka":evidence(1), "iva":evidence(100),
                       "remap":evidence(1), "minia":evidence(1)}}]}
        refresh_weighted(run)
        diag = run["samples"][0]["diagnostics"]
        for t in run["tools"]:
            self.assertAlmostEqual(diag[t][WEIGHTED],10000)
            self.assertEqual(diag[t][MINIMUM],.1)
        self.assertEqual(diag["iva"][UNMAPPED],.1)
        check_weighted(run)
        diag["iva"][WEIGHTED] += 1
        with self.assertRaises(ValueError):
            check_weighted(run)
