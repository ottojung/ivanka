"""Support proof availability is not equivalent to a defined numeric value."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest

from benchmarks.assembler_bench import read_support_coverage as c
from benchmarks.test_kmer_support_publication import base, report, proof
from benchmarks.test_continuity_support_publication import proof as continuity_proof
from benchmarks.test_paired_consistency_publication import proof as paired_proof


class CoverageTests(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name)
        self.stores = {n: m.Cache(self.root / n) for n, m in c.FAMILIES.items()}
        self.b = base()
        self.r = report(self.b)

    def test_count_canonical_once_and_cache_ahead_separately(self):
        self.stores["kmer"].put(self.b, "covered", proof(self.b))
        self.stores["continuity"].put(self.b, "uncovered", continuity_proof(self.b, "uncovered"))
        self.stores["paired"].put(self.b, "covered", paired_proof(self.b))
        c.kmer.apply(self.r, self.stores["kmer"])
        before = deepcopy(self.r)
        result = c.summarize(self.r, stores=self.stores)
        self.assertEqual(result["signed"]["real"]["covered"]["eligible"], 1)
        self.assertEqual(result["signed"]["real"]["covered"]["kmer"]["statuses"]["measured"], 1)
        self.assertEqual(result["signed"]["real"]["uncovered"]["continuity"]["statuses"]["missing"], 1)
        self.assertEqual(result["cache"]["real"]["uncovered"]["continuity"]["statuses"]["measured"], 1)
        self.assertEqual(result["cache_ahead"], {"kmer": 0, "continuity": 1, "paired": 1})
        self.assertEqual(self.r, before)

    def test_missing_signed_proof_is_error_and_read_only_inspection(self):
        self.stores["kmer"].put(self.b, "covered", proof(self.b))
        c.kmer.apply(self.r, self.stores["kmer"])
        empty = c.kmer.Cache(self.root / "empty")
        with self.assertRaisesRegex(ValueError, "missing or changed"):
            c.summarize(self.r, stores={"kmer": empty})
        reader = c.kmer.Cache(self.stores["kmer"].root, readonly=True)
        before = sorted(reader.root.iterdir())
        c.summarize(self.r, stores={"kmer": reader})
        self.assertEqual(before, sorted(reader.root.iterdir()))

    def test_count_defined_zero_and_undefined_separately(self):
        bucket = c.empty()["real"]["covered"]
        metrics = list(c.kmer.evaluator.VALUES)
        values = dict.fromkeys(metrics)
        values[metrics[0]] = 0.0
        c.count(bucket, "kmer", {"status": "measured", "values": values})
        self.assertEqual(bucket["kmer"]["statuses"]["measured"], 1)
        self.assertEqual(bucket["kmer"]["defined"][metrics[0]], 1)
        self.assertEqual(bucket["kmer"]["defined"][metrics[1]], 0)
        c.count(bucket, "kmer", None)
        self.assertEqual(bucket["kmer"]["statuses"]["missing"], 1)

    def test_unavailable_stage_not_eligible(self):
        result = c.summarize(report(base(uncovered=False)))
        self.assertEqual(result["signed"]["real"]["covered"]["eligible"], 1)
        self.assertEqual(result["signed"]["real"]["uncovered"]["eligible"], 0)
