"""Molecule-deduplicated k-mer diagnostics remain additive and source-bound."""
from copy import deepcopy
from dataclasses import asdict
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from benchmarks.assembler_bench import kmer_support as e
from benchmarks.assembler_bench import kmer_support_worker as w
from benchmarks.assembler_bench import metric_catalog_kmer as catalog
from benchmarks.assembler_bench import current_mapping
from benchmarks.read_metrics_oracle import Config

COUNTS = {
    "pairs": 2, "distinct_molecules": 2, "duplicate_pairs": 0,
    "adapter_trimmed_mates": 0, "observed_read_kmers": 4,
    "reliable_read_kmers": 2, "assembly_kmers": 3, "shared_kmers": 1,
    "assembly_kmers_absent": 1, "assembly_kmers_low_depth": 1,
    "assembly_kmers_reliable": 1, "assembly_ambiguous_windows": 0,
    "read_rejected_windows": 0, "assembly_contigs": 1,
    "assembly_short_contigs": 0,
}
VALUES = {
    "molecule_kmer_recall": 1 / 2, "molecule_kmer_precision": 1 / 3,
    "assembly_kmer_observed_fraction": 2 / 3, "read_kmer_reliable_fraction": 1 / 2,
}


def source(tool="ivanka"):
    return {"cohort": "real", "alias": "R001", "tool": tool,
            "image_sha256": "a" * 64, "reads": {"R1": "b" * 64, "R2": "c" * 64},
            "covered_sha256": "d" * 64, "receipt_file_sha256": "e" * 64}


def base(tool="ivanka", uncovered=True):
    s = source(tool)
    stages = {}
    for stage, file, pin in (("covered", "conseq.csv", s["covered_sha256"]),
                             ("uncovered", "conseq_all.csv", "f" * 64)):
        if stage == "uncovered" and not uncovered:
            stages[stage] = {"status": "unavailable", "source_sha256": {},
                             "counts": {}, "values": {},
                             "provenance": "no_verified_retained_stage"}
        else:
            stages[stage] = {"status": "measured", "source_sha256": {file: pin},
                             "counts": {"pairs": 2},
                             "values": {"seeded_mean_pair_nll_upper_bound": 4.0},
                             "provenance": "execution_pinned"}
    return {"source": s, "config": asdict(Config()),
            "sampling": {"method": "bottom-k", "sampled_pairs": 2,
                         "original_pair_count": 2}, "stages": stages}


def proof(b, stage="covered", **change):
    item = {"schema": e.SCHEMA, "policy": e.POLICY,
            "binding_sha256": e.digest(e.stage_binding(b, stage)),
            "implementation": e.SCIENCE, "pairs": 2, "status": "measured",
            "counts": dict(COUNTS), "values": dict(VALUES)}
    item.update(change)
    return item


def report(b, kind="archive"):
    tool = b["source"]["tool"]
    row = {"alias": "R001", "score": {tool: 1}, "failures": [],
           "diagnostics": {tool: {"score_keep": 2.0}}}
    images = {}
    if kind == "archive":
        row[e.archive.KEY] = {tool: b}
        images[tool] = b["source"]["image_sha256"]
    else:
        s = b["source"]
        row["measurement_evidence"] = {tool: {e.px.KEY: b,
                                              "image_sha256": s["image_sha256"],
                                              "input_sha256": s["reads"],
                                              "output_sha256": s["covered_sha256"]}}
    real = {"cohort": "real", "tools": [tool], "images": images, "samples": [row]}
    combined = {**deepcopy(real), "cohort": "combined"}
    combined["samples"][0]["alias"] = "R-R001"
    return {"runs": [real, combined]}


class KmerSupportProofTests(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name)
        self.cache = e.Cache(self.root / "cache")

    def test_policy_science_hashes_and_new_catalogue(self):
        e.verify_implementation()
        self.assertEqual(set(catalog.catalog()), e.METRICS)
        for key in e.METRICS:
            m = current_mapping.catalog()[key]
            self.assertEqual(m["suggested_direction"], "higher")
            self.assertEqual(m["unit"], "fraction")
            self.assertIn(m["category"], ("Read agreement", "Reconstruction quality"))
            self.assertNotIn(key, e.px.METRICS)

    def test_binding_is_stage_specific_and_immutable(self):
        b = base(uncovered=False)
        p = proof(b)
        self.assertTrue(self.cache.put(b, "covered", p))
        self.assertFalse(self.cache.put(b, "covered", p))
        self.assertEqual(self.cache.get(base(), "covered"), p)
        changed = proof(b, counts={**COUNTS, "shared_kmers": 0,
                                   "assembly_kmers_low_depth": 2,
                                   "assembly_kmers_reliable": 0},
                        values={**VALUES, "molecule_kmer_recall": 0,
                                "molecule_kmer_precision": 0})
        with self.assertRaisesRegex(ValueError, "immutable"):
            self.cache.put(b, "covered", changed)
        for field, value in (("image_sha256", "1" * 64),
                             ("receipt_file_sha256", "2" * 64),
                             ("covered_sha256", "3" * 64),
                             ("reads", {"R1": "4" * 64, "R2": "5" * 64})):
            mutated = deepcopy(b)
            mutated["source"][field] = value
            self.assertIsNone(self.cache.get(mutated, "covered"))
            with self.assertRaises(ValueError):
                e.validate(p, mutated, "covered")
        with self.assertRaises(ValueError):
            e.validate(p, base(), "uncovered")
        self.assertIsNone(self.cache.get(base(), "uncovered"))

    def test_retained_v2_cache_survives_v3_rollout(self):
        b = base()
        legacy = proof(b, policy=e.HISTORICAL_POLICY,
                       implementation=e.HISTORICAL_SCIENCE,
                       binding_sha256=e.digest({
                           **e.stage_binding(b, "covered"),
                           "policy": e.HISTORICAL_POLICY}),
                       counts={k: v for k, v in COUNTS.items()
                               if k not in ("assembly_contigs", "assembly_short_contigs")})
        self.assertTrue(self.cache.put(b, "covered", legacy))
        self.assertEqual(self.cache.get(b, "covered"), legacy)
        r = report(b)
        self.assertEqual(e.apply(r, self.cache), 2)
        original = deepcopy(r)
        current = proof(b)
        self.assertTrue(self.cache.put(b, "covered", current))
        self.assertFalse(self.cache.put(b, "covered", current))
        self.assertEqual(self.cache.get(b, "covered"), legacy)
        self.assertEqual(e.apply(r, self.cache), 2)
        self.assertEqual(r, original)
        fresh = report(b)
        self.assertEqual(e.apply(fresh, self.cache), 2)
        self.assertEqual(fresh, original)
        self.assertTrue(self.cache.put(b, "uncovered", proof(b, "uncovered")))
        self.assertEqual(self.cache.get(b, "uncovered"), proof(b, "uncovered"))
        self.assertEqual(e.apply(fresh, self.cache), 2)
        for run in fresh["runs"]:
            stages = run["samples"][0][e.KEY]["ivanka"]
            self.assertEqual(stages["covered"], legacy)
            self.assertEqual(stages["uncovered"], proof(b, "uncovered"))

    def test_missing_and_tampered_payloads_are_not_zero(self):
        b = base()
        for bad in ({"pairs": True}, {"pairs": 1}, {"status": "no_reads"},
                    {"implementation": {}}, {"schema": "wrong"},
                    {"counts": {**COUNTS, "shared_kmers": 2}},
                    {"counts": {**COUNTS, "assembly_kmers_low_depth": 0,
                                "assembly_kmers_reliable": 2}},
                    {"values": {**VALUES, "molecule_kmer_recall": 0}}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                e.validate({**proof(b), **bad}, b, "covered")
        zero = base(uncovered=False)
        zero["sampling"].update(original_pair_count=0, sampled_pairs=0)
        zero["stages"]["covered"]["counts"]["pairs"] = 0
        missing = {**proof(zero), "pairs": 0, "status": "no_reads",
                   "counts": {**dict.fromkeys(COUNTS, 0),
                              "assembly_kmers_absent": None,
                              "assembly_kmers_low_depth": None,
                              "assembly_kmers_reliable": None},
                   "values": dict.fromkeys(VALUES)}
        e.validate(missing, zero, "covered")
        self.cache.put(zero, "covered", missing)
        r = report(zero)
        e.apply(r, self.cache)
        for run in r["runs"]:
            row = run["samples"][0]
            self.assertEqual(row[e.KEY]["ivanka"]["covered"], missing)
            self.assertFalse(any(k in row["diagnostics"]["ivanka"] for k in e.METRICS))

    def test_projection_is_additive_and_rejects_tampering(self):
        for kind, tool in (("archive", "ivanka"), ("px", "minia")):
            b = base(tool)
            p = proof(b)
            self.cache.put(b, "covered", p)
            r = report(b, kind)
            self.assertEqual(e.apply(r, self.cache), 2)
            for run in r["runs"]:
                row = run["samples"][0]
                self.assertEqual(row["score"][tool], 1)
                self.assertEqual(row["diagnostics"][tool]["score_keep"], 2.0)
                self.assertEqual(row["diagnostics"][tool]["covered_molecule_kmer_recall"], .5)
                self.assertEqual(e.base_proof(row, tool), b)
            self.assertEqual(e.apply(r, self.cache), 2)
            for change in ("proof", "metric", "combined", "image", "failure"):
                bad = deepcopy(r)
                row = bad["runs"][0]["samples"][0]
                if change == "proof":
                    row.pop(e.KEY)
                elif change == "metric":
                    row["diagnostics"][tool]["covered_molecule_kmer_recall"] = 0
                elif change == "combined":
                    bad["runs"][1]["samples"][0].pop(e.KEY)
                    bad["runs"][1]["samples"][0]["diagnostics"][tool].pop(
                        "covered_molecule_kmer_recall")
                elif change == "image":
                    if kind == "archive":
                        bad["runs"][0]["images"][tool] = "wrong"
                    else:
                        row["measurement_evidence"][tool]["image_sha256"] = "wrong"
                else:
                    row["failures"].append(tool)
                with self.subTest(kind=kind, change=change), self.assertRaises(ValueError):
                    e.validate_report(bad)

    def test_apply_validates_the_projection_before_mutating(self):
        b = base()
        self.cache.put(b, "covered", proof(b))
        r = report(b)
        snapshot = deepcopy(r)
        with patch.object(e, "validate_report",
                          side_effect=[None, ValueError("candidate differs")]):
            with self.assertRaisesRegex(ValueError, "candidate differs"):
                e.apply(r, self.cache)
        self.assertEqual(r, snapshot)

    def test_worker_refuses_unsafe_cache_and_unavailable_arm(self):
        with self.assertRaisesRegex(ValueError, "cache inside source root"):
            w.run({"real_root": self.root}, self.root, None, None, None,
                  self.root / "cache", {"runs": []})
        sources = Mock()
        sources.bind.side_effect = ValueError("source unavailable")
        old = w.STATE
        w.STATE = (sources, self.cache)
        try:
            result = w.process([{"base": base(uncovered=False),
                                 "stages": ["covered"]}])
        finally:
            w.STATE = old
        self.assertEqual(result[0]["status"], "unavailable")
        self.assertEqual(result[0]["reason"], "ValueError")

    def test_bad_cache_bytes_or_symlink_refused(self):
        b = base()
        p = proof(b)
        self.cache.put(b, "covered", p)
        file = self.cache.path(p["binding_sha256"])
        raw = json.loads(file.read_bytes())
        raw["proof"]["values"]["molecule_kmer_recall"] = 0
        file.write_text(json.dumps(raw))
        with self.assertRaisesRegex(ValueError, "digest differs"):
            self.cache.get(b, "covered")
        file.unlink()
        file.symlink_to(self.root / "missing")
        with self.assertRaisesRegex(ValueError, "unsafe"):
            self.cache.get(b, "covered")

    def test_case_shards_are_disjoint_and_stable_after_completion(self):
        groups = []
        for index in range(20):
            b = base()
            b["source"]["alias"] = f"R{index:03}"
            groups.append([{"base": b, "stages": ["covered"]}])
        shards = [w.select_groups(groups, limit=20, shard_count=4, shard_index=i)
                  for i in range(4)]
        self.assertCountEqual(
            [g[0]["base"]["source"]["alias"] for shard in shards for g in shard],
            [g[0]["base"]["source"]["alias"] for g in groups])
        for i, shard in enumerate(shards):
            self.assertEqual(w.select_groups(groups[1:], limit=20, shard_count=4,
                                             shard_index=i),
                             [g for g in shard if g is not groups[0]])
        with self.assertRaises(ValueError):
            w.select_groups(groups, limit=1, shard_count=4, shard_index=4)

    def test_group_recomputation_is_mandatory(self):
        b = base()
        group = [{"base": b, "stages": ["covered"]}]
        with patch.object(w, "measure_once",
                          side_effect=[[{"covered": proof(b)}],
                                       [{"covered": proof(b, values={**VALUES,
                                                                     "molecule_kmer_recall": .25})}]]):
            with self.assertRaisesRegex(ValueError, "recomputation differs"):
                w.measure_group(Mock(), self.cache, group)
        self.assertIsNone(self.cache.get(b, "covered"))
        with patch.object(w, "measure_once", return_value=[{"covered": proof(b)}]) as call:
            w.measure_group(Mock(), self.cache, group)
        self.assertEqual(call.call_count, 2)
        self.assertEqual(self.cache.get(b, "covered"), proof(b))

    def test_group_common_pairs_and_identical_sequence_memoization(self):
        b1, b2 = base(), base("minia")
        paths = [self.root / "r1", self.root / "r2"]
        for path in paths:
            path.write_text(path.name)
        pins = {m: w.core.sha(p) for m, p in zip(("R1", "R2"), paths, strict=True)}
        for b in (b1, b2):
            b["source"]["reads"] = pins
        jobs = [{"base": b, "stages": ["covered", "uncovered"]} for b in (b1, b2)]
        sources = Mock()
        sources.bind.return_value = (paths, {"covered": ["ACGT"], "uncovered": ["ACGT"]})
        pairs = [(("ACGT", "IIII"), ("ACGT", "IIII"))] * 2
        with patch.object(w.oracle, "original_pair_sample", return_value=(pairs, 2)), \
                patch.object(w.evaluator, "evaluate", wraps=w.evaluator.evaluate) as calc:
            output = w.measure_once(sources, jobs)
        self.assertEqual(calc.call_count, 1)
        self.assertEqual(len(output), 2)
        self.assertNotEqual(output[0]["covered"]["binding_sha256"],
                            output[1]["covered"]["binding_sha256"])
        self.assertNotEqual(output[0]["covered"]["binding_sha256"],
                            output[0]["uncovered"]["binding_sha256"])
        b2["source"]["reads"]["R1"] = "wrong"
        with self.assertRaisesRegex(ValueError, "share original sample"):
            w.measure_once(sources, jobs)


if __name__ == "__main__":
    unittest.main()
