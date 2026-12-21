"""The qualification catalogue is executable; only verified input can attest it."""
import ast
from fractions import Fraction
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from benchmarks import qualifications as q
from benchmarks.assembler_bench import exact_psi
from benchmarks.qualification_cli import evaluate
from benchmarks.qualification_dsl import (
    Advantage, Complete, Dominate, Input, Normalize, Panel, Pass,
    Q, RIVALS, ROSTER, Synthetic, Delta, Maximize,
    exact_fraction_from_text, exact_fraction_text, signed_power_mean,
)


def arm(**metrics):
    return {"status": "success", "metrics": metrics}


def complete_arms(**overrides):
    default = dict(covered_alignment=1000, hybrid_alignment=1000,
                   peak_ram=1000, retired_instructions=1000,
                   exact_coverage="0.5", likelihood=20, continuity=200,
                   kmer_precision="0.5", kmer_recall="0.5",
                   soft_clip_count=20, unmapped_to_covered_fraction="0.05")
    return {tool: arm(**(default | overrides.get(tool, {}))) for tool in ROSTER}


def row(name, arms):
    return {"id": name, "arms": arms}


def panel(*, physical=(), synthetic=(), rows=()):
    return Panel.parse({"physical": list(physical), "synthetic": list(synthetic),
                        "rows": list(rows)})


class Operators(unittest.TestCase):
    def test_exact_large_objective_and_tag_reporting(self):
        from benchmarks.performance_tag import _axis_report
        # A sum of normalized sample contributions can have thousands of
        # denominator digits even though every individual metric is small.
        # Use pairwise coprime denominators (Fermat numbers) for a compact
        # deterministic regression independent of the live evidence.
        values = [Fraction(1, (1 << (1 << n)) + 1) for n in range(15)]
        names = tuple(str(n) for n in range(len(values)))
        observed = panel(synthetic=names)
        expected = sum(values, Fraction()) / len(values)
        before_limit = sys.get_int_max_str_digits()
        result = Maximize(Delta("fixture", lambda row, rival: values[int(row.id)])).evaluate(observed)
        self.assertGreater(len(result["value_exact"]), 4300)
        self.assertEqual(exact_fraction_from_text(result["value_exact"]), expected)
        self.assertEqual(result["value"], float(expected))
        report = _axis_report([expected, -expected / 2], expected / 8, calibration="fixture")
        self.assertEqual(exact_fraction_from_text(report["mean_advantage_exact"]), expected / 4)
        self.assertEqual(exact_fraction_from_text(report["tolerance_exact"]), expected / 8)
        for value in (Fraction(0), Fraction(-3), Fraction(-19, 20), expected, -expected):
            self.assertEqual(exact_fraction_from_text(exact_fraction_text(value)), value)
        self.assertEqual(exact_fraction_text(Fraction(-19, 20)), "-19/20")
        self.assertEqual(sys.get_int_max_str_digits(), before_limit)

    def test_catalogue_parses_as_python_and_executes_all_names(self):
        source = Path(q.__file__).read_text()
        ast.parse(source)
        self.assertEqual(list(q.CATALOGUE), [
            "QA0", "QA+", "QR0", "QR+", "QT0", "QT+", "QMET+", "QMET!"])
        good = complete_arms(ivanka=dict(
            covered_alignment=1100, hybrid_alignment=1100, peak_ram=900,
            retired_instructions=900, exact_coverage="0.6", likelihood=10,
            continuity=250, kmer_precision="0.6", kmer_recall="0.6",
            soft_clip_count=10))
        data = {"physical": ["p"], "synthetic": ["s"],
                "rows": [row("p", good), row("s", good)]}
        reports = evaluate(data, q.CATALOGUE)
        for name, report in reports.items():
            self.assertTrue(Complete(report), name)
            if name == "QMET!":
                self.assertEqual(report["status"], "objective")
                # Synthetic: all eight advantages won. Physical: seven won and the
                # known-truth alignment tied at 0. W = 19/20 on both rows.
                self.assertEqual(report["value_exact"], "57/64")
                self.assertFalse(Pass(report))
            else:
                self.assertTrue(Pass(report), name)

    def test_normalize_including_candidate_and_preference(self):
        r = panel(physical=("p",), rows=(row("p", complete_arms(
            ivanka={"likelihood": 15}, iva={"likelihood": 10},
            abyss={"likelihood": 30})),)).rows[0]
        metric = Normalize(q.Likelihood)
        self.assertEqual(metric.get(r, "iva"), 1)
        self.assertEqual(metric.get(r, "abyss"), 0)
        self.assertEqual(metric.get(r, "ivanka"), Fraction(3, 4))
        self.assertEqual(Advantage(metric).get(r, "iva"), Fraction(-1, 4))
        self.assertEqual(Advantage(metric).get(r, "abyss"), Fraction(3, 4))
        self.assertEqual(Normalize(q.Alignment).get(r, "ivanka"), 1)
        self.assertEqual(Advantage(Normalize(q.Alignment)).get(r, "iva"), 0)

    def test_normalize_available_roster_and_no_pair_fallback(self):
        arms = complete_arms()
        del arms["velvet"]["metrics"]["likelihood"]
        r = panel(physical=("p",), rows=(row("p", arms),)).rows[0]
        self.assertEqual(Normalize(q.Likelihood).get(r, "iva"), 1)
        self.assertEqual(q.MAG.get(r, "iva"), 0)
        self.assertIsNone(Normalize(q.Likelihood).get(r, "velvet"))
        self.assertIsNone(q.MAG.get(r, "velvet"))

    def test_weight_and_legacy_physical_scale(self):
        r = panel(physical=("p",), rows=(row("p", complete_arms(
            ivanka={"covered_alignment": 1250, "unmapped_to_covered_fraction": 0},
            iva={"unmapped_to_covered_fraction": "0.2"},
            abyss={"unmapped_to_covered_fraction": "0.1"},
            **{a: {"unmapped_to_covered_fraction": "0.3"}
               for a in RIVALS if a not in ("iva", "abyss")})),)).rows[0]
        self.assertEqual(r.weight, Fraction(9, 10))
        self.assertEqual(Advantage(q.PhysicalAlign).get(r, "iva"), Fraction(9, 50))
        arms = complete_arms()
        del arms["iva"]["metrics"]["unmapped_to_covered_fraction"]
        missing = panel(physical=("p",), rows=(row("p", arms),)).rows[0]
        self.assertIsNone(missing.weight)

    def test_physical_align_matches_legacy_weighted_formula(self):
        from benchmarks.weighted_alignment import shared_minimum, weighted_scores
        arms = complete_arms(
            ivanka={"covered_alignment": 1250, "unmapped_to_covered_fraction": 0},
            iva={"unmapped_to_covered_fraction": "0.2"},
            abyss={"unmapped_to_covered_fraction": "0.1"},
            **{a: {"unmapped_to_covered_fraction": "0.3"}
               for a in RIVALS if a not in ("iva", "abyss")})
        r = panel(physical=("p",), rows=(row("p", arms),)).rows[0]
        covered = {t: arms[t]["metrics"]["covered_alignment"] for t in ROSTER}
        unmapped = {t: float(arms[t]["metrics"]["unmapped_to_covered_fraction"])
                    for t in RIVALS}
        minimum = shared_minimum(covered, unmapped)
        self.assertEqual(minimum, 0.1)
        self.assertEqual(r.weight, Fraction(9, 10))
        legacy = weighted_scores(covered, minimum)
        for tool in ROSTER:
            self.assertAlmostEqual(float(q.PhysicalAlign.get(r, tool)), legacy[tool])
        # A genuine zero minimum is valid: Q=C/M, and M includes the candidate.
        arms["abyss"]["metrics"]["unmapped_to_covered_fraction"] = 0
        r = panel(physical=("p",), rows=(row("p", arms),)).rows[0]
        self.assertEqual(r.weight, 1)
        self.assertEqual(q.PhysicalAlign.get(r, "iva"), Fraction(4, 5))
        # A missing fraction on an observed rival makes the shared weight unavailable.
        del arms["iva"]["metrics"]["unmapped_to_covered_fraction"]
        r = panel(physical=("p",), rows=(row("p", arms),)).rows[0]
        self.assertIsNone(r.weight)
        self.assertIsNone(q.PhysicalAlign.get(r, "ivanka"))

    def test_signed_moments_exact(self):
        values = [Fraction(1, 3), Fraction(-1, 5), Fraction(0)]
        self.assertEqual(signed_power_mean(0, values), 0)
        self.assertEqual(signed_power_mean(1, values), Fraction(2, 45))
        self.assertEqual(signed_power_mean(2, values), Fraction(16, 675))

    def test_magnitude_and_extra(self):
        arms = complete_arms(ivanka={"likelihood": 19, "exact_coverage": "0.51"},
                             abyss={"likelihood": 40, "exact_coverage": "0.9"})
        r = panel(physical=("p",), rows=(row("p", arms),)).rows[0]
        # Two of the six scored advantages (k-mer precision is not scored;
        # the physical known-truth alignment is a tie at 0).
        self.assertEqual(q.MAG_EXTRA.get(r, "iva"), Fraction(19, 20) * (Fraction(1, 21) + Fraction(1, 40)) / 8)
        # 1/21 of the likelihood range plus 1/40 of the coverage range.
        self.assertEqual(q.MAG.get(r, "iva"),
                         Fraction(19, 20) * (Fraction(1, 21) + Fraction(1, 40)) / 6)
        # A k-mer precision difference alone moves neither score.
        arms["ivanka"]["metrics"]["kmer_precision"] = "0.01"
        r = panel(physical=("p",), rows=(row("p", arms),)).rows[0]
        self.assertEqual(q.MAG_EXTRA.get(r, "iva"), Fraction(19, 20) * (Fraction(1, 21) + Fraction(1, 40)) / 8)
        self.assertEqual(len(q.VAR), 6)

    def test_extra_resources_do_not_change_quality_gate(self):
        arms = complete_arms(ivanka={"peak_ram": 500, "retired_instructions": 500})
        r = panel(physical=("p",), rows=(row("p", arms),)).rows[0]
        self.assertEqual(q.MAG.get(r, "iva"), 0)
        self.assertEqual(q.MAG_EXTRA.get(r, "iva"), Fraction(19, 80))
        del arms["iva"]["metrics"]["peak_ram"]
        r = panel(physical=("p",), rows=(row("p", arms),)).rows[0]
        self.assertEqual(q.MAG.get(r, "iva"), 0)
        self.assertIsNone(q.MAG_EXTRA.get(r, "iva"))


class QualificationTests(unittest.TestCase):
    def test_qa0_new_worst_floor_and_no_physical_floor(self):
        for value, expected in [(930, False), (931, True)]:
            arms = complete_arms(ivanka={"hybrid_alignment": value},
                                 **{a: {"hybrid_alignment": 980}
                                    for a in RIVALS if a != "iva"})
            p = panel(physical=("p",), synthetic=("s",),
                      rows=(row("p", complete_arms(ivanka={"hybrid_alignment": 0})),
                            row("s", arms)))
            self.assertEqual(Pass(q.QA0.evaluate(p)), expected)
        # When rivals disagree, the 90%-of-best threshold is binding.
        arms = complete_arms(ivanka={"hybrid_alignment": 900},
                             abyss={"hybrid_alignment": 400})
        self.assertTrue(Pass(q.QA0.evaluate(panel(
            synthetic=("s",), rows=(row("s", arms),)))))

    def test_physical_weighted_has_no_alignment_floor(self):
        # No 0.10 (or other) per-sample alignment floor: every weighted
        # score here is below 0.10, and a strictly positive candidate
        # advantage still passes the physical dominance qualification.
        arms = complete_arms(
            ivanka={"covered_alignment": 9, "unmapped_to_covered_fraction": 0},
            **{a: {"covered_alignment": 8, "unmapped_to_covered_fraction": 0}
               for a in RIVALS})
        p = panel(physical=("p",), rows=(row("p", arms),))
        r = p.rows[0]
        self.assertEqual(r.weight, 1)
        self.assertEqual(q.PhysicalAlign.get(r, "ivanka"), Fraction(9, 100))
        self.assertEqual(q.Advantage(q.PhysicalAlign).get(r, "iva"), Fraction(1, 100))
        self.assertTrue(Pass(q.QA_PHYSICAL.evaluate(p)))

    def test_both_resource_floors_have_exact_boundaries(self):
        for resource, qualification in (("peak_ram", q.QR0),
                                        ("retired_instructions", q.QT0)):
            for n, ok in ((1050, True), (1051, False)):
                p = panel(physical=("p",), rows=(row("p", complete_arms(
                    ivanka={resource: n})),))
                self.assertEqual(Pass(qualification.evaluate(p)), ok)
            for n, ok in ((1000, True), (1001, False)):
                p = panel(physical=("p",), rows=(row("p", complete_arms(
                    ivanka={resource: n}, iva={resource: 700},
                    abyss={resource: 1500})),))
                self.assertEqual(Pass(qualification.evaluate(p)), ok)

    def resource_pass(self, qualification, scope, **arms):
        p = panel(**{scope: ("s",)}, rows=(row("s", complete_arms(**arms)),))
        report = qualification.evaluate(p)
        self.assertTrue(Complete(report))
        return Pass(report)

    def test_resource_checks_compare_cost_per_share_of_best(self):
        # Founder decision 2026-12-20: cost / (share of the best output).
        resources = (("peak_ram", q.QR0), ("retired_instructions", q.QT0))
        for resource, qualification in resources:
            for scope, key in (("synthetic", "hybrid_alignment"),
                               ("physical", "covered_alignment")):
                def ok(**arms):
                    return self.resource_pass(qualification, scope, **arms)  # noqa: B023
                # A near-empty cheap rival (1 point of 1000) costs 700 * 1000
                # adjusted, so it sets no tight bound: the limit is 1000 / 0.70.
                near_empty = {resource: 700, key: 1}
                self.assertTrue(ok(ivanka={resource: 1428}, iva=near_empty))
                self.assertFalse(ok(ivanka={resource: 1429}, iva=near_empty))
                # Zero output counts as one point: finite, and the sample stays.
                self.assertTrue(ok(ivanka={resource: 1428}, iva={resource: 700, key: 0}))
                # Ivanka pays for its own lower output: half the best doubles its cost.
                self.assertTrue(ok(ivanka={resource: 525, key: 500}))
                self.assertFalse(ok(ivanka={resource: 526, key: 500}))
        # Physical shares also count likelihood and unclipped bases; synthetic
        # shares use only the known-truth alignment.
        for resource, qualification in resources:
            for factor in ({"likelihood": 40}, {"soft_clip_count": 510}):
                def ok(scope, n, **extra):
                    return self.resource_pass(qualification, scope,  # noqa: B023
                                              ivanka={resource: n} | factor, **extra)  # noqa: B023
                self.assertTrue(ok("physical", 525))
                self.assertFalse(ok("physical", 526))
                self.assertTrue(ok("synthetic", 1050))
                # A factor missing for any arm is left out for every arm of
                # that sample; the sample is still measured.
                missing = {key: None for key in factor}
                self.assertTrue(ok("physical", 1050, velvet=missing))
                self.assertFalse(ok("physical", 1051, velvet=missing))
        # Dominance: the near-empty rival no longer wins on raw cost.
        arms = complete_arms(ivanka={"retired_instructions": 999},
                             iva={"retired_instructions": 700, "hybrid_alignment": 1})
        self.assertTrue(Pass(q.QT_PLUS.evaluate(panel(
            synthetic=("s",), rows=(row("s", arms),)))))

    def test_missing_rival_floor_vs_resource_row(self):
        # Equal hybrid alignment keeps every scored diagnostic a tie, including
        # the known-truth alignment advantage.
        arms = complete_arms(ivanka={"hybrid_alignment": 1000, "peak_ram": 900})
        del arms["velvet"]
        p = panel(synthetic=("s",), rows=(row("s", arms),))
        report = q.QA0.evaluate(p)
        self.assertTrue(Pass(report))
        self.assertFalse(Complete(report))
        for qualification in (q.QR0, q.QR_PLUS, q.QT0, q.QT_PLUS):
            report = qualification.evaluate(p)
            self.assertTrue(Pass(report))
            self.assertFalse(Complete(report))
        report = q.QMET_PLUS.evaluate(p)
        self.assertEqual(report["status"], "fail")  # observed ties, not strict wins
        self.assertFalse(Complete(report))

    def test_expected_missing_sample_never_looks_complete(self):
        p = panel(synthetic=("s", "missing"), rows=(row("s", complete_arms()),))
        report = q.QA0.evaluate(p)
        self.assertTrue(Pass(report))
        self.assertFalse(Complete(report))
        self.assertEqual(report["checks"][0]["missing_samples"], ["missing"])

    def test_candidate_failure_not_win_and_objective_not_boolean(self):
        arms = complete_arms()
        arms["ivanka"] = {"status": "failed"}
        p = panel(physical=("p",), synthetic=("s",),
                  rows=(row("p", arms), row("s", arms)))
        for name, qualification in q.CATALOGUE.items():
            report = qualification.evaluate(p)
            self.assertFalse(Complete(report))
            if name == "QMET!":
                self.assertEqual(report["status"], "unmeasured")
                self.assertIsNone(report["value"])
                self.assertEqual(report["candidate_failures"], ["p", "s"])
            else:
                self.assertTrue(Pass(report))  # no measured numeric counterexample
        p = panel(synthetic=("s",), rows=(row("s", {"ivanka": {"status": "failed"}}),))
        self.assertTrue(Pass(q.QA0.evaluate(p)))

    def test_dominance_not_pooled_across_rivals_or_alignment_cohorts(self):
        arms = complete_arms(ivanka={"hybrid_alignment": 1200},
                             velvet={"hybrid_alignment": 1300})
        p = panel(synthetic=("s",), rows=(row("s", arms),))
        result = Q(Dominate(Advantage(q.Alignment))).evaluate(p)["checks"][0]
        self.assertEqual(result["status"], "fail")
        self.assertEqual(result["comparisons"]["velvet"]["status"], "fail")
        self.assertEqual(result["comparisons"]["iva"]["status"], "pass")
        p = panel(physical=("p",), synthetic=("s",),
                  rows=(row("p", complete_arms(ivanka={"covered_alignment": 2000})),
                        row("s", complete_arms(ivanka={"hybrid_alignment": 999}))))
        self.assertEqual(q.QA_PLUS.evaluate(p)["status"], "fail")

    def test_r1_not_r0_and_unresolved_proof_not_pass(self):
        def run(differences):
            rows = tuple(row(str(i), complete_arms(ivanka={
                "hybrid_alignment": 1000 + d})) for i, d in enumerate(differences))
            p = panel(synthetic=tuple(r["id"] for r in rows), rows=rows)
            return Q(Dominate(Advantage(q.Alignment), over=Synthetic)).evaluate(p)
        r = run([100, -2, -2])
        self.assertTrue(Pass(r))
        proof = r["checks"][0]["comparisons"]["iva"]["proof"]
        self.assertEqual(proof["minimum_exponent"], 1)
        self.assertLess(proof["psi0"], 0)
        self.assertFalse(Pass(run([2, -1, -1])))
        self.assertTrue(Pass(run([4, 1, 1, 1, -3, -3])))
        with patch.object(exact_psi, "MAX_NODES", 0):
            self.assertEqual(run([4, 1, 1, 1, -3, -3])["status"], "unresolved")

    def test_resource_dominance_pools_cohorts(self):
        p = panel(physical=("p",), synthetic=("s",),
                  rows=(row("p", complete_arms(ivanka={"peak_ram": 1001})),
                        row("s", complete_arms(ivanka={"peak_ram": 900}))))
        self.assertTrue(Pass(q.QR_PLUS.evaluate(p)))

    def test_invalid_inputs_and_types_fail_closed(self):
        for key, value in (("peak_ram", 0), ("retired_instructions", "1.5"),
                           ("kmer_precision", 1.1), ("likelihood", "NaN"),
                           ("hybrid_alignment", True), ("nonsense", 3)):
            with self.assertRaises(ValueError):
                panel(physical=("p",), rows=(row("p", {
                    "ivanka": arm(**{key: value})}),))
        with self.assertRaises(ValueError):
            panel(physical=("p",), synthetic=("p",))
        with self.assertRaises(ValueError):
            panel(physical=("p",), rows=(row("unexpected", {}),))
        with self.assertRaises(TypeError):
            Dominate(Input("covered_alignment"))
        with self.assertRaises(TypeError):
            Q(*q.QA0.expressions, *q.QMET_MAX.expressions)

    def test_cli_outputs_explicit_nonattestation(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "panel.json"
            path.write_text(json.dumps({"physical": [], "synthetic": ["s"],
                                        "rows": [row("s", complete_arms())]}))
            proc = subprocess.run([sys.executable, "-m", "benchmarks.qualification_cli",
                                   str(path), "--qualification", "QA0"],
                                  check=True, text=True, capture_output=True)
            result = json.loads(proc.stdout)
            self.assertFalse(result["qualification_claim"])
            self.assertEqual(result["evidence_authentication"],
                             "not_performed_by_this_evaluator")
            self.assertTrue(Pass(result["results"]["QA0"]))


if __name__ == "__main__":
    unittest.main()
