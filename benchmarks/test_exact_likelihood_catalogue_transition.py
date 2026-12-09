"""Signed snapshots survive the exact likelihood wording migration."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

from benchmarks.assembler_bench.current_mapping import catalog, missing_arm
from benchmarks.assembler_bench.metric_catalog_likelihood import catalog as exact_catalog
from benchmarks.assembler_bench.metric_catalog_abundance import catalog as abundance_catalog
from benchmarks.assembler_bench.metric_catalog_continuity import catalog as continuity_catalog
from benchmarks.assembler_bench.metric_catalog_paired import catalog as paired_catalog
from benchmarks.assembler_bench.public_metrics import SCHEMA
from benchmarks.assembler_bench.site_validation import check_mapping_snapshot


class ExactCatalogueTransitionTests(unittest.TestCase):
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
        prior_paired = deepcopy(snapshot)
        for key in (*paired_catalog(), *uniform_keys):
            prior_paired["metric_catalog"].pop(key)
            prior_paired["tools"]["ivanka"]["values"].pop(key)
            prior_paired["tools"]["ivanka"]["unavailable"].remove(key)
        prior_continuity = deepcopy(prior_paired)
        for key in continuity_catalog():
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
        legacy = deepcopy(prior_exact)
        for key in exact_catalog():
            desc = legacy["metric_catalog"][key]["description"]
            legacy["metric_catalog"][key]["description"] = desc.replace(
                "Experimental. Common deterministic sample of at most 1,000 original pairs, "
                "with exact terminal standard-adapter prefixes of at least 12 nt removed.",
                "Common deterministic sample of at most 1,000 original pairs, "
                "with terminal standard-adapter trimming.")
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
        prior_uniform = deepcopy(snapshot)
        for key in uniform_keys:
            prior_uniform["metric_catalog"].pop(key)
            prior_uniform["tools"]["ivanka"]["values"].pop(key)
            prior_uniform["tools"]["ivanka"]["unavailable"].remove(key)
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
