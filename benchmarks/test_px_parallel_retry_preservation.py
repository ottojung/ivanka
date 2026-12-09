import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock,patch

from assembler_bench import px_parallel_supervisor as p
from assembler_bench import px_attempt_retention as retention
from assembler_bench import px_retention
from fail_closed_guard import resource_pool
from fail_closed_guard.resource_budget import Request,PX
from benchmarks.kernel_accounting.profile import ResourceProfile


class ExactParallelRetryTests(unittest.TestCase):
    def test_closed_attempt_while_unrelated_worker_holds_barrier(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve()
            (root/"state/parallel-claims").mkdir(parents=True)
            (root/"receipts").mkdir()
            arm={"tool_id":"opaque","cohort":"physical","alias":"PX-R001"}
            output=root/"outputs/opaque-PX-R001";output.mkdir(parents=True)
            (output/"marker").write_text("prior scientific evidence")
            receipt={"outcome":"failure","failure_reason":"identity_lost","attempt":1}
            path=p.sched.receipt_path(root,arm);path.write_text(json.dumps(receipt))
            request=Request(p.request_key(arm),PX,ResourceProfile(10,4_000_000_000,True))
            sup=MagicMock(root=root,registry=root/"registry")
            sup._stopped.return_value=False
            archive=root/"outputs/attempts/opaque-PX-R001.attempt-001"
            def preserve(_arm,_attempt):
                archive.parent.mkdir(exist_ok=True)
                output.rename(archive)
            sup._preserve_attempt.side_effect=preserve
            with patch.object(p.sched,"verify_receipt",return_value=receipt), \
                 patch.object(p.sup,"eligibility_fingerprint",return_value="pin"), \
                 patch.object(retention,"_reports",return_value={}), \
                 patch.object(retention,"_leases",return_value={}), \
                 patch.object(retention,"_bound_report",return_value=("a"*64,{"released_lease":"b"*64})), \
                 patch.object(px_retention,"_observed_dead",return_value=True) as dead, \
                 patch("benchmarks.migrate_scratch_archives._active_fds",return_value=None), \
                 resource_pool.locked(root/".global-worker.lock",shared=True):
                claim=resource_pool._path(root,request.key)
                claim.write_text("{}")
                self.assertFalse(p.prepare_parallel_retry(sup,arm,receipt,request,"pin"))
                claim.unlink()
                dead.return_value=False
                self.assertFalse(p.prepare_parallel_retry(sup,arm,receipt,request,"pin"))
                self.assertTrue(output.exists())
                dead.return_value=True
                self.assertTrue(p.prepare_parallel_retry(sup,arm,receipt,request,"pin"))
                self.assertEqual((archive/"marker").read_text(),"prior scientific evidence")
                self.assertEqual(json.loads(path.read_text()),receipt)
                self.assertEqual(len(list((root/"state/parallel-retry-preservation").glob("*.json"))),1)
                self.assertFalse(p.prepare_parallel_retry(sup,arm,dict(receipt,outcome="success"),request,"pin"))


class WatchdogEvidenceRetryBindingTests(unittest.TestCase):
    def test_failed_watchdog_report_binds_only_for_retry(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve()
            cid="1"*64
            log=root/"run-example.log"
            log.write_bytes(b"terminal launcher log")
            digest=hashlib.sha256(log.read_bytes()).hexdigest()
            record=dict(tool_id="skesa",outcome="failure",
                        failure_reason="watchdog_evidence_unreadable",
                        runner_receipt_sha256=digest)
            absence=dict(pilot_container_id=cid,fresh_absence_check=True)
            report=dict(tool="skesa",mode="pilot",status="failed",
                        reason="watchdog_evidence_unreadable",bound_cid=cid,
                        pilot_cleanup=absence,
                        guard_result=dict(cid=cid,teardown=dict(
                            cid=cid,container_removed=True,
                            fresh_absence_check=True)))
            path=log.with_suffix(".json")
            path.write_text(json.dumps(report))
            active=dict(state="active",owner="example",cid=cid)
            release=dict(state="released",owner="example",cid=cid,proof=absence)
            leases={"example": [("active",active),("released",release)]}
            reports={digest: [(path,report)]}
            with self.assertRaisesRegex(ValueError,"terminal CID"):
                retention._bound_report(root,record,reports,leases)
            self.assertEqual(retention._bound_report(
                root,record,reports,leases,allow_watchdog_failed=True)[0],cid)
            for change in ({"reason":"error"},
                           {"pilot_cleanup":dict(absence,pilot_container_id="2"*64)},
                           {"bound_cid":"2"*64}):
                bad=dict(report,**change)
                with self.assertRaisesRegex(ValueError,"terminal CID"):
                    retention._bound_report(root,record,{digest: [(path,bad)]},
                                            leases,allow_watchdog_failed=True)
            with self.assertRaisesRegex(ValueError,"not released"):
                retention._bound_report(root,record,reports,
                                        {"example": [("active",active)]},
                                        allow_watchdog_failed=True)
