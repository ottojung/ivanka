"""Indexed proof provenance is additive; scalar proofs remain immutable."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from benchmarks.assembler_bench import paired_consistency as p
from benchmarks.assembler_bench import paired_consistency_worker as w
from benchmarks.test_paired_consistency_publication import base, proof, report
from benchmarks.test_read_metrics_paired_consistency import inward, TRUTH


class IndexedProofTests(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name)
        self.store = p.Cache(self.root / "cache")
        self.b = base()
        self.paths = [self.root / "r1", self.root / "r2"]
        for path in self.paths:
            path.write_text(path.name)
        self.b["source"]["reads"] = {
            m: w.core.sha(path) for m, path in zip(("R1", "R2"), self.paths, strict=True)}
        self.job = {"base": self.b, "stages": ["covered", "uncovered"]}
        self.sources = Mock()
        self.sources.bind.return_value = (self.paths, {
            "covered": [TRUTH], "uncovered": [TRUTH*2]})
        self.pairs = [inward(), inward()]

    def test_new_proof_schema_and_historical_bytes(self):
        self.store.put(self.b, "covered", proof(self.b))
        file = self.store.path(proof(self.b)["binding_sha256"])
        prior = file.read_bytes()
        calc = p.indexed.evaluate([TRUTH*2], self.pairs)
        fresh = p.make_proof(self.b, "uncovered", calc, indexed_calculation=True)
        self.assertEqual(fresh["schema"], p.INDEX_SCHEMA)
        self.assertEqual(fresh["implementation"], p.INDEX_SCIENCE)
        self.store.put(self.b, "uncovered", fresh)
        r = report(self.b)
        p.apply(r, self.store)
        p.validate_report(r)
        self.assertEqual(file.read_bytes(), prior)
        self.assertEqual(r["runs"][0]["samples"][0][p.KEY]["ivanka"]["covered"],
                         proof(self.b))
        for change in ({"implementation": p.SCIENCE}, {"schema": p.SCHEMA}):
            with self.assertRaises(ValueError):
                p.validate({**fresh, **change}, self.b, "uncovered")

    def test_budget_fallback_and_stage_specific_refusal(self):
        real = w.evaluator.evaluate
        budget_error = ValueError("paired consistency occurrence budget exceeded")
        def scalar(contigs, pairs, cfg):
            if len(contigs[0]) > len(TRUTH):
                raise budget_error
            return real(contigs, pairs, cfg)
        with patch.object(w.oracle, "original_pair_sample", return_value=(self.pairs, 2)), \
                patch.object(w.evaluator, "evaluate", side_effect=scalar), \
                patch.object(p.indexed, "evaluate", wraps=p.indexed.evaluate) as fast:
            output = w.measure_group(self.sources, self.store, [self.job])[0]
        self.assertEqual(fast.call_count, 2)
        self.assertEqual(output["covered"]["schema"], p.SCHEMA)
        self.assertEqual(output["uncovered"]["schema"], p.INDEX_SCHEMA)
        self.assertEqual(w.outcome(self.job, output)["status"], "verified")
        store = p.Cache(self.root / "other")
        with patch.object(w.oracle, "original_pair_sample", return_value=(self.pairs, 2)), \
                patch.object(w.evaluator, "evaluate", side_effect=scalar), \
                patch.object(p.indexed, "evaluate", side_effect=p.indexed.BudgetExceeded("limit")):
            output = w.measure_group(self.sources, store, [self.job])[0]
        result = w.outcome(self.job, output)
        self.assertEqual(result["status"], "partial")
        self.assertEqual(result["refused_stages"], {"uncovered": "limit"})
        self.assertIsNone(store.get(self.b, "uncovered"))
        self.assertEqual(store.get(self.b, "covered"), output["covered"])

    def test_other_validation_error_never_falls_back(self):
        with patch.object(w.oracle, "original_pair_sample", return_value=(self.pairs, 2)), \
                patch.object(w.evaluator, "evaluate", side_effect=ValueError("bad source")), \
                patch.object(p.indexed, "evaluate") as fast:
            with self.assertRaisesRegex(ValueError, "bad source"):
                w.measure_group(self.sources, self.store, [self.job])
            fast.assert_not_called()
        self.assertIsNone(self.store.get(self.b, "covered"))

    def test_indexed_disagreement_not_cached(self):
        a = p.make_proof(self.b, "covered", p.indexed.evaluate([TRUTH], self.pairs),
                         indexed_calculation=True)
        b = deepcopy(a)
        b["values"]["joint_placement_fraction"] = 0.123
        with patch.object(w, "measure_once", side_effect=[[{"covered": a}], [{"covered": b}]]):
            with self.assertRaisesRegex(ValueError, "recomputation differs"):
                w.measure_group(self.sources, self.store, [self.job])
        self.assertIsNone(self.store.get(self.b, "covered"))
