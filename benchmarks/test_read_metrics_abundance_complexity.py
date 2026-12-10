"""Deterministic fixtures for the abundance fit-complexity diagnostics."""
from copy import deepcopy
from pathlib import Path
import unittest

from benchmarks import read_metrics_abundance_complexity as complexity
from benchmarks import read_metrics_abundance_mle as model
from benchmarks import read_metrics_kmer_support as kmer_support
from benchmarks import read_metrics_oracle as oracle
from benchmarks import read_metrics_stage_policy as stage
from benchmarks import read_metrics_wiring_fixtures as fixtures
from benchmarks.assembler_bench import metric_catalog_abundance_complexity as catalogue
from benchmarks.assembler_bench import metric_catalog_native as native_catalogue
from benchmarks.assembler_bench import public_metrics

SITE = Path(__file__).resolve().parents[1] / "site" / "bench"
QUAL = "I" * 10


def evaluate(contigs, pairs, cfg):
    return model.evaluate(
        contigs, pairs, cfg,
        cell_budget=model.DEFAULT_CELL_BUDGET,
        max_matrix_entries=model.DEFAULT_MAX_MATRIX_ENTRIES,
        folds=model.DEFAULT_FOLDS,
        max_iterations=model.DEFAULT_MAX_ITERATIONS,
        tolerance=model.DEFAULT_TOLERANCE,
    )


def pairs_for(genome):
    """Inward pairs at the fixture's 16-nt insert span."""
    return [((genome[i:i + 10], QUAL),
             (oracle.rc(genome[i + 6:i + 16]), QUAL))
            for i in range(len(genome) - 15)]


class AbundanceComplexityTests(unittest.TestCase):
    def setUp(self):
        (self.genome, self.cfg, self.pairs,
         self.v1) = fixtures.oracle_case(20261208)
        self.report = evaluate([self.genome], self.pairs, self.cfg)

    def record(self, complexity="default"):
        if complexity == "default":
            complexity = self.report
        record = {"status": "measured", "report": self.v1}
        if complexity is not None:
            record["abundance_complexity"] = complexity
        return record

    def values(self, report=None):
        return complexity.validate_report(self.report if report is None else report)

    def test_perfect_single_component(self):
        self.assertEqual(self.values(), {
            complexity.SUPPORT_SIZE: 1,
            complexity.EFFECTIVE_COMPONENTS: 1.0,
        })

    def test_reverse_complement_and_duplicate_contigs_collapse(self):
        report = evaluate(
            [self.genome, oracle.rc(self.genome), self.genome], self.pairs, self.cfg)
        self.assertEqual(report["components"], 1)
        self.assertEqual(self.values(report), {
            complexity.SUPPORT_SIZE: 1,
            complexity.EFFECTIVE_COMPONENTS: 1.0,
        })

    def test_extraneous_contig_does_not_increase_effective_support(self):
        report = evaluate([self.genome, "A" * 80], self.pairs, self.cfg)
        self.assertEqual(report["components"], 2)
        values = self.values(report)
        self.assertEqual(values[complexity.SUPPORT_SIZE], 1)
        self.assertGreaterEqual(values[complexity.EFFECTIVE_COMPONENTS], 1.0)
        self.assertLess(values[complexity.EFFECTIVE_COMPONENTS], 1.001)

    def test_two_variants_are_both_supported(self):
        variant = "".join(
            base if index % 10 else
            {"A": "C", "C": "G", "G": "T", "T": "A"}[base]
            for index, base in enumerate(self.genome))
        pairs = pairs_for(self.genome) + pairs_for(variant)
        report = evaluate([self.genome, variant], pairs, self.cfg)
        self.assertEqual(report["components"], 2)
        self.assertEqual(self.values(report), {
            complexity.SUPPORT_SIZE: 2,
            complexity.EFFECTIVE_COMPONENTS: 2.0,
        })

    def test_empty_assembly_is_a_measured_zero(self):
        report = evaluate([], self.pairs, self.cfg)
        self.assertEqual(report["components"], 0)
        self.assertEqual(report["fitted"]["status"], "no_components")
        self.assertEqual(self.values(report), {
            complexity.SUPPORT_SIZE: 0,
            complexity.EFFECTIVE_COMPONENTS: 0.0,
        })

    def test_no_pairs_is_missing_not_zero(self):
        report = evaluate([self.genome], [], self.cfg)
        self.assertEqual(report["pairs"], 0)
        self.assertEqual(self.values(report), {
            complexity.SUPPORT_SIZE: None,
            complexity.EFFECTIVE_COMPONENTS: None,
        })

    def test_low_depth_single_pair_still_measures(self):
        report = evaluate([self.genome], self.pairs[:1], self.cfg)
        self.assertEqual(report["pairs"], 1)
        self.assertEqual(self.values(report)[complexity.SUPPORT_SIZE], 1)

    def test_uncertified_fit_is_missing(self):
        uncertified = deepcopy(self.report)
        uncertified["fitted"]["converged"] = False
        self.assertEqual(self.values(uncertified), {
            complexity.SUPPORT_SIZE: None,
            complexity.EFFECTIVE_COMPONENTS: None,
        })
        loose = deepcopy(self.report)
        loose["fitted"]["gradient_gap_upper_bound_nats"] = 1.0
        self.assertEqual(self.values(loose), {
            complexity.SUPPORT_SIZE: None,
            complexity.EFFECTIVE_COMPONENTS: None,
        })

    def test_tampered_summaries_fail_closed(self):
        def tampered(change):
            report = deepcopy(self.report)
            change(report)
            return report

        fit = lambda report: report["fitted"]
        cases = [
            lambda r: fit(r).update(support_size=r["components"] + 1),
            lambda r: fit(r).update(support_size=True),
            lambda r: fit(r).update(support_size=0.0),
            lambda r: fit(r).update(weight_entropy=-1.0),
            lambda r: fit(r).update(effective_components=2.0),
            lambda r: fit(r).update(max_weight=0.0),
            lambda r: fit(r).update(max_weight=2.0),
            lambda r: fit(r).update(converged="yes"),
            lambda r: fit(r).update(gradient_gap_upper_bound_nats=-1.0),
            lambda r: fit(r).update(gradient_gap_upper_bound_nats=float("nan")),
            lambda r: r["config"].update(k=31.0),
            lambda r: r.update(qualification_claim=True),
            lambda r: r.update(noise_fitted=True),
            lambda r: r.update(pairs=r["pairs"] + 1),
            lambda r: r.update(schema="other"),
        ]
        for index, change in enumerate(cases):
            with self.subTest(index=index), self.assertRaises(ValueError):
                complexity.validate_report(tampered(change))
        with self.assertRaises(ValueError):
            complexity.validate_report([])

    def test_stage_mapping_shares_one_denominator(self):
        values = stage.abundance_complexity_values(
            {"covered": self.report, "uncovered": self.report})
        for name in stage.PRODUCTION_STAGES:
            self.assertEqual(values[name + "_" + complexity.SUPPORT_SIZE], 1)
        absent = stage.abundance_complexity_values(
            {"covered": None, "uncovered": self.report})
        self.assertIsNone(absent["covered_" + complexity.SUPPORT_SIZE])
        self.assertEqual(absent["uncovered_" + complexity.SUPPORT_SIZE], 1)
        short = evaluate([self.genome], self.pairs[:10], self.cfg)
        with self.assertRaises(ValueError):
            stage.abundance_complexity_values(
                {"covered": self.report, "uncovered": short})
        with self.assertRaises(ValueError):
            stage.abundance_complexity_values({"covered": self.report})
        with self.assertRaises(ValueError):
            stage.abundance_complexity_values(
                {"covered": self.report, "uncovered": None, "native": self.report})
        with self.assertRaises(ValueError):
            stage.abundance_complexity_values({})

    def test_snapshot_wiring_is_opt_in_and_additive(self):
        stages = {"covered": self.record(), "uncovered": self.record()}
        baseline = stage.snapshot_values(stages)
        self.assertFalse(any("abundance_fitted" in key for key in baseline))
        # Ignoring the diagnostic slot by default keeps every existing
        # snapshot mapping byte-identical.
        self.assertEqual(
            baseline,
            stage.snapshot_values(
                {"covered": self.record(None), "uncovered": self.record(None)}))
        wired = stage.snapshot_values(stages, include_abundance_complexity=True)
        expected = {
            name + "_" + key: value
            for name in stage.PRODUCTION_STAGES
            for key, value in ((complexity.SUPPORT_SIZE, 1),
                               (complexity.EFFECTIVE_COMPONENTS, 1.0))
        }
        self.assertEqual(
            {key: value for key, value in wired.items()
             if "abundance_fitted" in key}, expected)
        self.assertEqual(
            {key: value for key, value in wired.items()
             if "abundance_fitted" not in key}, baseline)
        self.assertEqual(
            stage.abundance_complexity_values(
                {name: self.report for name in stage.PRODUCTION_STAGES},
                reference_pairs=len(self.pairs)),
            expected)

    def test_snapshot_complexity_missing_is_not_zero(self):
        empty = evaluate([], self.pairs, self.cfg)
        uncertified = deepcopy(self.report)
        uncertified["fitted"]["converged"] = False
        values = stage.snapshot_values(
            {"covered": self.record(empty),
             "uncovered": self.record(uncertified)},
            include_abundance_complexity=True)
        self.assertEqual(values["covered_" + complexity.SUPPORT_SIZE], 0)
        self.assertEqual(
            values["covered_" + complexity.EFFECTIVE_COMPONENTS], 0.0)
        self.assertIsNone(values["uncovered_" + complexity.SUPPORT_SIZE])
        self.assertIsNone(
            values["uncovered_" + complexity.EFFECTIVE_COMPONENTS])
        absent = stage.snapshot_values(
            {"covered": self.record(None), "uncovered": self.record(None)},
            include_abundance_complexity=True)
        complexity_keys = {
            name + "_" + key
            for name in stage.PRODUCTION_STAGES for key in complexity.METRICS
        }
        self.assertEqual(set(absent) & complexity_keys, complexity_keys)
        self.assertTrue(all(absent[key] is None for key in complexity_keys))

    def test_no_pair_report_maps_missing(self):
        no_pairs = evaluate([self.genome], [], self.cfg)
        values = stage.abundance_complexity_values(
            {"covered": no_pairs, "uncovered": no_pairs})
        self.assertEqual(values, {
            name + "_" + key: None
            for name in stage.PRODUCTION_STAGES
            for key in complexity.METRICS
        })
        # A no-pair fit cannot describe the same sample as a measured one.
        with self.assertRaises(ValueError):
            stage.abundance_complexity_values(
                {"covered": no_pairs, "uncovered": no_pairs},
                reference_pairs=len(self.pairs))

    def test_snapshot_complexity_fails_closed(self):
        short = evaluate([self.genome], self.pairs[:10], self.cfg)
        with self.assertRaises(ValueError):
            stage.snapshot_values(
                {"covered": self.record(), "uncovered": self.record(short)},
                include_abundance_complexity=True)
        # Both stages agree with each other but not with the v1 final-stage
        # sample: the snapshot cross-check, not the mapping's own consistency
        # check, must refuse the comparison.
        with self.assertRaises(ValueError):
            stage.snapshot_values(
                {"covered": self.record(short), "uncovered": self.record(short)},
                include_abundance_complexity=True)
        unavailable = {"status": "unavailable", "report": None,
                       "abundance_complexity": self.report}
        with self.assertRaises(ValueError):
            stage.snapshot_values(
                {"covered": unavailable, "uncovered": self.record()},
                include_abundance_complexity=True)
        with self.assertRaises(ValueError):
            stage.abundance_complexity_values(
                {"covered": self.report, "uncovered": self.report},
                reference_pairs=True)
        with self.assertRaises(ValueError):
            stage.abundance_complexity_values(
                {"covered": self.report, "uncovered": self.report},
                reference_pairs=len(self.pairs) + 1)

    def test_native_mapping_is_opt_in_and_additive(self):
        record = self.record()
        baseline = stage.native_diagnostic_values(record)
        self.assertFalse(any("abundance_fitted" in key for key in baseline))
        # Ignoring the diagnostic slot by default keeps every existing
        # native mapping byte-identical, including for an unavailable record.
        self.assertEqual(
            baseline, stage.native_diagnostic_values(self.record(None)))
        unavailable = stage.native_diagnostic_values(
            {"status": "unavailable", "report": None})
        self.assertFalse(any("abundance_fitted" in key for key in unavailable))
        wired = stage.native_diagnostic_values(
            record, reference_pairs=len(self.pairs),
            include_abundance_complexity=True)
        expected = {
            "native_" + complexity.SUPPORT_SIZE: 1,
            "native_" + complexity.EFFECTIVE_COMPONENTS: 1.0,
        }
        self.assertEqual(
            {key: value for key, value in wired.items()
             if "abundance_fitted" in key}, expected)
        self.assertEqual(
            {key: value for key, value in wired.items()
             if "abundance_fitted" not in key}, baseline)
        # An absent artifact is missing, never zero.
        absent = stage.native_diagnostic_values(
            self.record(None), include_abundance_complexity=True)
        for key in complexity.METRICS:
            self.assertIsNone(absent["native_" + key])
        # The native catalogue and website describe the same keys, and the
        # signed catalogue stays disjoint.
        native_keys = {"native_" + key for key in complexity.METRICS}
        self.assertTrue(native_keys <= set(native_catalogue.catalog()))
        self.assertTrue(native_keys <= set(native_catalogue.explanations()))
        self.assertTrue(native_keys.isdisjoint(public_metrics.CATALOG))
        # The bare names must not leak into the signed catalogue either.
        self.assertTrue(set(complexity.METRICS).isdisjoint(public_metrics.CATALOG))
        site_text = (SITE / "metric_descriptions.js").read_text()
        for key in native_keys:
            # Both the technical array entry and the plain-language entry.
            self.assertIn(f'"{key}": [', site_text)
            self.assertIn(f"{key}:", site_text)

    def test_native_complexity_missing_is_not_zero_and_fails_closed(self):
        empty = evaluate([], self.pairs, self.cfg)
        uncertified = deepcopy(self.report)
        uncertified["fitted"]["converged"] = False
        measured_zero = stage.native_diagnostic_values(
            self.record(empty), include_abundance_complexity=True)
        self.assertEqual(measured_zero["native_" + complexity.SUPPORT_SIZE], 0)
        self.assertEqual(
            measured_zero["native_" + complexity.EFFECTIVE_COMPONENTS], 0.0)
        missing = stage.native_diagnostic_values(
            self.record(uncertified), include_abundance_complexity=True)
        for key in complexity.METRICS:
            self.assertIsNone(missing["native_" + key])
        no_pairs = evaluate([self.genome], [], self.cfg)
        v1_no_pairs = oracle.evaluate([self.genome], [], self.cfg)
        missing = stage.native_diagnostic_values(
            {"status": "measured", "report": v1_no_pairs,
             "abundance_complexity": no_pairs},
            include_abundance_complexity=True)
        for key in complexity.METRICS:
            self.assertIsNone(missing["native_" + key])
        # A no-pairs complexity report beside a measured native stage is a
        # different sample and is refused, exactly like the final stages.
        with self.assertRaises(ValueError):
            stage.native_diagnostic_values(
                self.record(no_pairs), include_abundance_complexity=True)
        # An unavailable record maps every requested key to missing, but must
        # not smuggle complexity evidence.
        unavailable = {"status": "unavailable", "report": None}
        absent = stage.native_diagnostic_values(
            unavailable, include_abundance_complexity=True)
        for key in complexity.METRICS:
            self.assertIsNone(absent["native_" + key])
        with self.assertRaises(ValueError):
            stage.native_diagnostic_values(
                {**unavailable, "abundance_complexity": self.report},
                include_abundance_complexity=True)
        # A complexity report on a different pair sample is refused, as is a
        # mistyped reference denominator.
        short = evaluate([self.genome], self.pairs[:10], self.cfg)
        with self.assertRaises(ValueError):
            stage.native_diagnostic_values(
                self.record(short), include_abundance_complexity=True)
        # The complexity denominator joins the shared set, so it is also
        # refused against an opted-in v2 family, not only against v1. The v2
        # report itself is valid on the full sample, so only the complexity
        # denominator can trigger the refusal.
        v2_full = kmer_support.evaluate([self.genome], self.pairs, self.cfg)
        with self.assertRaises(ValueError):
            stage.native_diagnostic_values(
                {**self.record(short), "v2": v2_full}, include_v2=True,
                include_abundance_complexity=True)
        with self.assertRaises(ValueError):
            stage.native_diagnostic_values(
                self.record(), reference_pairs=len(self.pairs) + 1,
                include_abundance_complexity=True)
        # A one-pair sample makes the strict int check distinguishable:
        # {1} == {True} in Python, so mere equality would accept a bool.
        one = self.pairs[:1]
        with self.assertRaises(ValueError):
            stage.native_diagnostic_values(
                {"status": "measured",
                 "report": oracle.evaluate([self.genome], one, self.cfg),
                 "abundance_complexity": evaluate([self.genome], one, self.cfg)},
                reference_pairs=True, include_abundance_complexity=True)

    def test_huge_entropy_fails_closed_with_value_error(self):
        tampered = deepcopy(self.report)
        tampered["fitted"]["weight_entropy"] = 1e308
        with self.assertRaises(ValueError):
            complexity.validate_report(tampered)

    def test_empty_uncertified_fit_is_missing_not_zero(self):
        report = evaluate([], self.pairs, self.cfg)
        report["fitted"]["converged"] = False
        self.assertEqual(self.values(report), {
            complexity.SUPPORT_SIZE: None,
            complexity.EFFECTIVE_COMPONENTS: None,
        })

    def test_status_and_budget_inconsistencies_fail_closed(self):
        def tampered(change):
            report = deepcopy(self.report)
            change(report)
            return report

        cases = [
            lambda r: r["fitted"].update(status="no_components"),
            lambda r: r.update(charged_cells=r["cell_budget"] + 1),
            lambda r: r.update(matrix_entries=r["pairs"] * r["components"] + 1),
            lambda r: r.update(cell_budget="large"),
        ]
        for index, change in enumerate(cases):
            with self.subTest(index=index), self.assertRaises(ValueError):
                complexity.validate_report(tampered(change))

    def test_founder_assembly_cases_stay_valid(self):
        # The diagnostic consumes one fit summary; these fixtures exercise the
        # named assembly shapes without redefining any evaluator behavior.
        genome = self.genome
        variant = genome[:20] + ("A" if genome[20] != "A" else "C") + genome[21:]
        cases = {
            "substitution": [variant],
            "deletion": [genome[:30] + genome[40:]],
            "false_join": [genome[:40] + genome[20:60]],
            "fragments": [genome[:30], genome[30:60], genome[60:]],
            "repeat": [genome, genome[:20]],
            "reverse_complement": [oracle.rc(genome)],
        }
        for name, contigs in cases.items():
            with self.subTest(name=name):
                report = evaluate(contigs, self.pairs, self.cfg)
                values = self.values(report)
                support = values[complexity.SUPPORT_SIZE]
                effective = values[complexity.EFFECTIVE_COMPONENTS]
                self.assertIsInstance(support, int)
                self.assertGreaterEqual(support, 1)
                self.assertLessEqual(support, report["components"])
                self.assertGreaterEqual(effective, 1.0)
                self.assertLessEqual(effective, report["components"] + 1e-9)
        foreign = pairs_for("".join(
            {"A": "C", "C": "G", "G": "T", "T": "A"}[base] for base in genome))
        unmapped = self.values(evaluate([genome], foreign, self.cfg))
        self.assertEqual(unmapped[complexity.SUPPORT_SIZE], 1)

    def test_stage_diagnostics_collects_complexity(self):
        from benchmarks import read_metrics_stage_diagnostics as diagnostics
        report = diagnostics.evaluate(
            {"covered": [self.genome]}, self.pairs, self.cfg)
        fitted = report["stages"]["covered"]["fitted"]
        self.assertEqual(fitted["complexity"], {
            complexity.SUPPORT_SIZE: 1,
            complexity.EFFECTIVE_COMPONENTS: 1.0,
        })

    def test_policy_constants_and_human_descriptions(self):
        self.assertEqual(stage.ABUNDANCE_COMPLEXITY_DIAGNOSTIC_SCHEMA,
                         complexity.SCHEMA)
        self.assertEqual(tuple(stage.ABUNDANCE_COMPLEXITY_KEYS),
                         complexity.METRICS)
        policy = stage.describe_abundance_complexity_policy()
        self.assertEqual(policy["schema"], complexity.SCHEMA)
        self.assertEqual(policy["direction"], "informational")
        self.assertIn("missing", policy)
        self.assertIn("zero", policy)
        self.assertIn("penalty", policy["limitation"])
        expected = {stage_name + "_" + key
                    for stage_name in ("covered", "uncovered")
                    for key in complexity.METRICS}
        self.assertEqual(set(catalogue.catalog()), expected)
        explanations = catalogue.explanations()
        self.assertEqual(set(explanations), expected)
        for key, (description, denominator, scope, direction) in explanations.items():
            self.assertGreater(len(description), 60, key)
            self.assertGreater(len(denominator), 20, key)
            self.assertTrue(scope, key)
            self.assertEqual(direction, "informational", key)
            self.assertEqual(catalogue.catalog()[key][1], "count", key)
        signed = set(public_metrics.CATALOG)
        self.assertTrue(expected.isdisjoint(signed))
        site_text = (SITE / "metric_descriptions.js").read_text()
        categories = (SITE / "metric_categories.js").read_text()
        for key in expected:
            self.assertIn(key, site_text)
            # Unranked: no category entry means the ranking surface ignores it.
            self.assertNotIn(key, categories)


if __name__ == "__main__":
    unittest.main()
