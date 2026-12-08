from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from benchmarks.assembler_bench import exact_likelihood as e
from benchmarks.assembler_bench import exact_likelihood_retry_import as imp
from benchmarks.test_exact_likelihood_publication import base,proof,report


class RetryImportTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root=Path(tmp.name)
        self.src=e.Cache(root/"source")
        self.dst=e.Cache(root/"dest")
        self.b=base()
        self.prior={**proof(self.b),"status":"budget_exceeded","value":None,
                    "charged_cells":e.CELL_BUDGET+1}
        self.retry={**self.prior,"schema":e.RETRY_SCHEMA,"cell_budget":e.RETRY_CELL_BUDGET,
                    "status":"budget_exceeded","charged_cells":e.RETRY_CELL_BUDGET+1,
                    "prior_refusal":self.prior}
        self.src.put(self.b,"covered",self.prior)
        self.src.put(self.b,"covered",self.retry)
        self.r=report(self.b)

    def test_matching_import_is_idempotent(self):
        self.dst.put(self.b,"covered",self.prior)
        with patch.object(imp.archive_pub,"validate_row") as check:
            self.assertEqual(imp.import_retries(self.r,self.src,self.dst),
                             {"verified":1,"imported":1})
            self.assertEqual(imp.import_retries(self.r,self.src,self.dst),
                             {"verified":1,"imported":0})
            self.assertEqual(check.call_count,2)
        self.assertEqual(self.dst.get(self.b,"covered"),self.retry)

    def test_missing_primary_refused(self):
        with patch.object(imp.archive_pub,"validate_row"),self.assertRaises(ValueError):
            imp.import_retries(self.r,self.src,self.dst)
        self.assertIsNone(self.dst.get(self.b,"covered"))

    def test_unmatched_source_file_prevents_import(self):
        self.dst.put(self.b,"covered",self.prior)
        (self.src.upgrades/"unmatched.json").write_text("{}")
        with patch.object(imp.archive_pub,"validate_row"),self.assertRaises(ValueError):
            imp.import_retries(self.r,self.src,self.dst)
        self.assertEqual(self.dst.get(self.b,"covered"),self.prior)

    def test_locked_cache_refuses_import(self):
        self.dst.put(self.b,"covered",self.prior)
        for store in (self.src,self.dst):
            with e.controller_lock(store.root),self.assertRaises(BlockingIOError):
                imp.import_retries(self.r,self.src,self.dst)
        self.assertEqual(self.dst.get(self.b,"covered"),self.prior)

    def test_signed_primary_and_signed_retry_are_accepted(self):
        self.dst.put(self.b,"covered",self.prior)
        e.apply(self.r,self.dst)
        with patch.object(imp.archive_pub,"validate_row"):
            self.assertEqual(imp.import_retries(self.r,self.src,self.dst)["imported"],1)
            e.apply(self.r,self.dst)
            self.assertEqual(imp.import_retries(self.r,self.src,self.dst)["imported"],0)

    def test_conflicting_signed_primary_refuses_before_writing(self):
        self.dst.put(self.b,"covered",self.prior)
        signed=e.Cache(self.dst.root.parent/"signed")
        signed.put(self.b,"covered",{**self.prior,"charged_cells":e.CELL_BUDGET+2})
        e.apply(self.r,signed)
        with patch.object(imp.archive_pub,"validate_row"),self.assertRaisesRegex(
                ValueError,"signed exact primary differs"):
            imp.import_retries(self.r,self.src,self.dst)
        self.assertEqual(self.dst.get(self.b,"covered"),self.prior)
        self.assertEqual(list(self.dst.upgrades.iterdir()),[])

    def test_nested_cache_roots_refused_in_both_directions(self):
        nested=e.Cache(self.src.root/"nested")
        for source,destination in ((self.src,nested),(nested,self.src)):
            with self.assertRaisesRegex(ValueError,"nonnested"):
                imp.import_retries(self.r,source,destination)
