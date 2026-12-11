"""Signed snapshots survive the exact likelihood wording migration."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

from benchmarks.assembler_bench.current_mapping import catalog, missing_arm
from benchmarks.assembler_bench.metric_catalog_likelihood import catalog as exact_catalog
from benchmarks.assembler_bench.metric_catalog_likelihood import explanations as exact_explanations
from benchmarks.assembler_bench.metric_catalog_abundance import catalog as abundance_catalog
from benchmarks.assembler_bench.metric_catalog_abundance import explanations as abundance_explanations
from benchmarks.assembler_bench.metric_catalog_continuity import catalog as continuity_catalog
from benchmarks.assembler_bench.metric_catalog_continuity import explanations as continuity_explanations
from benchmarks.assembler_bench.metric_catalog_kmer import explanations as kmer_explanations
from benchmarks.assembler_bench.metric_catalog_paired import catalog as paired_catalog
from benchmarks.assembler_bench.metric_catalog_paired_v3 import catalog as paired_v3_catalog
from benchmarks.assembler_bench.metric_catalog_paired import explanations as paired_explanations
from benchmarks.assembler_bench.public_metrics import SCHEMA
from benchmarks.assembler_bench.site_validation import check_mapping_snapshot


def drop_junction(doc):
    """Simulate a snapshot signed before the junction and paired-v3 values."""
    out = deepcopy(doc)
    for key in continuity_catalog():
        if key.endswith("junction_supported_fraction"):
            out["metric_catalog"].pop(key)
            out["tools"]["ivanka"]["values"].pop(key)
            out["tools"]["ivanka"]["unavailable"].remove(key)
    for key in paired_v3_catalog():
        out["metric_catalog"].pop(key)
        out["tools"]["ivanka"]["values"].pop(key)
        out["tools"]["ivanka"]["unavailable"].remove(key)
    return out


def prior_text(doc):
    """Rewrite v2-family wording in a fixture snapshot to the prior revision."""
    legacy = {**continuity_explanations(legacy_description=True),
              **paired_explanations(legacy_description=True),
              **kmer_explanations(legacy_description=True),
              **abundance_explanations(legacy_description=True)}
    out = deepcopy(doc)
    for key, info in legacy.items():
        if key in out["metric_catalog"]:
            out["metric_catalog"][key]["description"] = info[0]
            out["metric_catalog"][key]["denominator"] = info[1]
    return out


def exact_text(doc, *, legacy=False, prior=False, revision=None):
    """Rewrite exact-likelihood wording in a fixture snapshot to a prior revision."""
    text = exact_explanations(revision=revision, legacy_description=legacy,
                             prior_description=prior)
    out = deepcopy(doc)
    for key, info in text.items():
        if key in out["metric_catalog"]:
            out["metric_catalog"][key]["description"] = info[0]
            out["metric_catalog"][key]["denominator"] = info[1]
    return out


def abundance_text(doc, *, revision):
    """Rewrite abundance-likelihood wording in a fixture snapshot."""
    text = abundance_explanations(revision=revision)
    out = deepcopy(doc)
    for key, info in text.items():
        if key in out["metric_catalog"]:
            out["metric_catalog"][key]["description"] = info[0]
            out["metric_catalog"][key]["denominator"] = info[1]
    return out


# Literal copies of the published sentences, independent of the catalogue
# implementation, so a silent edit of a retained revision fails a test.
_EXACT_SAMPLES = (
    "Common deterministic sample of at most 1,000 original pairs, with "
    "terminal standard-adapter trimming. ",
    "Experimental. Common deterministic sample of at most 1,000 original pairs, "
    "with exact terminal standard-adapter prefixes of at least 12 nt removed. ",
)
_EXACT_MODELS = (
    "Mean negative log probability in the fixed uniform viable consensus, fragment and strand model "
    "with Phred substitution errors and a 1% noise component. Sums every feasible fragment, without "
    "seed truncation or fitted abundance or indel parameters. Ordinary floating-point arithmetic.",
    "Mean negative log probability in the fixed uniform viable consensus, fragment and strand model "
    "with Phred substitution errors (qualities clamped to Q2–Q60; observed N bases marginalised out), "
    "fragment lengths 100–800 nt, and a 1% noise component. Sums every feasible fragment, without "
    "seed truncation or fitted abundance or indel parameters. Ordinary floating-point arithmetic.",
)

# Literal copies of every abundance-likelihood sentence that check_mapping_snapshot
# admits (the pre-rigor legacy text, the rigor-audit revision and the current one).
# They are independent of the catalogue implementation, so an unrecorded edit of any
# retained revision fails a test instead of silently changing signed-snapshot meaning.
_ABUNDANCE_COVERAGE = (
    "Experimental. Final whole-seed MAX MiCall consensus at {} minimum coverage, "
    "common sample of at most 1,000 original pairs. Full marginal over every "
    "feasible placement with Phred substitution errors, fixed 1% noise and noise "
    "fallback for infeasible components. ")
_ABUNDANCE_UNIFORM = (
    "Scores each pair with the same fixed weight on every component contig (equal "
    "weights; with no components, the pure-noise value), so no weights are fitted. "
    "The fitted value for the same reconstruction and reads is never worse than "
    "this value. Extra sequences dilute the equal weights, so unlike the fitted "
    "value this cannot assign them zero weight.")
_ABUNDANCE_REVISIONS = {
    "legacy": {
        "placement": "",
        "fitted": (
            "Fits nonnegative contig weights to these same reads. Numerical global "
            "objective gap at most 0.000001 nats on the full sample; not exact-real "
            "arithmetic. Can assign zero weight to extraneous contigs."),
        "cross": (
            "Scores each pair with weights fitted on other folds of the same sample. "
            "All training fits must reach the numerical tolerance. Assembly itself "
            "may have used the held-out reads; this is not a held-out assembly test."),
        "denominator": (
            "Sum of negative log likelihoods / all sampled original pairs; "
            "unavailable for missing source, budget refusal, no pairs or "
            "uncertified optimization."),
        "uniform_denominator": (
            "Sum of negative log likelihoods / all sampled original pairs; "
            "unavailable for missing source, a budget refusal or no pairs. Unlike "
            "the fitted values, an uncertified fit does not make this unavailable, "
            "because the weights are fixed."),
    },
    "rigor_audit": {
        "placement": (
            "Uniform over every feasible fragment (either orientation, fragment "
            "lengths 100–800 nt, every start); Phred qualities clamped to Q2–Q60, "
            "observed N bases marginalised out, and terminal adapter prefixes of at "
            "least 12 nt removed first. "),
        "fitted": (
            "Fits nonnegative contig weights to these same reads. Numerical global "
            "objective gap at most 0.000001 nats in total on the full sample (not per "
            "pair); not exact-real arithmetic. Can assign zero weight to extraneous "
            "contigs."),
        "cross": (
            "Scores each pair with weights fitted without that pair's fold (the "
            "sample is split into up to five folds). All training fits must reach the "
            "numerical tolerance. Assembly itself may have used the held-out reads; "
            "this is not a held-out assembly test."),
        "denominator": (
            "Sum of negative log likelihoods / all sampled original pairs; "
            "unavailable for missing source, budget or matrix-size refusal, no pairs "
            "or uncertified optimization."),
        "uniform_denominator": (
            "Sum of negative log likelihoods / all sampled original pairs; "
            "unavailable for missing source, a budget or matrix-size refusal or no "
            "pairs. Unlike the fitted values, an uncertified fit does not make this "
            "unavailable, because the weights are fixed."),
    },
    "current": {
        "placement": (
            "Uniform over every feasible fragment (either orientation, fragment "
            "lengths from max(100 nt, the longer trimmed mate) through 800 nt and "
            "never beyond the contig, every start); Phred qualities clamped to "
            "Q2–Q60, observed N bases marginalised out, ambiguous consensus bases "
            "emitting uniform ACGT, and terminal adapter prefixes of at least 12 nt "
            "removed first. "),
        "fitted": (
            "Fits nonnegative contig weights to these same reads. Numerical global "
            "objective gap at most 0.000001 nats in total on the full sample (not per "
            "pair); not exact-real arithmetic. Can assign zero weight to extraneous "
            "contigs."),
        "cross": (
            "Scores each pair with weights fitted without that pair's fold (the "
            "sample is split into up to five folds). All training fits must reach the "
            "numerical tolerance. Assembly itself may have used the held-out reads; "
            "this is not a held-out assembly test."),
        "denominator": (
            "Sum of negative log likelihoods / all sampled original pairs; "
            "unavailable for missing source, budget or matrix-size refusal, no pairs "
            "or uncertified optimization."),
        "uniform_denominator": (
            "Sum of negative log likelihoods / all sampled original pairs; "
            "unavailable for missing source, a budget or matrix-size refusal or no "
            "pairs. Unlike the fitted values, an uncertified fit does not make this "
            "unavailable, because the weights are fixed."),
    },
}


class ExactCatalogueTransitionTests(unittest.TestCase):
    def test_exact_wording_revisions_are_literal(self):
        # (sample, model) for every retained exact revision, oldest first.
        retained = {
            "first": (0, 0),
            "adapter_prefix": (1, 0),
            "model_constants": (1, 1),
        }
        for revision, (sample, model) in retained.items():
            with self.subTest(revision=revision):
                got = exact_explanations(revision=revision)["covered_exact_mean_pair_nll"]
                self.assertEqual(got[0],
                    "Calculated on all final whole-seed MAX MiCall consensus sequences at "
                    "100× minimum coverage. " + _EXACT_SAMPLES[sample] + _EXACT_MODELS[model])
        # The pre-rigor abundance wording is retained verbatim too.
        got = abundance_explanations(revision="rigor_audit")[
            "covered_abundance_fitted_mean_pair_nll"][0]
        self.assertIn(
            "Uniform over every feasible fragment (either orientation, fragment "
            "lengths 100–800 nt, every start); Phred qualities clamped to Q2–Q60, "
            "observed N bases marginalised out, and terminal adapter prefixes of at "
            "least 12 nt removed first.", got)
        self.assertNotIn("longer trimmed mate", got)
        self.assertIn("longer trimmed mate", abundance_explanations()[
            "covered_abundance_fitted_mean_pair_nll"][0])

    def test_abundance_wording_revisions_are_literal(self):
        # Every abundance wording revision admitted by check_mapping_snapshot
        # (legacy through prior_text, rigor audit through _abundance_prior, and
        # current) is pinned as literal text for all six keys and both stages.
        # The admission combinations themselves are exercised in the tests
        # below.
        for revision, literal in _ABUNDANCE_REVISIONS.items():
            if revision == "legacy":
                # site_validation selects the legacy text through the
                # historical alias, so pin through it and require the named
                # revision to agree.
                text = abundance_explanations(legacy_description=True)
                self.assertEqual(abundance_explanations(revision="legacy"), text)
            else:
                text = abundance_explanations(revision=revision)
            for stage, coverage in (("covered", "100×"), ("uncovered", "1×")):
                prefix = (_ABUNDANCE_COVERAGE.format(coverage)
                          + literal["placement"])
                source = "MiCall whole-seed MAX at " + coverage
                with self.subTest(revision=revision, stage=stage):
                    self.assertEqual(
                        text[stage + "_abundance_fitted_mean_pair_nll"],
                        (prefix + literal["fitted"],
                         literal["denominator"], source, "lower"))
                    self.assertEqual(
                        text[stage + "_abundance_cross_fitted_mean_pair_nll"],
                        (prefix + literal["cross"],
                         literal["denominator"]
                         + " Requires at least two pairs.", source, "lower"))
                    self.assertEqual(
                        text[stage + "_abundance_uniform_mean_pair_nll"],
                        (prefix + _ABUNDANCE_UNIFORM,
                         literal["uniform_denominator"], source, "lower"))

    def test_abundance_revision_selection_is_exclusive(self):
        # A retained revision is selected by name or by the legacy alias,
        # never both, and an unknown name is rejected.
        self.assertEqual(abundance_explanations(revision="legacy"),
                         abundance_explanations(legacy_description=True))
        self.assertEqual(abundance_explanations(revision="current"),
                         abundance_explanations())
        for revision in ("legacy", "rigor_audit", "current"):
            with self.subTest(revision=revision):
                self.assertTrue(abundance_explanations(revision=revision))
        with self.assertRaises(ValueError):
            abundance_explanations(revision="unknown")
        for revision in ("legacy", "rigor_audit", "current"):
            with self.subTest(revision=revision, alias=True), \
                    self.assertRaises(ValueError):
                abundance_explanations(revision=revision,
                                       legacy_description=True)

    def test_exact_historical_description_and_current_catalogue_only(self):
        run = {"id": "test", "hxb2_truth_verified": True,
               "weighted_alignment_revision": "fixture", "expected_sample_count": 464,
               "samples": [], "tools": ["ivanka"]}
        report = {"runs": [run]}
        snapshot = {"schema": SCHEMA, "run_id": "test", "status": "INCOMPLETE",
                    "cases_measured": 0, "expected_cases": 464, "sample_alias": None,
                    "tools": {"ivanka": missing_arm()}, "metric_catalog": catalog()}
        uniform_keys = [key for key in abundance_catalog()
                        if key.endswith("abundance_uniform_mean_pair_nll")]
        prior_paired = drop_junction(snapshot)
        for key in (*paired_catalog(), *uniform_keys):
            prior_paired["metric_catalog"].pop(key)
            prior_paired["tools"]["ivanka"]["values"].pop(key)
            prior_paired["tools"]["ivanka"]["unavailable"].remove(key)
        prior_paired = exact_text(prior_text(prior_paired), prior=True)
        prior_continuity = deepcopy(prior_paired)
        for key in continuity_catalog():
            if key not in prior_continuity["metric_catalog"]:
                continue
            prior_continuity["metric_catalog"].pop(key)
            prior_continuity["tools"]["ivanka"]["values"].pop(key)
            prior_continuity["tools"]["ivanka"]["unavailable"].remove(key)
        prior_exact = deepcopy(prior_continuity)
        for key in abundance_catalog():
            if key in uniform_keys:
                continue
            prior_exact["metric_catalog"].pop(key)
            prior_exact["tools"]["ivanka"]["values"].pop(key)
            prior_exact["tools"]["ivanka"]["unavailable"].remove(key)
        legacy = exact_text(prior_exact, legacy=True)
        for key in exact_catalog():
            self.assertNotEqual(legacy["metric_catalog"][key], snapshot["metric_catalog"][key])
        with tempfile.TemporaryDirectory() as d:
            site = Path(d)
            (site / "data").mkdir()
            p = site / "data/mapping-diagnostics.json"
            def check(doc):
                p.write_text(json.dumps(doc))
                check_mapping_snapshot(site, report)
            check(snapshot)
            check(legacy)
            check(prior_exact)
            check(prior_continuity)
            check(prior_paired)
            # The adapter-prefix revision was current both before and after
            # the v2-family wording revision, and again with the rigor-audit
            # abundance text until the model-constant revision.
            adapter_full = abundance_text(
                exact_text(drop_junction(snapshot), prior=True), revision="rigor_audit")
            adapter_prior = exact_text(
                prior_text(drop_junction(snapshot)), prior=True)
            check(adapter_full)
            check(adapter_prior)
            # The model-constant exact revision was published only with the
            # rigor-audit abundance text. Each half alone is a never-signed mix.
            model_full = exact_text(snapshot, revision="model_constants")
            check(abundance_text(drop_junction(model_full), revision="rigor_audit"))
            with self.assertRaises(ValueError):
                check(model_full)
            with self.assertRaises(ValueError):
                check(abundance_text(snapshot, revision="rigor_audit"))
            with self.assertRaises(ValueError):
                check(exact_text(snapshot, prior=True))
            # Current exact wording with prior v2 wording was never signed.
            with self.assertRaises(ValueError):
                check(prior_text(snapshot))
            before = deepcopy(prior_exact)
            for key in exact_catalog():
                before["metric_catalog"].pop(key)
                before["tools"]["ivanka"]["values"].pop(key)
                before["tools"]["ivanka"]["unavailable"].remove(key)
            check(before)
            # A vintage that keeps the newest uniform keys while dropping
            # an older family was never published and must be rejected.
            for dropped in (paired_catalog(),
                            (*paired_catalog(), *continuity_catalog())):
                hybrid_vintage = deepcopy(snapshot)
                for key in dropped:
                    hybrid_vintage["metric_catalog"].pop(key)
                    hybrid_vintage["tools"]["ivanka"]["values"].pop(key)
                    hybrid_vintage["tools"]["ivanka"]["unavailable"].remove(key)
                with self.assertRaises(ValueError):
                    check(hybrid_vintage)
            for catalogue in (abundance_catalog(), continuity_catalog(), paired_catalog()):
                mixed = deepcopy(snapshot)
                key = next(iter(catalogue))
                mixed["metric_catalog"].pop(key)
                mixed["tools"]["ivanka"]["values"].pop(key)
                mixed["tools"]["ivanka"]["unavailable"].remove(key)
                with self.assertRaises(ValueError):
                    check(mixed)
            key = next(iter(exact_catalog()))
            for field, value in (("description", "arbitrary"), ("unit", "bits"),
                                 ("suggested_direction", "higher"), ("competitive", False)):
                bad = deepcopy(legacy)
                bad["metric_catalog"][key][field] = value
                with self.subTest(field=field), self.assertRaises(ValueError):
                    check(bad)
            hybrid = deepcopy(legacy)
            hybrid["metric_catalog"][key] = snapshot["metric_catalog"][key]
            with self.assertRaises(ValueError):
                check(hybrid)
            # One exact key at the current revision among adapter-prefix
            # keys is a never-published mix.
            mixed_exact = exact_text(prior_text(snapshot), prior=True)
            mixed_exact["metric_catalog"][key] = snapshot["metric_catalog"][key]
            with self.assertRaises(ValueError):
                check(mixed_exact)

    def test_prior_uniform_catalogue_only(self):
        # Snapshots signed after the abundance fitted/cross-fitted keys
        # but before the uniform-weight key remain readable; a partial
        # uniform mix is never accepted.
        run = {"id": "test", "hxb2_truth_verified": True,
               "weighted_alignment_revision": "fixture", "expected_sample_count": 464,
               "samples": [], "tools": ["ivanka"]}
        report = {"runs": [run]}
        snapshot = {"schema": SCHEMA, "run_id": "test", "status": "INCOMPLETE",
                    "cases_measured": 0, "expected_cases": 464, "sample_alias": None,
                    "tools": {"ivanka": missing_arm()}, "metric_catalog": catalog()}
        uniform_keys = [key for key in abundance_catalog()
                        if key.endswith("abundance_uniform_mean_pair_nll")]
        self.assertEqual(len(uniform_keys), 2)
        prior_uniform = drop_junction(snapshot)
        for key in uniform_keys:
            prior_uniform["metric_catalog"].pop(key)
            prior_uniform["tools"]["ivanka"]["values"].pop(key)
            prior_uniform["tools"]["ivanka"]["unavailable"].remove(key)
        prior_uniform = exact_text(prior_text(prior_uniform), prior=True)
        self.assertIn("covered_abundance_fitted_mean_pair_nll",
                      prior_uniform["metric_catalog"])
        with tempfile.TemporaryDirectory() as d:
            site = Path(d)
            (site / "data").mkdir()
            p = site / "data/mapping-diagnostics.json"

            def check(doc):
                p.write_text(json.dumps(doc))
                check_mapping_snapshot(site, report)

            check(snapshot)
            check(prior_uniform)
            partial = deepcopy(snapshot)
            key = uniform_keys[0]
            partial["metric_catalog"].pop(key)
            partial["tools"]["ivanka"]["values"].pop(key)
            partial["tools"]["ivanka"]["unavailable"].remove(key)
            with self.assertRaises(ValueError):
                check(partial)

    def test_prior_junction_catalogue_only(self):
        # Snapshots signed after the four v2 continuity values but before
        # the junction value remain readable; a partial junction mix is
        # never accepted.
        run = {"id": "test", "hxb2_truth_verified": True,
               "weighted_alignment_revision": "fixture", "expected_sample_count": 464,
               "samples": [], "tools": ["ivanka"]}
        report = {"runs": [run]}
        snapshot = {"schema": SCHEMA, "run_id": "test", "status": "INCOMPLETE",
                    "cases_measured": 0, "expected_cases": 464, "sample_alias": None,
                    "tools": {"ivanka": missing_arm()}, "metric_catalog": catalog()}
        junction_keys = [key for key in continuity_catalog()
                         if key.endswith("junction_supported_fraction")]
        self.assertEqual(len(junction_keys), 2)
        prior_junction = deepcopy(snapshot)
        for key in (*junction_keys, *paired_v3_catalog()):
            prior_junction["metric_catalog"].pop(key)
            prior_junction["tools"]["ivanka"]["values"].pop(key)
            prior_junction["tools"]["ivanka"]["unavailable"].remove(key)
        with tempfile.TemporaryDirectory() as d:
            site = Path(d)
            (site / "data").mkdir()
            p = site / "data/mapping-diagnostics.json"

            def check(doc):
                p.write_text(json.dumps(doc))
                check_mapping_snapshot(site, report)

            check(snapshot)
            check(prior_junction)
            partial = deepcopy(snapshot)
            key = junction_keys[0]
            partial["metric_catalog"].pop(key)
            partial["tools"]["ivanka"]["values"].pop(key)
            partial["tools"]["ivanka"]["unavailable"].remove(key)
            with self.assertRaises(ValueError):
                check(partial)

    def test_pre_v3_catalogue_only(self):
        # Snapshots signed before the paired v3 values existed remain
        # readable; a partial v3 mix is never accepted.
        run = {"id": "test", "hxb2_truth_verified": True,
               "weighted_alignment_revision": "fixture", "expected_sample_count": 464,
               "samples": [], "tools": ["ivanka"]}
        report = {"runs": [run]}
        snapshot = {"schema": SCHEMA, "run_id": "test", "status": "INCOMPLETE",
                    "cases_measured": 0, "expected_cases": 464, "sample_alias": None,
                    "tools": {"ivanka": missing_arm()}, "metric_catalog": catalog()}
        self.assertEqual(len(paired_v3_catalog()), 10)
        prior_v3 = deepcopy(snapshot)
        for key in paired_v3_catalog():
            prior_v3["metric_catalog"].pop(key)
            prior_v3["tools"]["ivanka"]["values"].pop(key)
            prior_v3["tools"]["ivanka"]["unavailable"].remove(key)
        with tempfile.TemporaryDirectory() as d:
            site = Path(d)
            (site / "data").mkdir()
            p = site / "data/mapping-diagnostics.json"

            def check(doc):
                p.write_text(json.dumps(doc))
                check_mapping_snapshot(site, report)

            check(snapshot)
            check(prior_v3)
            partial = deepcopy(snapshot)
            key = next(iter(paired_v3_catalog()))
            partial["metric_catalog"].pop(key)
            partial["tools"]["ivanka"]["values"].pop(key)
            partial["tools"]["ivanka"]["unavailable"].remove(key)
            with self.assertRaises(ValueError):
                check(partial)

    def test_prior_rigor_wording_catalogue_only(self):
        # Snapshots signed with the pre-rigor-audit wording for the v2
        # families remain readable in every published key vintage, but a
        # catalogue mixing prior and current wording was never published.
        run = {"id": "test", "hxb2_truth_verified": True,
               "weighted_alignment_revision": "fixture", "expected_sample_count": 464,
               "samples": [], "tools": ["ivanka"]}
        report = {"runs": [run]}
        snapshot = {"schema": SCHEMA, "run_id": "test", "status": "INCOMPLETE",
                    "cases_measured": 0, "expected_cases": 464, "sample_alias": None,
                    "tools": {"ivanka": missing_arm()}, "metric_catalog": catalog()}
        with tempfile.TemporaryDirectory() as d:
            site = Path(d)
            (site / "data").mkdir()
            p = site / "data/mapping-diagnostics.json"

            def check(doc):
                p.write_text(json.dumps(doc))
                check_mapping_snapshot(site, report)

            check(snapshot)
            check(exact_text(prior_text(drop_junction(snapshot)), prior=True))
            # Current exact wording with prior v2 wording was never signed.
            with self.assertRaises(ValueError):
                check(prior_text(snapshot))
            # An older key vintage carrying the prior wording stays readable.
            prior_paired = exact_text(prior_text(drop_junction(snapshot)), prior=True)
            uniform_keys = [key for key in abundance_catalog()
                            if key.endswith("abundance_uniform_mean_pair_nll")]
            for key in (*paired_catalog(), *uniform_keys):
                prior_paired["metric_catalog"].pop(key)
                prior_paired["tools"]["ivanka"]["values"].pop(key)
                prior_paired["tools"]["ivanka"]["unavailable"].remove(key)
            check(prior_paired)
            # One key reverted to current wording: a never-published hybrid.
            hybrid = exact_text(prior_text(drop_junction(snapshot)), prior=True)
            key = "covered_longest_supported_segment_nt"
            hybrid["metric_catalog"][key] = snapshot["metric_catalog"][key]
            with self.assertRaises(ValueError):
                check(hybrid)
            # Arbitrary wording for an affected key: rejected, not drift.
            bad = exact_text(prior_text(drop_junction(snapshot)), prior=True)
            bad["metric_catalog"][key]["description"] = "arbitrary"
            with self.assertRaises(ValueError):
                check(bad)
            # The revised wording is not accepted in an older key vintage.
            stale = deepcopy(prior_paired)
            stale["metric_catalog"]["covered_nonredundant_supported_nt"] = \
                snapshot["metric_catalog"]["covered_nonredundant_supported_nt"]
            with self.assertRaises(ValueError):
                check(stale)
