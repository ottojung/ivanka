"""Version 3 proof-family consumers: explicit revision, v2 stays default.

The version 3 physical-placement revision had an evaluator, an exact index
and a proof family but no production consumer: the worker, its cache and the
publication projection all selected version 2.  These fixtures pin the
additive wiring: a cache and worker can be selected explicitly for version 3,
the indexed fallback then uses only the version 3 index, and cached version 3
proofs read back through the existing stage-policy ``v3_`` slot with missing
stays distinct from a measured zero.  Version 2 behavior is asserted
unchanged.  Synthetic fixtures only; no patient reads.
"""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from benchmarks import read_metrics_paired_consistency as v2
from benchmarks import read_metrics_paired_consistency_v3 as v3
from benchmarks import read_metrics_paired_index as index_v2
from benchmarks import read_metrics_paired_index_v3 as index_v3
from benchmarks import read_metrics_stage_policy as stage
from benchmarks.assembler_bench import paired_consistency as p
from benchmarks.assembler_bench import paired_consistency_worker as w
from benchmarks.read_metrics_oracle import Config, evaluate
from benchmarks.test_paired_consistency_publication import base, proof
from benchmarks.test_read_metrics_paired_consistency import TRUTH, inward


class PairedConsistencyV3WorkerTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.paths = [self.root / "r1", self.root / "r2"]
        for path in self.paths:
            path.write_text(path.name)
        self.b = base()
        self.b["source"]["reads"] = {
            mate: w.core.sha(path)
            for mate, path in zip(("R1", "R2"), self.paths, strict=True)}
        self.job = {"base": self.b, "stages": ["covered", "uncovered"]}
        self.sources = Mock()
        self.sources.bind.return_value = (self.paths, {
            "covered": [TRUTH], "uncovered": [TRUTH * 2]})
        self.pairs = [inward(), inward(fragment_start=40, fragment_end=60)]

    def cache(self, name="cache", revision="v2"):
        return p.Cache(self.root / name, revision=revision)

    def test_cache_revision_is_explicit_and_isolated(self):
        old, new = self.cache(), self.cache(revision="v3")
        self.assertEqual((old.revision, new.revision), ("v2", "v3"))
        with self.assertRaisesRegex(ValueError, "revision"):
            self.cache(revision="v4")
        item_v2, item_v3 = proof(self.b), p.make_v3_proof(
            self.b, "covered", v3.evaluate([TRUTH], self.pairs))
        self.assertTrue(old.put(self.b, "covered", item_v2))
        self.assertTrue(new.put(self.b, "covered", item_v3))
        # One root holds both revisions without either leaking into the other.
        self.assertEqual(old.get(self.b, "covered"), item_v2)
        self.assertEqual(new.get(self.b, "covered"), item_v3)
        self.assertEqual(p.Cache(self.root / "only3", revision="v3").get(
            self.b, "covered"), None)
        # A proof of the other revision is refused, never relabelled.
        with self.assertRaises(ValueError):
            old.put(self.b, "covered", item_v3)
        with self.assertRaises(ValueError):
            new.put(self.b, "covered", item_v2)
        # The version 3 cache is append-only like the version 2 cache.
        self.assertFalse(new.put(self.b, "covered", item_v3))
        changed = p.make_v3_proof(
            self.b, "covered", v3.evaluate([TRUTH * 2], [inward(), inward()]))
        with self.assertRaisesRegex(ValueError, "immutable"):
            new.put(self.b, "covered", changed)

    def test_v3_worker_measures_and_caches_v3_proofs(self):
        store = self.cache("v3", "v3")
        with patch.object(w.oracle, "original_pair_sample",
                          return_value=(self.pairs, len(self.pairs))):
            output = w.measure_group(self.sources, store, [self.job])[0]
        self.assertEqual(output["covered"]["schema"], p.V3_SCHEMA)
        self.assertEqual(output["uncovered"]["schema"], p.V3_SCHEMA)
        for stage_name in ("covered", "uncovered"):
            self.assertEqual(store.get(self.b, stage_name),
                             output[stage_name])
        self.assertEqual(w.outcome(self.job, output)["status"], "verified")
        # A version 2 cache never returns the version 3 proofs.
        self.assertIsNone(self.cache("v3").get(self.b, "covered"))

    def test_v3_budget_fallback_uses_the_v3_index_only(self):
        store = self.cache("v3", "v3")
        real = w.evaluator_v3.evaluate
        budget = ValueError("paired consistency occurrence budget exceeded")

        def scalar(contigs, pairs, cfg):
            if len(contigs[0]) > len(TRUTH):
                raise budget
            return real(contigs, pairs, cfg)

        with patch.object(w.oracle, "original_pair_sample",
                          return_value=(self.pairs, len(self.pairs))), \
                patch.object(w.evaluator_v3, "evaluate", side_effect=scalar), \
                patch.object(w.indexed_v3, "evaluate",
                             wraps=w.indexed_v3.evaluate) as fast, \
                patch.object(w.indexed, "evaluate") as old:
            output = w.measure_group(self.sources, store, [self.job])[0]
        self.assertEqual(fast.call_count, 2)
        old.assert_not_called()
        self.assertEqual(output["covered"]["schema"], p.V3_SCHEMA)
        self.assertEqual(output["uncovered"]["schema"], p.V3_INDEX_SCHEMA)
        self.assertEqual(output["covered"]["counts"],
                         index_v3.evaluate([TRUTH], self.pairs)["counts"])
        self.assertEqual(w.outcome(self.job, output)["status"], "verified")

    def test_v3_index_refusal_stays_missing(self):
        store = self.cache("v3", "v3")
        real = w.evaluator_v3.evaluate
        budget = ValueError("paired consistency occurrence budget exceeded")

        def scalar(contigs, pairs, cfg):
            if len(contigs[0]) > len(TRUTH):
                raise budget
            return real(contigs, pairs, cfg)

        with patch.object(w.oracle, "original_pair_sample",
                          return_value=(self.pairs, len(self.pairs))), \
                patch.object(w.evaluator_v3, "evaluate", side_effect=scalar), \
                patch.object(w.indexed_v3, "evaluate",
                             side_effect=index_v3.BudgetExceeded("limit")):
            output = w.measure_group(self.sources, store, [self.job])[0]
        result = w.outcome(self.job, output)
        self.assertEqual(result["status"], "partial")
        self.assertEqual(result["refused_stages"], {"uncovered": "limit"})
        self.assertIsNone(store.get(self.b, "uncovered"))
        self.assertEqual(store.get(self.b, "covered"), output["covered"])

    def test_v2_default_worker_is_unchanged(self):
        store = self.cache()
        with patch.object(w.oracle, "original_pair_sample",
                          return_value=(self.pairs, len(self.pairs))):
            output = w.measure_group(self.sources, store, [self.job])[0]
        self.assertEqual(output["covered"]["schema"], p.SCHEMA)
        self.assertEqual(output["uncovered"]["schema"], p.SCHEMA)
        self.assertEqual(store.get(self.b, "covered"), output["covered"])

    def test_v2_v3_equivalence_and_divergence(self):
        cfg = Config()
        old = v2.evaluate([TRUTH], self.pairs, cfg)
        new = v3.evaluate([TRUTH], self.pairs, cfg)
        self.assertEqual(index_v2.evaluate([TRUTH], self.pairs, cfg), old)
        self.assertEqual(index_v3.evaluate([TRUTH], self.pairs, cfg), new)
        # Equivalence: no mirrored double representation, same evidence.
        for key in ("pairs", "distinct_molecules", "placed_pairs",
                    "mate_concordant_pairs", "unique_pairs", "ambiguous_pairs"):
            self.assertEqual(old["counts"][key], new["counts"][key])
        for key in ("joint_placement_fraction", "mate_concordant_fraction"):
            self.assertEqual(old["values"][key], new["values"][key])
        # Divergence: the recorded self-mirroring locus is one physical
        # placement with two strand representations, so v2 calls it ambiguous
        # and v3 calls it unique; joint and mate concordance are unchanged.
        cfg = Config(insert_min=4, insert_max=4, adapter_trim_min=0)
        contigs, pairs = ["TTACGTGG"], [[("ACGT", "IIII"), ("ACGT", "IIII")]]
        old = v2.evaluate(contigs, pairs, cfg)
        new = v3.evaluate(contigs, pairs, cfg)
        self.assertEqual(index_v3.evaluate(contigs, pairs, cfg), new)
        self.assertEqual(old["counts"]["placements_2"], 1)
        self.assertEqual(old["counts"]["ambiguous_pairs"], 1)
        self.assertEqual(new["counts"]["placements_1"], 1)
        self.assertEqual(new["counts"]["unique_pairs"], 1)
        self.assertEqual(new["counts"]["ambiguous_pairs"], 0)
        self.assertEqual(new["counts"]["placement_representations"], 2)
        for key in ("placed_pairs", "mate_concordant_pairs"):
            self.assertEqual(old["counts"][key], new["counts"][key])
        for key in ("joint_placement_fraction", "mate_concordant_fraction"):
            self.assertEqual(old["values"][key], new["values"][key])

    def test_cached_v3_proofs_feed_the_snapshot(self):
        store = self.cache("v3", "v3")
        job = {"base": self.b, "stages": ["covered"]}
        self.sources.bind.return_value = (self.paths, {"covered": [TRUTH]})
        with patch.object(w.oracle, "original_pair_sample",
                          return_value=(self.pairs, len(self.pairs))):
            output = w.measure_group(self.sources, store, [job])[0]
        slot = p.v3_stages(self.b, store)
        self.assertEqual(slot, {"covered": output["covered"]})
        report = evaluate([TRUTH], self.pairs, Config())
        records = {name: {"status": "measured", "report": report,
                          **({"v3_paired_consistency": slot[name]}
                             if name in slot else {})}
                   for name in ("covered", "uncovered")}
        values = stage.snapshot_values(
            records, include_v3_paired_consistency=True)
        for key, value in output["covered"]["values"].items():
            self.assertEqual(values["covered_v3_" + key], value)
        self.assertEqual(
            values["covered_v3_placement_representations"],
            output["covered"]["counts"]["placement_representations"])
        # The stage without a cached proof is missing, never a zero.
        for key in stage.V3_PAIRED_CONSISTENCY_SNAPSHOT_KEYS:
            self.assertIsNone(values["uncovered_" + key])
        native = stage.native_diagnostic_values(
            records["covered"], include_v3_paired_consistency=True)
        self.assertEqual(native["native_v3_joint_placement_fraction"],
                         output["covered"]["values"]["joint_placement_fraction"])
        self.assertEqual(native["native_v3_placement_representations"],
                         output["covered"]["counts"]["placement_representations"])
        with self.assertRaisesRegex(ValueError, "version 3 cache"):
            p.v3_stages(self.b, self.cache())

    def test_missing_and_no_reads_stay_distinct(self):
        store = self.cache("v3", "v3")
        zero = base(uncovered=False)
        zero["sampling"].update(original_pair_count=0, sampled_pairs=0)
        zero["stages"]["covered"]["counts"]["pairs"] = 0
        no_reads = v3.evaluate([TRUTH], [], Config())
        self.assertEqual(no_reads["status"], "no_reads")
        self.assertIsNone(no_reads["values"]["joint_placement_fraction"])
        self.assertEqual(no_reads["counts"]["placement_representations"], 0)
        item = p.make_v3_proof(zero, "covered", no_reads)
        store.put(zero, "covered", item)
        self.assertEqual(p.v3_stages(zero, store), {"covered": item})
        mapped = stage.v3_paired_consistency_snapshot_values(
            {"covered": item, "uncovered": None})
        self.assertIsNone(mapped["covered_v3_joint_placement_fraction"])
        self.assertEqual(mapped["covered_v3_placement_representations"], 0)
        for key in stage.V3_PAIRED_CONSISTENCY_SNAPSHOT_KEYS:
            self.assertIsNone(mapped["uncovered_" + key])
        # Empty but valid assembly with reads is a measured zero.
        empty = v3.evaluate([], self.pairs, Config())
        self.assertEqual(empty["values"]["joint_placement_fraction"], 0.0)
        item = p.make_v3_proof(self.b, "covered", empty)
        mapped = stage.v3_paired_consistency_snapshot_values(
            {"covered": item, "uncovered": item})
        self.assertEqual(mapped["covered_v3_joint_placement_fraction"], 0.0)
        self.assertEqual(mapped["covered_v3_placement_representations"], 0)


if __name__ == "__main__":
    unittest.main()
