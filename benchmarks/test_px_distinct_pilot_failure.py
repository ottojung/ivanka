"""Separate two failures for the same pair instead of inventing a single run."""
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from assembler_bench import px_cohort_ingest as ingest
from assembler_bench import px_cohort_scheduler as sched
from assembler_bench import px_distinct_pilot_failure as distinct
from test_kernel_accounting import record


class DistinctPilotFailure(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.arm = dict(tool_id="unicycler", cohort="physical", alias="PX-R053",
                        source_commit="a"*40, adapter_commit="b"*40, image_sha256="c"*64,
                        input_sha256={"R1":"d"*64, "R2":"e"*64})
        self.receipt = sched.record_outcome(
            self.root, self.arm, None, "failure", failure_reason="error", runner_receipt_sha256="1"*64,
            runner_attestation={"kernel_accounting":record()})
        sched.write_resource(self.root, self.arm, self.receipt)
        self.case = ingest._failed_case(
            self.root, sched.receipt_id(self.arm), self.receipt, self.arm,
            "real", "R053")
        log = self.root/"run-unicycler-original.log"
        log.write_bytes(b"historical assembler failure\n")
        log_sha = sched.sha256_file(log)
        runner_sha = self.write("run-unicycler-original.json", {
            "tool":"unicycler", "mode":"pilot", "status":"failed", "exit_code":1,
            "pilot_cleanup":{"container_removed":True, "fresh_absence_check":True},
            "peak_rss_bytes":123456, "log_sha256":log_sha})
        pins = {k:self.arm[k] for k in distinct.PIN_KEYS}
        image_sha = self.write("receipts/image-unicycler-original.json", {
            "schema":"ivanka.exploratory.image.receipt.v1", "tool_id":"unicycler", **pins})
        self.old = {k:self.case[k] for k in distinct.SHARED}
        self.old.update(outcome="failure", score=None, failure_reason="legacy failure",
                        paired_input_sha256="f"*64, run_receipt_sha256=runner_sha,
                        peak_rss_bytes=123456, launcher_seconds=None,
                        binding_receipts=3, diagnostics={"observed_launcher_group_peak_rss_mib":.117737})
        self.pilot_sha = self.write("receipts/pilot-unicycler-original.json", {
            "schema":"ivanka.exploratory.pilot.receipt.v1", "tool_id":"unicycler",
            "image_receipt_sha256":image_sha, **pins, "physical":{
                "status":"failure", "failure_reason":"original failed",
                "alias":self.arm["alias"],
                "canonical_manifest_sha256":self.old["canonical_manifest_sha256"],
                "source_input_sha256":self.old["paired_input_sha256"],
                "run_receipt_sha256":runner_sha, "run_log_sha256":log_sha}})
        self.assembler = {"id":"unicycler", **pins, "pilot":{
            "pilot_receipt_sha256":self.pilot_sha, "image_receipt_sha256":image_sha,
            "outcomes":{"physical":"failure"}}}

    def write(self, path, data):
        p = self.root/path
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_text(json.dumps(data,sort_keys=True))
        return hashlib.sha256(p.read_bytes()).hexdigest()

    def test_exact_prior_failure_preserved_and_current_is_idempotent(self):
        old = copy.deepcopy(self.old)
        cases = [self.old]
        self.assertTrue(ingest.reconcile_case(cases,self.case,self.root,self.receipt,
                                               assembler=self.assembler))
        migrated = cases[0]
        self.assertEqual(migrated[distinct.KEY]["case"],old)
        self.assertEqual(self.old,old)
        self.assertEqual({k:v for k,v in migrated.items() if k!=distinct.KEY},self.case)
        distinct.validate(migrated,self.pilot_sha)
        pilot=json.loads((self.root/"receipts/pilot-unicycler-original.json").read_bytes())
        from assembler_bench.px_measured_public import check_case
        self.assertEqual(check_case(migrated,self.case,pilot=pilot,tool="unicycler",
                                    pilot_sha=self.pilot_sha),migrated)
        with self.assertRaises(ValueError):
            check_case(migrated,self.case,pilot=pilot,tool="unicycler",pilot_sha="0"*64)
        self.assertFalse(ingest.reconcile_case(cases,self.case,self.root,self.receipt,
                                                assembler=self.assembler))
        self.assertEqual(cases[0],migrated)

    def test_wrong_prior_hash_or_image_cannot_attach_current_measurement(self):
        for changed in (dict(self.old,run_receipt_sha256="0"*64),
                        dict(self.old,peak_rss_bytes=1),
                        dict(self.old,paired_input_sha256="0"*64)):
            with self.assertRaises(ValueError):
                ingest.reconcile_case([changed],self.case,self.root,self.receipt,
                                      assembler=self.assembler)
            self.assertNotIn(distinct.KEY,changed)
        with self.assertRaises(ValueError):
            ingest.reconcile_case([self.old],self.case,self.root,self.receipt,
                                  assembler=dict(self.assembler,image_sha256="0"*64))
        self.assertNotIn(distinct.KEY,self.old)

    def test_public_validator_rejects_snapshot_drift(self):
        migrated = distinct.preserve(self.root,self.assembler,self.old,self.case,self.receipt)
        for key,value in (("pilot_receipt_sha256","0"*64),
                          ("canonical_run_log_sha256",migrated[distinct.KEY]["pilot_run_log_sha256"])):
            tampered=copy.deepcopy(migrated)
            tampered[distinct.KEY][key]=value
            with self.assertRaises(ValueError):
                distinct.validate(tampered,self.pilot_sha)
        tampered=copy.deepcopy(migrated)
        tampered[distinct.KEY]["case"]["input_sha256"]["R1"]="0"*64
        with self.assertRaises(ValueError):
            distinct.validate(tampered,self.pilot_sha)
