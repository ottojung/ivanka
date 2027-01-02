import hashlib
import json
import os
from pathlib import Path
import tempfile
import time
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

    def test_closed_attempt_without_output_or_archive_is_preservable(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve()
            (root/"state/parallel-claims").mkdir(parents=True)
            (root/"receipts").mkdir()
            arm={"tool_id":"opaque","cohort":"physical","alias":"PX-R001"}
            receipt={"outcome":"failure","failure_reason":"watchdog_evidence_unreadable",
                     "attempt":1}
            path=p.sched.receipt_path(root,arm);path.write_text(json.dumps(receipt))
            request=Request(p.request_key(arm),PX,ResourceProfile(10,4_000_000_000,True))
            sup=MagicMock(root=root,registry=root/"registry")
            sup._stopped.return_value=False
            with patch.object(p.sched,"verify_receipt",return_value=receipt), \
                 patch.object(p.sup,"eligibility_fingerprint",return_value="pin"), \
                 patch.object(retention,"_reports",return_value={}), \
                 patch.object(retention,"_leases",return_value={}), \
                 patch.object(retention,"_bound_report",return_value=("a"*64,{"released_lease":"b"*64})), \
                 patch.object(px_retention,"_observed_dead",return_value=True), \
                 patch("benchmarks.migrate_scratch_archives._active_fds",return_value=None), \
                 resource_pool.locked(root/".global-worker.lock",shared=True):
                self.assertTrue(p.prepare_parallel_retry(sup,arm,receipt,request,"pin"))
            sup._preserve_attempt.assert_called_once_with(arm,1)
            marker=(root/"state/parallel-retry-preservation"/
                    (hashlib.sha256(request.key.encode()).hexdigest()+".attempt-001.json"))
            self.assertEqual(json.loads(marker.read_text())["container_id"],"a"*64)

    def test_unreadable_preservation_marker_is_replaced_after_exact_proof(self):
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
            audits=root/"state/parallel-retry-preservation";audits.mkdir(parents=True)
            key=hashlib.sha256(request.key.encode()).hexdigest()
            marker=audits/(key+".attempt-001.json")
            marker.write_bytes(b"")  # interrupted pre-atomic write
            with patch.object(p.sched,"verify_receipt",return_value=receipt), \
                 patch.object(p.sup,"eligibility_fingerprint",return_value="pin"), \
                 patch.object(retention,"_reports",return_value={}), \
                 patch.object(retention,"_leases",return_value={}), \
                 patch.object(retention,"_bound_report",return_value=("a"*64,{"released_lease":"b"*64})), \
                 patch.object(px_retention,"_observed_dead",return_value=True), \
                 patch("benchmarks.migrate_scratch_archives._active_fds",return_value=None), \
                 resource_pool.locked(root/".global-worker.lock",shared=True):
                self.assertTrue(p.prepare_parallel_retry(sup,arm,receipt,request,"pin"))
            self.assertTrue(archive.is_dir())
            audit=json.loads(marker.read_text())
            self.assertEqual(audit["receipt_id"],"opaque-physical-PX-R001")
            self.assertEqual(audit["container_id"],"a"*64)

    def test_unreadable_marker_with_preserved_archive_and_empty_output(self):
        # Live shape: the previous attempt is already archived and the
        # canonical output is an empty directory, so preservation is a
        # no-op; an interrupted marker write must not wedge the arm.
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve()
            (root/"state/parallel-claims").mkdir(parents=True)
            (root/"receipts").mkdir()
            arm={"tool_id":"opaque","cohort":"physical","alias":"PX-R001"}
            receipt={"outcome":"failure","failure_reason":"identity_lost",
                     "attempt":1}
            path=p.sched.receipt_path(root,arm)
            path.write_text(json.dumps(receipt))
            output=root/"outputs/opaque-PX-R001"
            output.mkdir(parents=True)
            archive=root/"outputs/attempts/opaque-PX-R001.attempt-001"
            archive.mkdir(parents=True)
            (archive/"terminal_evidence.json").write_text("{}")
            request=Request(p.request_key(arm),PX,
                            ResourceProfile(10,4_000_000_000,True))
            sup=MagicMock(root=root,registry=root/"registry")
            sup._stopped.return_value=False
            sup._preserve_attempt.side_effect=lambda _arm,_attempt: None
            audits=root/"state/parallel-retry-preservation"
            audits.mkdir(parents=True)
            key=hashlib.sha256(request.key.encode()).hexdigest()
            marker=audits/(key+".attempt-001.json")
            marker.write_bytes(b"")  # interrupted pre-atomic write
            with patch.object(p.sched,"verify_receipt",return_value=receipt), \
                 patch.object(p.sup,"eligibility_fingerprint",return_value="pin"), \
                 patch.object(retention,"_reports",return_value={}), \
                 patch.object(retention,"_leases",return_value={}), \
                 patch.object(retention,"_bound_report",return_value=("a"*64,{"released_lease":"b"*64})), \
                 patch.object(px_retention,"_observed_dead",return_value=True), \
                 patch("benchmarks.migrate_scratch_archives._active_fds",return_value=None), \
                 resource_pool.locked(root/".global-worker.lock",shared=True):
                self.assertTrue(p.prepare_parallel_retry(
                    sup,arm,receipt,request,"pin"))
            sup._preserve_attempt.assert_called_once_with(arm,1)
            self.assertEqual(json.loads(marker.read_text())["container_id"],
                             "a"*64)

    def test_unreadable_marker_with_preserved_archive_and_pending_output(self):
        # The canonical output has real bytes while its attempt archive
        # already exists: preservation is ambiguous and stays refused.
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve()
            (root/"state/parallel-claims").mkdir(parents=True)
            (root/"receipts").mkdir()
            arm={"tool_id":"opaque","cohort":"physical","alias":"PX-R001"}
            receipt={"outcome":"failure","failure_reason":"identity_lost",
                     "attempt":1}
            path=p.sched.receipt_path(root,arm)
            path.write_text(json.dumps(receipt))
            output=root/"outputs/opaque-PX-R001"
            output.mkdir(parents=True)
            (output/"pending.bin").write_bytes(b"unrecorded attempt output")
            archive=root/"outputs/attempts/opaque-PX-R001.attempt-001"
            archive.mkdir(parents=True)
            (archive/"terminal_evidence.json").write_text("{}")
            request=Request(p.request_key(arm),PX,
                            ResourceProfile(10,4_000_000_000,True))
            sup=MagicMock(root=root,registry=root/"registry")
            sup._stopped.return_value=False
            audits=root/"state/parallel-retry-preservation"
            audits.mkdir(parents=True)
            key=hashlib.sha256(request.key.encode()).hexdigest()
            marker=audits/(key+".attempt-001.json")
            marker.write_bytes(b"")
            with patch.object(p.sched,"verify_receipt",return_value=receipt), \
                 patch.object(p.sup,"eligibility_fingerprint",return_value="pin"), \
                 patch.object(retention,"_reports",return_value={}), \
                 patch.object(retention,"_leases",return_value={}), \
                 patch.object(retention,"_bound_report",return_value=("a"*64,{"released_lease":"b"*64})), \
                 patch.object(px_retention,"_observed_dead",return_value=True), \
                 patch("benchmarks.migrate_scratch_archives._active_fds",return_value=None), \
                 resource_pool.locked(root/".global-worker.lock",shared=True):
                self.assertFalse(p.prepare_parallel_retry(
                    sup,arm,receipt,request,"pin"))
            sup._preserve_attempt.assert_not_called()
            self.assertEqual(marker.read_bytes(),b"")

    def test_legacy_reconciled_attempt_without_bound_cid(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve()
            (root/"state/parallel-claims").mkdir(parents=True)
            (root/"receipts").mkdir()
            arm={"tool_id":"opaque","cohort":"physical","alias":"PX-R001"}
            output=root/"outputs/opaque-PX-R001";output.mkdir(parents=True)
            (output/"marker").write_text("prior scientific evidence")
            receipt={"outcome":"failure","failure_reason":"binding_unavailable",
                     "attempt":1,"runner_receipt_sha256":"e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"}
            path=p.sched.receipt_path(root,arm);path.write_text(json.dumps(receipt))
            request=Request(p.request_key(arm),PX,ResourceProfile(10,4_000_000_000,True))
            lease_id="opaque-1790000000000000001"
            claim={"lease_id":lease_id,"lease_owner":lease_id,
                   "request":{"key":request.key},"token":"token"}
            claim_bytes=json.dumps(claim,sort_keys=True).encode()
            claim_sha=hashlib.sha256(claim_bytes).hexdigest()
            proof={"method":"legacy_interrupted_currently_quiescent",
                   "claim_sha256":claim_sha,
                   "receipt_sha256":hashlib.sha256(path.read_bytes()).hexdigest(),
                   "historical_spawn":"unknown","current_quiescence":True,
                   "kernel_enforcement":False}
            archive_dir=root/"state/parallel-interrupted-retirement"/claim_sha
            archive_dir.mkdir(parents=True)
            (archive_dir/("9"*64+".json")).write_bytes(claim_bytes)
            record={"schema":"ivanka.parallel.interrupted-claim-retirement.v1",
                    "claim":claim,"claim_sha256":claim_sha,"proof":proof}
            marker=archive_dir/"retirement.json"
            marker.write_text(json.dumps(record))
            cidfile=root/("pilot-"+lease_id+".cid")
            rows=[{"schema":retention.LEASE_SCHEMA,"state":"active","mode":"pilot",
                   "lease":lease_id,"owner":lease_id,"cid":None,"pid":None,
                   "fingerprint":None,"cidfile":str(cidfile),"at_utc":1.0},
                  {"schema":retention.LEASE_SCHEMA,"state":"reconciled",
                   "lease":lease_id,"owner":lease_id,"cid":None,
                   "reason":proof["method"],"proof":proof,"at_utc":2.0}]
            (root/".worker-lease.jsonl").write_text(
                "".join(json.dumps(row)+"\n" for row in rows))
            sup=MagicMock(root=root,registry=root/"registry")
            sup._stopped.return_value=False
            archive=root/"outputs/attempts/opaque-PX-R001.attempt-001"
            def preserve(_arm,_attempt):
                archive.parent.mkdir(exist_ok=True)
                output.rename(archive)
            sup._preserve_attempt.side_effect=preserve
            with patch.object(p.sched,"verify_receipt",return_value=receipt), \
                 patch.object(p.sup,"eligibility_fingerprint",return_value="pin"), \
                 patch.object(retention,"_bound_report",
                              side_effect=ValueError("ambiguous or missing launcher report")), \
                 patch("benchmarks.migrate_scratch_archives._active_fds",return_value=None), \
                 resource_pool.locked(root/".global-worker.lock",shared=True):
                cidfile.write_text("d"*64)
                self.assertFalse(p.prepare_parallel_retry(sup,arm,receipt,request,"pin"))
                self.assertTrue(output.exists())
                cidfile.unlink()
                record["proof"]=dict(proof,receipt_sha256="0"*64)
                marker.write_text(json.dumps(record))
                self.assertFalse(p.prepare_parallel_retry(sup,arm,receipt,request,"pin"))
                self.assertTrue(output.exists())
                record["proof"]=proof
                marker.write_text(json.dumps(record))
                self.assertTrue(p.prepare_parallel_retry(sup,arm,receipt,request,"pin"))
                self.assertEqual((archive/"marker").read_text(),"prior scientific evidence")
                audits=list((root/"state/parallel-retry-preservation").glob("*.json"))
                self.assertEqual(len(audits),1)
                audit=json.loads(audits[0].read_text())
                self.assertIsNone(audit["container_id"])
                self.assertEqual(audit["legacy_lease_id"],lease_id)
                self.assertEqual(audit["legacy_claim_sha256"],claim_sha)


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
                           {"bound_cid":"2"*64},
                           {"pilot_cleanup_error":"podman info failed"}):
                bad=dict(report,**change)
                with self.assertRaisesRegex(ValueError,"terminal CID"):
                    retention._bound_report(root,record,{digest: [(path,bad)]},
                                            leases,allow_watchdog_failed=True)
            with self.assertRaisesRegex(ValueError,"not released"):
                retention._bound_report(root,record,reports,
                                        {"example": [("active",active)]},
                                        allow_watchdog_failed=True)
            # A reconciled lease is not a release: even a proven-absent close
            # leaves the parallel retry to the exclusive idle boundary.
            with self.assertRaisesRegex(ValueError,"not released"):
                retention._bound_report(root,record,reports,
                                        {"example": [("active",active),
                                                     ("reconciled",dict(
                                                         release,state="reconciled",
                                                         reason="proven_absent"))]},
                                        allow_watchdog_failed=True)

    def test_watchdog_fail_closed_binds_only_for_retry_preservation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve()
            cid="1"*64
            log=root/"run-example.log"
            log.write_bytes(b"terminal launcher log")
            digest=hashlib.sha256(log.read_bytes()).hexdigest()
            record=dict(tool_id="fermi-lite",outcome="failure",
                        failure_reason="watchdog_fail_closed",
                        runner_receipt_sha256=digest)
            absence=dict(pilot_container_id=cid,fresh_absence_check=True)
            report=dict(tool="fermi-lite",mode="pilot",status="failed",
                        reason="watchdog_fail_closed",bound_cid=cid,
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
            # Storage deletion keeps its narrower watchdog rule.
            with self.assertRaisesRegex(ValueError,"terminal CID"):
                retention._bound_report(root,record,reports,leases,
                                        allow_watchdog_failed=True)
            bound,binding=retention._bound_report(
                root,record,reports,leases,allow_watchdog_failed=True,
                allow_watchdog_retry_reasons=True)
            self.assertEqual(bound,cid)
            self.assertIn("released_lease",binding)
            bad=dict(report,bound_cid="2"*64)
            with self.assertRaisesRegex(ValueError,"terminal CID"):
                retention._bound_report(root,record,{digest: [(path,bad)]},
                                        leases,allow_watchdog_failed=True,
                                        allow_watchdog_retry_reasons=True)

    def test_reconciled_lease_retry_requires_exact_cid_proof(self):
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
            path=log.with_suffix(".json");path.write_text(json.dumps(report))
            active=dict(state="active",owner="example",cid=cid)
            reconciled=dict(state="reconciled",owner="example",cid=cid,
                            reason="proven_absent")
            leases={"example": [("active",active),("reconciled",reconciled)]}
            reports={digest: [(path,report)]}
            with self.assertRaisesRegex(ValueError,"not released"):
                retention._bound_report(root,record,reports,leases,
                                        allow_watchdog_failed=True,
                                        retry_absence=lambda _value: False)
            bound,binding=retention._bound_report(
                root,record,reports,leases,allow_watchdog_failed=True,
                retry_absence=lambda value: value==cid)
            self.assertEqual(bound,cid)
            self.assertEqual(binding["lease_state"],"reconciled")

    def test_failed_launcher_cleanup_retry_requires_fresh_absence(self):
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
                        pilot_cleanup_error="podman info failed",
                        guard_result=dict(cid=cid,teardown=None))
            path=log.with_suffix(".json");path.write_text(json.dumps(report))
            active=dict(state="active",owner="example",cid=cid)
            release=dict(state="released",owner="example",cid=cid,proof=absence)
            leases={"example": [("active",active),("released",release)]}
            reports={digest: [(path,report)]}
            with self.assertRaisesRegex(ValueError,"terminal CID"):
                retention._bound_report(root,record,reports,leases,
                                        allow_watchdog_failed=True,
                                        retry_absence=lambda _value: False)
            bound,binding=retention._bound_report(
                root,record,reports,leases,allow_watchdog_failed=True,
                retry_absence=lambda value: value==cid)
            self.assertEqual(bound,cid)
            self.assertTrue(binding["retry_absence_check"])
            self.assertEqual(binding["launcher_cleanup_error"],"podman info failed")


class TerminalEvidenceRetryTests(unittest.TestCase):
    """A sealed terminal record is an exact launcher identity when the
    ordinary launcher report cannot be bound."""

    def make_root(self,tmp):
        root=Path(tmp).resolve()
        (root/"state/parallel-claims").mkdir(parents=True)
        (root/"receipts").mkdir()
        (root/".worker-lease.jsonl").write_text("")
        arm={"tool_id":"opaque","cohort":"physical","alias":"PX-R001"}
        receipt={"outcome":"failure","failure_reason":"identity_lost",
                 "attempt":1,
                 "runner_receipt_sha256":hashlib.sha256(b"").hexdigest()}
        path=p.sched.receipt_path(root,arm)
        path.write_text(json.dumps(receipt))
        output=root/"outputs/opaque-PX-R001"
        output.mkdir(parents=True)
        cid="a"*64
        self.write_evidence(root,arm,path,receipt,cid)
        return root,arm,receipt,path,output,cid

    def write_evidence(self,root,arm,path,receipt,cid,**changes):
        output=root/"outputs"/("opaque-PX-R001")
        evidence={"schema":"ivanka.retention.terminal.v1","sealed":True,
                  "launcher_container_id":cid,"failure":receipt,
                  "source_hashes":{
                      "launcher_container_id":cid,
                      "receipt":hashlib.sha256(path.read_bytes()).hexdigest(),
                      "launcher_log":receipt["runner_receipt_sha256"]}}
        evidence.update(changes)
        (output/"terminal_evidence.json").write_text(json.dumps(evidence))
        digest=hashlib.sha256((output/"terminal_evidence.json").read_bytes()).hexdigest()
        (output/"terminal_evidence.json.sha256").write_text(digest+"\n")

    def prepare(self,root,arm,receipt,*,dead=True,preserve=True):
        request=Request(p.request_key(arm),PX,ResourceProfile(10,4_000_000_000,True))
        sup=MagicMock(root=root,registry=root/"registry")
        sup._stopped.return_value=False
        archive=root/"outputs/attempts/opaque-PX-R001.attempt-001"
        if preserve:
            def preserve_attempt(_arm,_attempt):
                archive.parent.mkdir(exist_ok=True)
                (root/"outputs/opaque-PX-R001").rename(archive)
            sup._preserve_attempt.side_effect=preserve_attempt
        with patch.object(p.sched,"verify_receipt",return_value=receipt), \
             patch.object(p.sup,"eligibility_fingerprint",return_value="pin"), \
             patch.object(retention,"_bound_report",
                          side_effect=ValueError("ambiguous or missing launcher report")), \
             patch.object(p,"_legacy_reconciled_proof",
                          side_effect=ValueError("no legacy retirement")), \
             patch.object(px_retention,"_observed_dead",return_value=dead), \
             patch("benchmarks.migrate_scratch_archives._active_fds",return_value=None), \
             resource_pool.locked(root/".global-worker.lock",shared=True):
            return p.prepare_parallel_retry(sup,arm,receipt,request,"pin"),archive

    def test_sealed_terminal_evidence_recovers_the_exact_launcher_cid(self):
        with tempfile.TemporaryDirectory() as tmp:
            root,arm,receipt,path,output,cid=self.make_root(tmp)
            self.assertTrue(self.prepare(root,arm,receipt)[0])
            archive=root/"outputs/attempts/opaque-PX-R001.attempt-001"
            self.assertTrue((archive/"terminal_evidence.json").is_file())
            marker=(root/"state/parallel-retry-preservation"/
                    (hashlib.sha256(p.request_key(arm).encode()).hexdigest()
                     +".attempt-001.json"))
            audit=json.loads(marker.read_text())
            self.assertEqual(audit["container_id"],cid)
            self.assertEqual(audit["launcher_container_id"],cid)
            self.assertEqual(json.loads(path.read_text()),receipt)

    def test_preserved_archive_terminal_evidence_recovers_the_exact_cid(self):
        with tempfile.TemporaryDirectory() as tmp:
            root,arm,receipt,path,output,cid=self.make_root(tmp)
            archive=root/"outputs/attempts/opaque-PX-R001.attempt-001"
            archive.parent.mkdir(parents=True)
            output.rename(archive)
            self.assertFalse(output.exists())
            self.assertTrue(self.prepare(root,arm,receipt,preserve=False)[0])
            marker=(root/"state/parallel-retry-preservation"/
                    (hashlib.sha256(p.request_key(arm).encode()).hexdigest()
                     +".attempt-001.json"))
            audit=json.loads(marker.read_text())
            self.assertEqual(audit["container_id"],cid)
            self.assertEqual(audit["terminal_evidence"],
                             hashlib.sha256(
                                 (archive/"terminal_evidence.json").read_bytes()
                             ).hexdigest())

    def test_archive_terminal_evidence_must_bind_the_canonical_receipt(self):
        with tempfile.TemporaryDirectory() as tmp:
            root,arm,receipt,path,output,cid=self.make_root(tmp)
            archive=root/"outputs/attempts/opaque-PX-R001.attempt-001"
            archive.parent.mkdir(parents=True)
            output.rename(archive)
            document=json.loads((archive/"terminal_evidence.json").read_text())
            document["source_hashes"]["receipt"]="0"*64
            (archive/"terminal_evidence.json").write_text(json.dumps(document))
            digest=hashlib.sha256(
                (archive/"terminal_evidence.json").read_bytes()).hexdigest()
            (archive/"terminal_evidence.json.sha256").write_text(digest+"\n")
            self.assertFalse(self.prepare(root,arm,receipt,preserve=False)[0])
            self.assertFalse((root/"state/parallel-retry-preservation").exists())

    def test_unbound_or_changed_terminal_evidence_is_refused(self):
        mutations=(
            {"launcher_container_id":"b"*64},
            {"sealed":False},
        )
        for change in mutations:
            with self.subTest(change=change), tempfile.TemporaryDirectory() as tmp:
                root,arm,receipt,path,output,cid=self.make_root(tmp)
                document=json.loads((output/"terminal_evidence.json").read_text())
                document.update(change)
                (output/"terminal_evidence.json").write_text(json.dumps(document))
                digest=hashlib.sha256((output/"terminal_evidence.json").read_bytes()).hexdigest()
                (output/"terminal_evidence.json.sha256").write_text(digest+"\n")
                self.assertFalse(self.prepare(root,arm,receipt)[0])
                self.assertTrue(output.is_dir())
                self.assertFalse((root/"state/parallel-retry-preservation").exists())
        for change in ({"receipt":"0"*64},
                       {"launcher_log":"1"*64},
                       {"launcher_container_id":"b"*64}):
            with self.subTest(source=change), tempfile.TemporaryDirectory() as tmp:
                root,arm,receipt,path,output,cid=self.make_root(tmp)
                document=json.loads((output/"terminal_evidence.json").read_text())
                document["source_hashes"].update(change)
                (output/"terminal_evidence.json").write_text(json.dumps(document))
                digest=hashlib.sha256((output/"terminal_evidence.json").read_bytes()).hexdigest()
                (output/"terminal_evidence.json.sha256").write_text(digest+"\n")
                self.assertFalse(self.prepare(root,arm,receipt)[0])
                self.assertTrue(output.is_dir())
        with tempfile.TemporaryDirectory() as tmp:
            root,arm,receipt,path,output,cid=self.make_root(tmp)
            self.assertFalse(self.prepare(root,arm,receipt,dead=False)[0])
            self.assertTrue(output.is_dir())
            self.assertFalse((root/"state/parallel-retry-preservation").exists())

    def test_stale_sidecar_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            root,arm,receipt,path,output,cid=self.make_root(tmp)
            (output/"terminal_evidence.json.sha256").write_text("0"*64+"\n")
            self.assertFalse(self.prepare(root,arm,receipt)[0])
            self.assertTrue(output.is_dir())

    def test_mismatched_failure_payload_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            root,arm,receipt,path,output,cid=self.make_root(tmp)
            document=json.loads((output/"terminal_evidence.json").read_text())
            document["failure"]=dict(receipt,attempt=999)
            (output/"terminal_evidence.json").write_text(json.dumps(document))
            digest=hashlib.sha256((output/"terminal_evidence.json").read_bytes()).hexdigest()
            (output/"terminal_evidence.json.sha256").write_text(digest+"\n")
            self.assertFalse(self.prepare(root,arm,receipt)[0])
            self.assertTrue(output.is_dir())

    def test_non_object_seal_is_refused_without_raising(self):
        with tempfile.TemporaryDirectory() as tmp:
            root,arm,receipt,path,output,cid=self.make_root(tmp)
            (output/"terminal_evidence.json").write_text("[1, 2]\n")
            digest=hashlib.sha256((output/"terminal_evidence.json").read_bytes()).hexdigest()
            (output/"terminal_evidence.json.sha256").write_text(digest+"\n")
            self.assertFalse(self.prepare(root,arm,receipt)[0])
            self.assertTrue(output.is_dir())


class AlreadyPreservedAttemptTests(unittest.TestCase):
    """An exact audit plus its archive prove the attempt was preserved."""

    def make_root(self, tmp):
        root=Path(tmp).resolve()
        (root/"state/parallel-claims").mkdir(parents=True)
        (root/"receipts").mkdir()
        arm={"tool_id":"opaque","cohort":"physical","alias":"PX-R001"}
        receipt={"outcome":"failure","failure_reason":"identity_lost","attempt":1}
        path=p.sched.receipt_path(root,arm)
        path.write_text(json.dumps(receipt))
        output=root/"outputs/opaque-PX-R001"
        output.mkdir(parents=True)
        archive=root/"outputs/attempts/opaque-PX-R001.attempt-001"
        archive.mkdir(parents=True)
        (archive/"terminal_evidence.json").write_text("{}")
        old=time.time()-1000
        for item in [archive,*archive.rglob("*")]:
            os.utime(item,(old,old))
        request=Request(p.request_key(arm),PX,
                        ResourceProfile(10,4_000_000_000,True))
        key=hashlib.sha256(request.key.encode()).hexdigest()
        audits=root/"state/parallel-retry-preservation"
        audits.mkdir(parents=True)
        cid="a"*64
        audit={"schema":"ivanka.px.parallel-retry-preservation.v1",
               "receipt_id":p.sched.receipt_id(arm),"attempt":1,
               "receipt_sha256":hashlib.sha256(path.read_bytes()).hexdigest(),
               "container_id":cid,"released_lease":"b"*64}
        marker=audits/(key+".attempt-001.json")
        marker.write_text(json.dumps(audit))
        return root,arm,receipt,path,output,archive,request,cid,marker,audit

    def prepare(self, root, arm, receipt, request, cid, *, dead=True):
        sup=MagicMock(root=root,registry=root/"registry")
        sup._stopped.return_value=False
        with patch.object(p.sched,"verify_receipt",return_value=receipt), \
             patch.object(p.sup,"eligibility_fingerprint",return_value="pin"), \
             patch.object(retention,"_reports",return_value={}), \
             patch.object(retention,"_leases",return_value={}), \
             patch.object(retention,"_bound_report",
                          return_value=(cid,{"released_lease":"b"*64})), \
             patch.object(px_retention,"_observed_dead",return_value=dead), \
             patch("benchmarks.migrate_scratch_archives._active_fds",
                   return_value=None), \
             resource_pool.locked(root/".global-worker.lock",shared=True):
            return p.prepare_parallel_retry(
                sup,arm,receipt,request,"pin"), sup

    def test_later_output_beside_exact_audit_is_quarantined(self):
        with tempfile.TemporaryDirectory() as tmp:
            (root,arm,receipt,path,output,archive,request,cid,
             marker,audit)=self.make_root(tmp)
            payload=b"later attempt output"
            (output/"result.bin").write_bytes(payload)
            preserved,sup=self.prepare(root,arm,receipt,request,cid)
            self.assertTrue(preserved)
            sup._preserve_attempt.assert_not_called()
            self.assertFalse(output.exists())
            manifests=list((root/"state/parallel-unrecorded-attempts")
                           .glob("*.attempt-002.*.json"))
            self.assertEqual(len(manifests),1)
            record=json.loads(manifests[0].read_text())
            self.assertEqual(record["preserved_attempt"],1)
            self.assertEqual(record["unrecorded_attempt"],2)
            self.assertEqual(record["entries"],
                             [["result.bin","file",len(payload),
                               hashlib.sha256(payload).hexdigest()]])
            target=manifests[0].with_suffix("")
            self.assertEqual((target/"result.bin").read_bytes(),payload)
            self.assertEqual(json.loads(marker.read_text()),audit)
            self.assertEqual(json.loads(path.read_text()),receipt)

    def test_output_entry_older_than_archive_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            (root,arm,receipt,path,output,archive,request,cid,
             marker,audit)=self.make_root(tmp)
            stale=output/"stale.bin"
            stale.write_bytes(b"cannot be the later attempt")
            old=time.time()-2000
            os.utime(stale,(old,old))
            preserved,sup=self.prepare(root,arm,receipt,request,cid)
            self.assertFalse(preserved)
            sup._preserve_attempt.assert_not_called()
            self.assertTrue(stale.is_file())
            self.assertFalse((root/"state/parallel-unrecorded-attempts").exists())

    def test_symlink_in_later_output_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            (root,arm,receipt,path,output,archive,request,cid,
             marker,audit)=self.make_root(tmp)
            (output/"link").symlink_to(archive/"terminal_evidence.json")
            preserved,sup=self.prepare(root,arm,receipt,request,cid)
            self.assertFalse(preserved)
            sup._preserve_attempt.assert_not_called()
            self.assertTrue((output/"link").is_symlink())

    def test_unreadable_directory_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            (root,arm,receipt,path,output,archive,request,cid,
             marker,audit)=self.make_root(tmp)
            hidden=output/"sub"
            hidden.mkdir()
            (hidden/"hidden.bin").write_bytes(b"hidden")
            os.chmod(hidden,0)
            try:
                preserved,sup=self.prepare(root,arm,receipt,request,cid)
            finally:
                if hidden.exists():
                    os.chmod(hidden,0o755)
            self.assertFalse(preserved)
            sup._preserve_attempt.assert_not_called()
            self.assertTrue((hidden/"hidden.bin").is_file())

    def test_preserved_next_receipt_blocks_quarantine(self):
        with tempfile.TemporaryDirectory() as tmp:
            (root,arm,receipt,path,output,archive,request,cid,
             marker,audit)=self.make_root(tmp)
            (output/"result.bin").write_bytes(b"later attempt output")
            nxt=root/"receipts/attempts/opaque-physical-PX-R001.attempt-002.json"
            nxt.parent.mkdir(parents=True)
            nxt.write_text("{}")
            preserved,sup=self.prepare(root,arm,receipt,request,cid)
            self.assertFalse(preserved)
            sup._preserve_attempt.assert_not_called()
            self.assertTrue((output/"result.bin").is_file())

    def test_conflicting_readable_audit_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            (root,arm,receipt,path,output,archive,request,cid,
             marker,audit)=self.make_root(tmp)
            marker.write_text(json.dumps(dict(audit,container_id="c"*64)))
            (output/"result.bin").write_bytes(b"later attempt output")
            preserved,sup=self.prepare(root,arm,receipt,request,cid)
            self.assertFalse(preserved)
            sup._preserve_attempt.assert_not_called()
            self.assertTrue((output/"result.bin").is_file())



class SupersededAuditTests(unittest.TestCase):
    """A readable audit bound to another receipt is a superseded attempt's."""

    def make_root(self, tmp, *, archive_kind=None, output_bytes=False):
        root=Path(tmp).resolve()
        (root/"state/parallel-claims").mkdir(parents=True)
        (root/"receipts").mkdir()
        arm={"tool_id":"opaque","cohort":"physical","alias":"PX-R001"}
        receipt={"outcome":"failure","failure_reason":"identity_lost","attempt":1,
                 "runner_receipt_sha256":"e"*64}
        path=p.sched.receipt_path(root,arm)
        path.write_text(json.dumps(receipt))
        output=root/"outputs/opaque-PX-R001"
        output.mkdir(parents=True)
        archive=root/"outputs/attempts/opaque-PX-R001.attempt-001"
        old=time.time()-1000
        if archive_kind is not None:
            archive.mkdir(parents=True)
            seal=archive/"terminal_evidence.json"
            if archive_kind=="bound":
                seal.write_text(json.dumps({
                    "schema":"ivanka.retention.terminal.v1","sealed":True,
                    "failure":receipt,"source_hashes":{
                        "receipt":hashlib.sha256(path.read_bytes()).hexdigest(),
                        "launcher_log":receipt["runner_receipt_sha256"]}}))
                (archive/"terminal_evidence.json.sha256").write_text(
                    hashlib.sha256(seal.read_bytes()).hexdigest()+"\n")
            else:
                seal.write_text("{}")
            for item in [archive,*archive.rglob("*")]:
                os.utime(item,(old,old))
        if output_bytes:
            (output/"result.bin").write_bytes(b"later attempt output")
        request=Request(p.request_key(arm),PX,ResourceProfile(10,4_000_000_000,True))
        key=hashlib.sha256(request.key.encode()).hexdigest()
        audits=root/"state/parallel-retry-preservation"
        audits.mkdir(parents=True)
        marker=audits/(key+".attempt-001.json")
        stale={"schema":"ivanka.px.parallel-retry-preservation.v1",
               "receipt_id":p.sched.receipt_id(arm),"attempt":1,
               "receipt_sha256":"d"*64,"container_id":"c"*64}
        marker.write_text(json.dumps(stale))
        ancient=time.time()-5000
        os.utime(marker,(ancient,ancient))
        return root,arm,receipt,output,archive,request,marker,stale

    def prepare(self, root, arm, receipt, request):
        sup=MagicMock(root=root,registry=root/"registry")
        sup._stopped.return_value=False
        with patch.object(p.sched,"verify_receipt",return_value=receipt), \
             patch.object(p.sup,"eligibility_fingerprint",return_value="pin"), \
             patch.object(retention,"_reports",return_value={}), \
             patch.object(retention,"_leases",return_value={}), \
             patch.object(retention,"_bound_report",
                          return_value=("a"*64,{"released_lease":"b"*64})), \
             patch.object(px_retention,"_observed_dead",return_value=True), \
             patch("benchmarks.migrate_scratch_archives._active_fds",
                   return_value=None), \
             resource_pool.locked(root/".global-worker.lock",shared=True):
            return p.prepare_parallel_retry(sup,arm,receipt,request,"pin"), sup

    def aside(self, marker):
        return marker.parent/"superseded"/(marker.stem+"."+"d"*64+".json")

    def test_empty_output_without_archive_sets_the_audit_aside(self):
        with tempfile.TemporaryDirectory() as tmp:
            root,arm,receipt,output,archive,request,marker,stale=self.make_root(tmp)
            preserved,sup=self.prepare(root,arm,receipt,request)
            self.assertTrue(preserved)
            sup._preserve_attempt.assert_called_once_with(arm,1)
            self.assertEqual(json.loads(self.aside(marker).read_text()),stale)
            self.assertNotEqual(json.loads(marker.read_text())["receipt_sha256"],"d"*64)

    def test_unbound_archive_is_refused_even_when_output_is_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            root,arm,receipt,output,archive,request,marker,stale=self.make_root(
                tmp,archive_kind="unbound")
            preserved,sup=self.prepare(root,arm,receipt,request)
            self.assertFalse(preserved)
            self.assertEqual(json.loads(marker.read_text()),stale)

    def test_freshly_touched_unbound_archive_does_not_count_as_this_attempt(self):
        with tempfile.TemporaryDirectory() as tmp:
            root,arm,receipt,output,archive,request,marker,stale=self.make_root(
                tmp,archive_kind="unbound",output_bytes=True)
            (archive/"superseded_disposable_evidence.json").write_text("{}")
            preserved,sup=self.prepare(root,arm,receipt,request)
            self.assertFalse(preserved)
            sup._preserve_attempt.assert_not_called()
            self.assertTrue((output/"result.bin").is_file())
            self.assertFalse((marker.parent/"superseded").exists())

    def test_output_beside_a_bound_archive_is_quarantined(self):
        with tempfile.TemporaryDirectory() as tmp:
            root,arm,receipt,output,archive,request,marker,stale=self.make_root(
                tmp,archive_kind="bound",output_bytes=True)
            preserved,sup=self.prepare(root,arm,receipt,request)
            self.assertTrue(preserved)
            sup._preserve_attempt.assert_not_called()
            self.assertFalse(output.exists())
            kept=list((root/"state/parallel-unrecorded-attempts").glob("*/result.bin"))
            self.assertEqual([k.read_bytes() for k in kept],[b"later attempt output"])
            self.assertEqual(json.loads(self.aside(marker).read_text()),stale)

    def test_unsafe_superseded_digest_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            root,arm,receipt,output,archive,request,marker,stale=self.make_root(tmp)
            for bad in ("../../escape"+"0"*52, 7):
                marker.write_text(json.dumps(dict(stale,receipt_sha256=bad)))
                preserved,sup=self.prepare(root,arm,receipt,request)
                self.assertFalse(preserved)
                self.assertFalse((marker.parent/"superseded").exists())

    def test_existing_superseded_copy_is_never_overwritten(self):
        with tempfile.TemporaryDirectory() as tmp:
            root,arm,receipt,output,archive,request,marker,stale=self.make_root(tmp)
            self.aside(marker).parent.mkdir()
            self.aside(marker).write_text("earlier copy")
            preserved,sup=self.prepare(root,arm,receipt,request)
            self.assertFalse(preserved)
            self.assertEqual(self.aside(marker).read_text(),"earlier copy")
            self.assertEqual(json.loads(marker.read_text()),stale)

    def test_interrupted_move_of_the_same_marker_is_finished(self):
        with tempfile.TemporaryDirectory() as tmp:
            root,arm,receipt,output,archive,request,marker,stale=self.make_root(tmp)
            self.aside(marker).parent.mkdir()
            os.link(marker,self.aside(marker))  # died between link and unlink
            preserved,sup=self.prepare(root,arm,receipt,request)
            self.assertTrue(preserved)
            self.assertEqual(json.loads(self.aside(marker).read_text()),stale)
            self.assertNotEqual(json.loads(marker.read_text())["receipt_sha256"],"d"*64)

    def test_claim_appearing_before_the_move_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            root,arm,receipt,output,archive,request,marker,stale=self.make_root(tmp)
            real=p._archive_binds_receipt
            def bind_then_claim(*args):
                resource_pool._path(root,request.key).write_text("{}")
                return real(*args)
            with patch.object(p,"_archive_binds_receipt",side_effect=bind_then_claim):
                preserved,sup=self.prepare(root,arm,receipt,request)
            self.assertFalse(preserved)
            self.assertFalse((marker.parent/"superseded").exists())
            self.assertEqual(json.loads(marker.read_text()),stale)

    def test_mismatched_or_malformed_superseded_audits_are_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            root,arm,receipt,output,archive,request,marker,stale=self.make_root(tmp)
            for change in ({"receipt_id":"other"},{"attempt":2},
                           {"receipt_sha256":"D"*64}):
                marker.write_text(json.dumps(dict(stale,**change)))
                preserved,sup=self.prepare(root,arm,receipt,request)
                self.assertFalse(preserved)
                self.assertFalse((marker.parent/"superseded").exists())

    def test_bound_archive_with_empty_output_sets_the_audit_aside(self):
        with tempfile.TemporaryDirectory() as tmp:
            root,arm,receipt,output,archive,request,marker,stale=self.make_root(
                tmp,archive_kind="bound")
            preserved,sup=self.prepare(root,arm,receipt,request)
            self.assertTrue(preserved)
            self.assertEqual(json.loads(self.aside(marker).read_text()),stale)

    def test_non_object_seal_does_not_raise(self):
        with tempfile.TemporaryDirectory() as tmp:
            root,arm,receipt,output,archive,request,marker,stale=self.make_root(
                tmp,archive_kind="unbound")
            seal=archive/"terminal_evidence.json"
            seal.write_text("[]")
            (archive/"terminal_evidence.json.sha256").write_text(
                hashlib.sha256(seal.read_bytes()).hexdigest()+"\n")
            self.assertFalse(p._archive_binds_receipt(root,arm,receipt,archive))
            preserved,sup=self.prepare(root,arm,receipt,request)
            self.assertFalse(preserved)
