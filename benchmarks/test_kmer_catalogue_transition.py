"""Signed snapshots survive the k-mer support catalogue migration."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

from benchmarks.assembler_bench.current_mapping import catalog, missing_arm
from benchmarks.assembler_bench.metric_catalog_likelihood import explanations as exact_explanations
from benchmarks.assembler_bench.metric_catalog_abundance import catalog as abundance_catalog
from benchmarks.assembler_bench.metric_catalog_continuity import catalog as continuity_catalog
from benchmarks.assembler_bench.metric_catalog_paired import catalog as paired_catalog
from benchmarks.assembler_bench.metric_catalog_paired_v3 import catalog as paired_v3_catalog
from benchmarks.assembler_bench.metric_catalog_kmer import catalog as kmer_catalog
from benchmarks.assembler_bench.public_metrics import SCHEMA
from benchmarks.assembler_bench.site_validation import check_mapping_snapshot


def drop(snapshot, key):
    snapshot["metric_catalog"].pop(key)
    snapshot["tools"]["ivanka"]["values"].pop(key)
    snapshot["tools"]["ivanka"]["unavailable"].remove(key)


class KmerCatalogueTransitionTests(unittest.TestCase):
    def test_exact_pre_kmer_catalogue_only(self):
        run = {"id": "test", "hxb2_truth_verified": True,
               "weighted_alignment_revision": "fixture",
               "expected_sample_count": 464,
               "samples": [], "tools": ["ivanka"]}
        report = {"runs": [run]}
        snapshot = {"schema": SCHEMA, "run_id": "test", "status": "INCOMPLETE",
                    "cases_measured": 0, "expected_cases": 464,
                    "sample_alias": None, "tools": {"ivanka": missing_arm()},
                    "metric_catalog": catalog()}
        # The signed snapshot predates both additive catalogue families and
        # carries the exact-likelihood wording current at that time.
        before_kmer = deepcopy(snapshot)
        for key in (*kmer_catalog(), *abundance_catalog(), *continuity_catalog(), *paired_catalog(), *paired_v3_catalog()):
            drop(before_kmer, key)
        for key, info in exact_explanations(prior_description=True).items():
            before_kmer["metric_catalog"][key]["description"] = info[0]
            before_kmer["metric_catalog"][key]["denominator"] = info[1]
        with tempfile.TemporaryDirectory() as d:
            site = Path(d)
            (site / "data").mkdir()
            p = site / "data/mapping-diagnostics.json"

            def check(doc):
                p.write_text(json.dumps(doc))
                check_mapping_snapshot(site, report)

            check(snapshot)
            check(before_kmer)
            partial = deepcopy(snapshot)
            drop(partial, next(iter(kmer_catalog())))
            with self.assertRaises(ValueError):
                check(partial)
            mixed = deepcopy(before_kmer)
            drop(mixed, next(iter(catalog())))
            with self.assertRaises(ValueError):
                check(mixed)
