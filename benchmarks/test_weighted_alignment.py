"""Regression tests for shared-minimum C/UM^2 alignment weighting."""
import tempfile
import unittest
from pathlib import Path

from benchmarks.weighted_alignment import (
    EVIDENCE, ESTIMATOR, MINIMUM, UNMAPPED, WEIGHTED,
    fraction, read_evidence, shared_minimum, weighted_scores, validate_evidence,
    weighted_difference,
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
        self.assertAlmostEqual(weighted_scores(c, .1)["ivanka"], 100 / (.1 * .1))
        self.assertIsNone(shared_minimum(c, {"iva": .2}))
        self.assertEqual(weighted_scores(c, None), {})
        # Zero UM is fail-closed (division by zero / founder policy pending).
        self.assertIsNone(shared_minimum(c, {**u, "iva": 0}))
        self.assertEqual(weighted_scores(c, 0), {})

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

    def test_gate_uses_weighted_difference_and_no_old_floor(self):
        def row(name, c, r, unmapped):
            return {"id": name, "input_sha256": "a"*64, "results": {
                "ivanka": {"status":"success", "score":c},
                "iva": {"status":"success", "score":r, EVIDENCE:evidence(unmapped)}}}
        # All positive S differences => pass.
        report = compare_cohort([row("a",200,100,100), row("b",101,100,100),
                                 row("c",110,100,990)], ("iva",), weighted=True)
        self.assertTrue(report["pass"])
        self.assertEqual(report["comparisons"]["iva"]["weighted_alignment_pairs"],3)
        # No arbitrary M=100 floor: same raw margin scales by UM only.
        report = compare_cohort([row("a",110,100,100)], ("iva",), weighted=True)
        self.assertTrue(report["pass"])
        self.assertAlmostEqual(report["per_case"][0][WEIGHTED]["ivanka"], 110 / (.1*.1))

    def test_zero_or_unavailable_um_fail_closed(self):
        def row(name, unmapped, evidence_present=True):
            arm = {"status":"success","score":100,"sha256":"a"*64}
            if evidence_present:
                arm[EVIDENCE] = evidence(unmapped)
            return {"id": name, "input_sha256": "a"*64, "results": {
                "ivanka": {"status":"success", "score":110},
                "iva": arm}}
        # Zero UM => unavailable/fail-closed.
        report = compare_cohort([row("a",0)], ("iva",), weighted=True)
        self.assertFalse(report["pass"])
        self.assertIn("a:weight_denominator_unavailable", report["errors"])
        # Missing evidence => unavailable/fail-closed.
        report = compare_cohort([row("b",100,False)], ("iva",), weighted=True)
        self.assertFalse(report["pass"])
        self.assertIn("b:weight_denominator_unavailable", report["errors"])

    def test_strict_all_r_is_not_replaced_by_finite_interval(self):
        # All r in [0,2] are positive, but the single greatest loss
        # dominates as r increases. No finite interval shortcut.
        def row(name, c, r):
            return {"id": name, "input_sha256": "a"*64, "results": {
                "ivanka": {"status":"success", "score":c},
                "iva": {"status":"success", "score":r, EVIDENCE:evidence(100)}}}
        rows = [row(str(i),100,90) for i in range(20)] + [row("loss",60,100)]
        report = compare_cohort(rows, ("iva",), weighted=True)
        proof = report["comparisons"]["iva"]["weighted_alignment_psi"]
        self.assertGreater(proof["psi0"],0)
        self.assertGreater(proof["psi1"],0)
        self.assertGreater(proof["psi2"],0)
        self.assertFalse(proof["positive_all_nonnegative"])
        self.assertFalse(report["pass"])
        self.assertEqual(report["per_case"][-1]["errors"], [])
        self.assertAlmostEqual(weighted_difference(60,100,.1), (60-100)/(.1*.1))

    def test_shared_um_applies_to_all_methods_including_px(self):
        c = {"ivanka": 120, "iva": 100, "remap": 150, "minia": 200}
        u = {"ivanka":.001, "iva":.25, "remap":.0001, "minia":.00001}
        m = shared_minimum(c,u)
        self.assertEqual(m,.25)  # only fixed rivals; ivanka/remap/minia excluded
        s = weighted_scores(c,m)
        self.assertAlmostEqual(s["ivanka"],120/(.25*.25))
        self.assertAlmostEqual(s["minia"],200/(.25*.25))
        self.assertAlmostEqual(weighted_difference(120,100,m), (120-100)/(.25*.25))

    def test_public_roundtrip_and_tamper(self):
        run = {"tools":["ivanka","iva","remap","minia"], "samples":[{"failures":[],
            "diagnostics": {t:{"covered_alignment_score":100} for t in
                            ["ivanka","iva","remap","minia"]},
            EVIDENCE: {"ivanka":evidence(1), "iva":evidence(100),
                       "remap":evidence(1), "minia":evidence(1)}}]}
        refresh_weighted(run)
        diag = run["samples"][0]["diagnostics"]
        for t in run["tools"]:
            self.assertAlmostEqual(diag[t][WEIGHTED], 100/(.1*.1))
            self.assertEqual(diag[t][MINIMUM],.1)
        self.assertEqual(diag["iva"][UNMAPPED],.1)
        check_weighted(run)
        diag["iva"][WEIGHTED] += 1
        with self.assertRaises(ValueError):
            check_weighted(run)
