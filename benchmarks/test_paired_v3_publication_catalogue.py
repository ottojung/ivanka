"""Version 3 paired-consistency publication projection and catalogue.

The version 3 physical-placement revision already had an evaluator, a proof
family, a worker/cache path and a stage-policy readback, but its publication
projection and its public catalogue entries were still version 2 only. These
fixtures pin the additive completion: an explicit version 3 cache projects
version 3 proofs under their own evidence slot with ``v3_``-namespaced
diagnostic keys, the version 2 projection is unchanged, both slots for one
stage must refine one another, and every version 3 key is catalogued and
described on the website with missing distinct from zero. Synthetic fixtures
only; no patient reads and no qualification-policy change.
"""
from copy import deepcopy
from pathlib import Path
import subprocess
import tempfile
import unittest

from benchmarks import read_metrics_paired_consistency as v2eval
from benchmarks import read_metrics_paired_consistency_v3 as v3
from benchmarks import read_metrics_stage_policy as stage
from benchmarks.assembler_bench import current_mapping
from benchmarks.assembler_bench import metric_catalog_paired_v3 as catalog_v3
from benchmarks.assembler_bench import paired_consistency as e
from benchmarks.read_metrics_oracle import Config
from benchmarks.test_paired_consistency_publication import base, proof, report
from benchmarks.test_read_metrics_paired_consistency import TRUTH, inward

SITE = Path(__file__).resolve().parents[1] / "site" / "bench"


class V3PublicationProjectionTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.pairs = [inward(), inward(fragment_start=40, fragment_end=60)]

    def cache(self, name="cache", revision="v2"):
        return e.Cache(self.root / name, revision=revision)

    def item(self, b):
        return e.make_v3_proof(b, "covered",
                               v3.evaluate([TRUTH], self.pairs, Config()))

    def test_v3_projection_is_additive_and_namespaced(self):
        b = base()
        store = self.cache(revision="v3")
        item = self.item(b)
        store.put(b, "covered", item)
        result = report(b)
        self.assertEqual(e.apply(result, store), 2)
        for run in result["runs"]:
            row = run["samples"][0]
            self.assertEqual(row["score"]["ivanka"], 1)
            self.assertEqual(row["diagnostics"]["ivanka"]["score_keep"], 2.0)
            self.assertEqual(row[e.V3_KEY]["ivanka"]["covered"], item)
            diag = row["diagnostics"]["ivanka"]
            for key, value in item["values"].items():
                self.assertEqual(diag["covered_v3_" + key], value)
            self.assertEqual(
                diag["covered_v3_placement_representations"],
                item["counts"]["placement_representations"])
            self.assertFalse(any(key.startswith("covered_joint_")
                                 for key in diag))
        self.assertEqual(e.apply(result, store), 2)

    def test_v2_and_v3_projections_coexist(self):
        b = base()
        old = e.make_proof(b, "covered",
                           v2eval.evaluate([TRUTH], self.pairs, Config()))
        new = self.item(b)
        self.cache("old").put(b, "covered", old)
        self.cache("new", "v3").put(b, "covered", new)
        result = report(b)
        e.apply(result, self.cache("old"))
        e.apply(result, self.cache("new", "v3"))
        for run in result["runs"]:
            row = run["samples"][0]
            self.assertEqual(row[e.KEY]["ivanka"]["covered"], old)
            self.assertEqual(row[e.V3_KEY]["ivanka"]["covered"], new)
            diag = row["diagnostics"]["ivanka"]
            self.assertEqual(diag["covered_joint_placement_fraction"],
                             new["values"]["joint_placement_fraction"])
            self.assertEqual(diag["covered_v3_joint_placement_fraction"],
                             new["values"]["joint_placement_fraction"])

    def test_v3_projection_rejects_tampering(self):
        b = base()
        store = self.cache(revision="v3")
        store.put(b, "covered", self.item(b))
        result = report(b)
        e.apply(result, store)
        for change in ("proof", "metric", "combined", "image", "failure"):
            bad = deepcopy(result)
            row = bad["runs"][0]["samples"][0]
            if change == "proof":
                row.pop(e.V3_KEY)
            elif change == "metric":
                row["diagnostics"]["ivanka"][
                    "covered_v3_joint_placement_fraction"] = 0.424242
            elif change == "combined":
                bad["runs"][1]["samples"][0].pop(e.V3_KEY)
                bad["runs"][1]["samples"][0]["diagnostics"]["ivanka"].pop(
                    "covered_v3_joint_placement_fraction")
            elif change == "image":
                bad["runs"][0]["images"]["ivanka"] = "wrong"
            else:
                row["failures"].append("ivanka")
            with self.subTest(change=change), self.assertRaises(ValueError):
                e.validate_report(bad)

    def test_mismatched_v2_v3_slots_fail_closed(self):
        b = base()
        old = proof(b)
        empty = e.make_v3_proof(b, "covered",
                                v3.evaluate([], self.pairs, Config()))
        result = report(b)
        e.apply(result, self.cache("old"))
        self.cache("old").put(b, "covered", old)
        e.apply(result, self.cache("old"))
        for run in result["runs"]:
            row = run["samples"][0]
            row.setdefault(e.V3_KEY, {})["ivanka"] = {"covered": empty}
            diag = row["diagnostics"]["ivanka"]
            for key, value in empty["values"].items():
                diag["covered_v3_" + key] = value
            diag["covered_v3_placement_representations"] = (
                empty["counts"]["placement_representations"])
        with self.assertRaisesRegex(ValueError, "refine"):
            e.validate_report(result)

    def test_v3_no_reads_keeps_missing_distinct_from_zero(self):
        zero = base(uncovered=False)
        zero["sampling"].update(original_pair_count=0, sampled_pairs=0)
        zero["stages"]["covered"]["counts"]["pairs"] = 0
        item = e.make_v3_proof(zero, "covered",
                               v3.evaluate([TRUTH], [], Config()))
        store = self.cache(revision="v3")
        store.put(zero, "covered", item)
        result = report(zero)
        e.apply(result, store)
        for run in result["runs"]:
            diag = run["samples"][0]["diagnostics"]["ivanka"]
            self.assertEqual(
                diag["covered_v3_placement_representations"], 0)
            self.assertFalse(any(
                diag.get("covered_v3_" + key) is not None
                for key in v3.VALUES))


class V3CatalogueWebsiteTests(unittest.TestCase):
    def test_catalogue_keys_match_stage_policy(self):
        from benchmarks.assembler_bench.metric_categories import CATEGORY
        from benchmarks.assembler_bench.metric_explanations import INFO
        from benchmarks.assembler_bench.public_metrics import CATALOG
        expected = {name + "_" + key for name in stage.PRODUCTION_STAGES
                    for key in stage.V3_PAIRED_CONSISTENCY_SNAPSHOT_KEYS}
        self.assertEqual(set(catalog_v3.catalog()), expected)
        self.assertTrue(expected <= set(CATALOG))
        details = catalog_v3.explanations()
        current = current_mapping.catalog()
        for key in expected:
            info = current[key]
            self.assertEqual(CATEGORY[key], "Read agreement")
            self.assertTrue(info["competitive"])
            self.assertEqual(info["unit"],
                             "count" if key.endswith("representations")
                             else "fraction")
            direction = ("unspecified" if key.endswith("representations")
                         else "lower" if key.endswith(
                             "ambiguous_placement_fraction") else "higher")
            self.assertEqual(info["suggested_direction"], direction)
            self.assertEqual(details[key][3], direction)
            self.assertTrue(INFO[key][0] and INFO[key][1])

    def test_describe_v3_policy_matches_catalogue(self):
        policy = stage.describe_v3_paired_consistency_policy()
        self.assertEqual(policy["schema"], v3.SCHEMA)
        self.assertEqual(policy["policy"], v3.POLICY)
        self.assertEqual(set(policy["metrics"]),
                         {key.removeprefix("v3_") for key in
                          stage.V3_PAIRED_CONSISTENCY_SNAPSHOT_KEYS})
        details = catalog_v3.explanations()
        for key in stage.V3_PAIRED_CONSISTENCY_SNAPSHOT_KEYS:
            metric = policy["metrics"][key.removeprefix("v3_")]
            for field in ("unit", "direction", "denominator", "missing",
                          "model", "limitation"):
                self.assertTrue(metric[field], f"{key}.{field}")
            for name in stage.PRODUCTION_STAGES:
                self.assertEqual(metric["unit"],
                                 catalog_v3.catalog()[f"{name}_{key}"][1])
                self.assertEqual(metric["direction"],
                                 details[f"{name}_{key}"][3])

    def test_website_entries_exist(self):
        descriptions = (SITE / "metric_descriptions.js").read_text()
        categories = (SITE / "metric_categories.js").read_text()
        for name in stage.PRODUCTION_STAGES:
            for key in stage.V3_PAIRED_CONSISTENCY_SNAPSHOT_KEYS:
                full = f"{name}_{key}"
                self.assertIn(f'"{full}"', descriptions)
                self.assertIn(f'"{full}"', categories)
        script = (
            "const assert=require('node:assert/strict');"
            "const copy=require(process.argv[1]);"
            "for(const stage of ['covered','uncovered']){"
            " const joint=copy.get(stage+'_v3_joint_placement_fraction');"
            " assert.ok(joint,stage);"
            " assert.match(joint[0],/^(How|What)[ ,]/);"
            " assert.match(joint[2],/physical placement/);"
            " assert.match(joint[2],/reverse complement/);"
            " const reps=copy.get(stage+'_v3_placement_representations');"
            " assert.ok(reps,stage);"
            " assert.match(reps[0],/^(How|What)[ ,]/);"
            " assert.match(reps[1],/unavailable/);}"
        )
        result = subprocess.run(
            ["node", "-e", script,
             str(SITE / "metric_descriptions.js")],
            capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
