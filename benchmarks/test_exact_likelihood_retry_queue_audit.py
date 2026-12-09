"""Synthetic proof fixtures; no source archive, worker or production mutation."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from benchmarks.assembler_bench import exact_likelihood as e
from benchmarks.assembler_bench import exact_likelihood_retry_import as imp
from benchmarks.assembler_bench import exact_likelihood_retry_queue as q
from benchmarks.assembler_bench import exact_likelihood_retry_queue_audit as a
from benchmarks.test_exact_likelihood_publication import base, proof, report


class AuditTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name).resolve()
        self.src=e.Cache(self.root/"source")
        self.dst=e.Cache(self.root/"destination")
        self.base=base(uncovered=False)
        self.prior={**proof(self.base),"status":"budget_exceeded","value":None,
                    "charged_cells":e.CELL_BUDGET+1}
        self.retry={**self.prior,"schema":e.RETRY_SCHEMA,
                    "cell_budget":e.RETRY_CELL_BUDGET,"charged_cells":e.CELL_BUDGET+2,
                    "status":"measured","value":2.,"prior_refusal":self.prior}
        self.src.put(self.base,"covered",self.prior)
        self.src.put(self.base,"covered",self.retry)
        self.dst.put(self.base,"covered",self.prior)
        self.report=report(self.base)
        e.apply(self.report,self.dst)
        self.ro=e.Cache(self.dst.root,readonly=True)
        patcher=patch.object(imp.archive_pub,"validate_row")
        patcher.start()
        self.addCleanup(patcher.stop)

    def register(self):
        return q.register(self.report,"a"*40,e.Cache(self.src.root,readonly=True),self.ro)

    def inspect(self,report_doc=None):
        with patch.object(q,"consume_one",side_effect=AssertionError("consume invoked")), \
             patch.object(q,"directories",side_effect=AssertionError("directory creation invoked")), \
             patch.object(q,"proof_pins",side_effect=AssertionError("source inspection invoked")), \
             patch.object(e,"controller_lock",side_effect=AssertionError("lock invoked")):
            return a.summarize(self.ro,self.report if report_doc is None else report_doc)

    def test_no_queue_does_not_create_directories(self):
        before=sorted(str(p) for p in self.dst.root.rglob("*"))
        result=self.inspect()
        self.assertEqual(result["queue_observation"],"not_present")
        self.assertEqual(result["requests"],[])
        self.assertEqual(before,sorted(str(p) for p in self.dst.root.rglob("*")))
        self.assertFalse(result["source_cache_inspected"])
        self.assertFalse(result["scientific_recomputation"])
        self.assertFalse(result["qualification_claim"])

    def test_registration_does_not_imply_destination_or_publication(self):
        pin=self.register()
        # Even an absent source root is not opened by this audit.
        self.src.root.rename(self.root/"source-moved")
        before={str(p):p.read_bytes() for p in self.dst.root.rglob("*.json")}
        result=self.inspect()
        row=result["requests"][0]
        self.assertEqual(row["request_sha256"],pin)
        self.assertEqual(row["completion_status"],"missing")
        self.assertEqual(row["destination_proof_bytes"],{"missing":1})
        self.assertEqual(row["signed_retry_bytes"],{"missing":1})
        self.assertFalse(row["recorded_completion_byte_mismatch"])
        self.assertNotIn(str(self.root),json.dumps(result))
        self.assertEqual(before,{str(p):p.read_bytes() for p in self.dst.root.rglob("*.json")})

    def test_interrupted_append_and_later_publication_remain_distinct(self):
        pin=self.register()
        self.dst.put(self.base,"covered",self.retry)
        row=self.inspect()["requests"][0]
        self.assertEqual(row["destination_proof_bytes"],{"matches":1})
        self.assertEqual(row["completion_status"],"missing")
        self.assertEqual(row["signed_retry_bytes"],{"missing":1})
        requests,completed=q.directories(self.dst)
        with e.controller_lock(self.dst.root) as lock:
            completion=q.consume_one(self.report,"b"*40,self.dst,lock,
                                      requests/(pin+".json"),completed)
        self.assertEqual(completion["imported"],0)
        row=self.inspect()["requests"][0]
        self.assertEqual(row["completion_status"],"recorded")
        self.assertEqual(row["recorded_verified"],1)
        self.assertEqual(row["recorded_imported"],0)
        self.assertFalse(row["recorded_completion_byte_mismatch"])
        e.apply(self.report,self.dst)
        self.assertEqual(self.inspect()["requests"][0]["signed_retry_bytes"],{"matches":1})

    def test_completion_without_matching_destination_is_visible(self):
        pin=self.register()
        requests,completed=q.directories(self.dst)
        q.append_record(completed/(pin+".json"),{
            "schema":q.COMPLETION,"request_sha256":pin,"snapshot":"b"*40,
            "verified":1,"imported":1})
        row=self.inspect()["requests"][0]
        self.assertEqual(row["completion_status"],"recorded")
        self.assertTrue(row["recorded_completion_byte_mismatch"])
        self.assertEqual(row["destination_proof_bytes"],{"missing":1})
        self.dst.put(self.base,"covered",self.retry)
        path=self.dst.path(self.retry["binding_sha256"],retry=True)
        path.write_bytes(path.read_bytes()+b" ")
        row=self.inspect()["requests"][0]
        self.assertTrue(row["recorded_completion_byte_mismatch"])
        self.assertEqual(row["destination_proof_bytes"],{"differs":1})

    def test_invalid_request_completion_orphan_and_unexpected_entries(self):
        pin=self.register()
        requests,completed=q.directories(self.dst)
        q.append_record(completed/(pin+".json"),{"schema":"wrong"})
        q.append_record(completed/("0"*64+".json"),{"schema":"orphan"})
        q.append_record(requests/("1"*64+".json"),{})
        (requests/".retry-import-uncommitted").write_text("partial")
        result=self.inspect()
        self.assertEqual(result["request_statuses"],
                         {"invalid":1,"verified_record_identity":1})
        self.assertEqual(result["completion_statuses"],{"not_checked":1,"invalid":1})
        self.assertEqual(result["orphan_completion_records"],1)
        self.assertEqual(result["unexpected_request_entries"],1)

    def test_readonly_directory_and_record_symlink_refusal(self):
        pin=self.register()
        requests,completed=q.directories(self.dst)
        path=requests/(pin+".json")
        alternate=self.root/"alternate"
        alternate.write_bytes(path.read_bytes())
        alternate.chmod(0o600)
        path.unlink()
        path.symlink_to(alternate)
        self.assertEqual(self.inspect()["request_statuses"],{"invalid":1})
        completed.rmdir()
        completed.symlink_to(requests,target_is_directory=True)
        with self.assertRaises(ValueError):
            self.inspect()

    def test_partial_queue_directory_is_not_reported_as_absent(self):
        requests,completed=q.directories(self.dst)
        completed.rmdir()
        result=self.inspect()
        self.assertEqual(result["queue_observation"],"incomplete")
        self.assertFalse(completed.exists())
        with self.assertRaisesRegex(ValueError,"read-only"):
            a.summarize(self.dst,self.report)

    def test_signed_and_destination_digests_are_independent(self):
        self.register()
        other=e.Cache(self.root/"other")
        other.put(self.base,"covered",self.prior)
        alternative={**self.retry,"value":3.}
        other.put(self.base,"covered",alternative)
        signed=report(self.base)
        e.apply(signed,other)
        self.dst.put(self.base,"covered",self.retry)
        row=self.inspect(signed)["requests"][0]
        self.assertEqual(row["destination_proof_bytes"],{"matches":1})
        self.assertEqual(row["signed_retry_bytes"],{"differs":1})

    def test_observation_bounds_fail_without_writing(self):
        self.register()
        with patch.object(a,"MAX_RECORDS",0):
            with self.assertRaisesRegex(ValueError,"record budget"):
                self.inspect()
        with patch.object(a,"MAX_PROOF_REFERENCES",0):
            with self.assertRaisesRegex(ValueError,"proof-reference budget"):
                self.inspect()
