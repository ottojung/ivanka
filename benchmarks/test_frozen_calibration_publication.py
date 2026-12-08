"""Frozen calibration version registration and projection."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from benchmarks.assembler_bench import version_publication as v
from benchmarks.expanded import calibration_readback as rb


class FrozenCalibrationPublicationTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root=Path(t.name).resolve()
        self.campaign=self.root/"campaign.json"
        self.plan=self.root/"plan.json"
        self.plan.write_text("{}")
        self.plan_sha=v.digest(self.plan.read_bytes())
        self.doc={"schema":"ivanka.core.parallel-campaign.v1","armed":True,
                  "calibration_rival":"haploflow","candidate_source_commit":"a"*40,
                  "candidate_image":"b"*64,"calibration_plan_sha256":self.plan_sha,
                  "receipt_sha256":"c"*64,"explicit_case_list":["fixture-s001-bg180"]}
        self.campaign.write_bytes(v.encode(self.doc))
        self.spec={"schema":v.CALIBRATION,"campaign_path":str(self.campaign),
                   "campaign_sha256":v.digest(self.campaign.read_bytes()),
                   "plan_path":str(self.plan),"plan_sha256":self.plan_sha}

    def test_registration_binds_actual_campaign_and_plan(self):
        with patch.object(rb.rivals,"verify_attested_identity"),patch.object(rb.execution,"load_plan") as load:
            request=v.register_frozen_calibration(self.root,self.plan,self.plan_sha,registry=self.root)
        self.assertEqual(load.call_args.args[-1],self.doc["explicit_case_list"])
        req=json.loads((self.root/"requests"/(request+".json")).read_bytes())
        self.assertEqual(req["kind"],"frozen-calibration")
        self.assertFalse(req["preferred"])
        self.assertEqual(v.pinned(req["path"],req["sha256"]),self.spec)
        with self.assertRaisesRegex(ValueError,"automatic default"):
            v.register("frozen-calibration",Path(req["path"]),req["sha256"],
                       registry=self.root,preferred=True)

    def test_no_registration_of_check_only_or_changed_plan(self):
        self.campaign.write_bytes(v.encode({**self.doc,"armed":False}))
        with self.assertRaisesRegex(ValueError,"campaign identity"):
            v.register_frozen_calibration(self.root,self.plan,self.plan_sha,registry=self.root)
        self.campaign.write_bytes(v.encode(self.doc))
        self.plan.write_text('{"changed":true}')
        with patch.object(rb.rivals,"verify_attested_identity"),self.assertRaisesRegex(ValueError,"digest"):
            v.register_frozen_calibration(self.root,self.plan,self.plan_sha,registry=self.root)
        self.assertFalse((self.root/"requests").exists())

    def test_pending_and_deferred_are_not_measurements(self):
        with patch.object(rb,"collect",return_value={"records":[],"pending":["fixture"],"deferred":[{}]}) as collect:
            self.assertEqual(v.frozen_calibration_versions({"preferred":False},self.spec),[])
        self.assertEqual(collect.call_args.kwargs["tool"],"haploflow")
        self.assertEqual(collect.call_args.kwargs["campaign_sha"],self.spec["campaign_sha256"])

    def test_terminal_failure_has_variant_identity_and_no_numeric_metrics(self):
        hashes={"reads/R1.fastq.gz":"d"*64,"reads/R2.fastq.gz":"e"*64}
        folder=self.root/"result"/"fixture-s001-bg180"
        folder.mkdir(parents=True)
        row=folder/"case.json"
        row.write_text("{}")
        seal=folder/"terminal_evidence.json"
        seal.write_text("{}")
        record={"tool":"haploflow","source_commit":"a"*40,"image":"b"*64,
                "plan_sha256":self.plan_sha,"case":folder.name,"parent":"fixture-s001",
                "candidate_sha256":hashes,"status":"failed","evidence_root":str(folder),
                "case_sha256":v.digest(row.read_bytes()),"terminal_sha256":v.digest(seal.read_bytes())}
        plan={"candidate_root":str(self.root),"cases":{folder.name:{"parent_id":"fixture-s001","candidate_sha256":hashes}}}
        with patch.object(rb,"collect",return_value={"records":[record]}),patch.object(
                rb.execution,"load_plan",return_value=plan),patch.object(
                rb.historical,"verify_row",return_value={"status":"failed"}),patch.object(
                v,"canonical",return_value={"fixture-s001":("H001","f"*64,"fixture")}):
            result=v.frozen_calibration_versions({"preferred":False},self.spec)
            v.validate(result)
            arm=result[0]["cases"][0]
            self.assertTrue(arm["canonical_alias"].startswith("H001-"))
            self.assertEqual(arm["input_variant"],arm["input_sha256"])
            self.assertEqual(arm["outcome"],"failure")
            self.assertIsNone(arm["covered_score"])
            self.assertFalse(arm["diagnostics"])
            row.write_text('{"changed":true}')
            with self.assertRaisesRegex(ValueError,"digest"):
                v.frozen_calibration_versions({"preferred":False},self.spec)
