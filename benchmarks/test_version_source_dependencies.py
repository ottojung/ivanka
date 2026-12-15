"""Digest-bound dependency presence is distinct from scientific replay."""
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest

from benchmarks.assembler_bench import version_publication as v
from benchmarks.assembler_bench import version_source_dependencies as d
from benchmarks.assembler_bench import version_publication_reconciliation as r
from benchmarks.test_version_publication_reconciliation import version


class DependenciesTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()

    def file(self, name, content):
        p = self.root / name
        p.write_bytes(v.encode(content) if isinstance(content, dict) else content)
        return str(p), hashlib.sha256(p.read_bytes()).hexdigest()

    def test_overlay_checks_nested_pins_and_deduplicates(self):
        artifact, artifact_pin = self.file("artifact", b"executable")
        calibration, calibration_pin = self.file("calibration.json", {})
        Path(calibration).write_text("{} changed")
        evidence = self.root / "evidence"
        evidence.mkdir()
        plan, plan_pin = self.file("plan.json", {"artifact_path": artifact,
            "artifact_sha256": artifact_pin, "calibration_plan_path": calibration,
            "calibration_plan_sha256": calibration_pin, "evidence_root": str(evidence)})
        item = {"path":plan,"sha256":plan_pin}
        missing = {"path":str(self.root/"missing.json"),"sha256":"a"*64}
        result = d.summarize({"kind":"overlay"},{"plans":[item,item,missing]})
        self.assertEqual(result["by_role"]["overlay_plan"],{"verified":1,"missing":1})
        self.assertEqual(result["by_role"]["overlay_artifact"],{"verified":1})
        self.assertEqual(result["by_role"]["calibration_plan"],{"digest_mismatch":1})
        self.assertEqual(result["by_role"]["overlay_evidence_root"],{"present_unverified":1})
        self.assertFalse(result["full_replay_verified"])
        self.assertFalse(result["deletion_authorized"])
        self.assertNotIn(str(self.root),json.dumps(result))

    def test_selected_missing_inventory_still_checks_independent_lane_metadata(self):
        runner, runner_pin = self.file("runner.py",b"runner")
        receipt, receipt_pin = self.file("receipt.json",{})
        plan, pin = self.file("lane.json",{"batches":[{"kind":"replacement",
            "runner_path":runner,"runner_sha256":runner_pin,
            "receipt_path":receipt,"receipt_sha256":receipt_pin,
            "plan_path":str(self.root/"calibration.json"),"plan_sha256":"b"*64}]})
        doc = {"inventory_path":str(self.root/"inventory.json"),"inventory_sha256":"a"*64,
               "calibration_readbacks":[],"original_batches":[],
               "lanes":[{"plan_path":plan,"plan_sha256":pin,"out":str(self.root/"lane-out")}]}
        result = d.summarize({"kind":"selected"},doc)
        self.assertEqual(result["by_role"]["selected_inventory"],{"missing":1})
        self.assertEqual(result["by_role"]["selected_lane_plan"],{"verified":1})
        self.assertEqual(result["by_role"]["lane_runner"],{"verified":1})
        self.assertEqual(result["by_role"]["lane_receipt"],{"verified":1})
        self.assertEqual(result["by_role"]["calibration_plan"],{"missing":1})
        self.assertEqual(result["by_role"]["selected_lane_root"],{"missing":1})
        self.assertFalse(result["manifest_structure_error"])

    def test_pinned_inventory_terminal_digests_not_directory_presence(self):
        evidence = self.root/"evidence"
        evidence.mkdir()
        _, case_pin = self.file("evidence/case.json",{})
        terminal, terminal_pin = self.file("evidence/terminal_evidence.json",{})
        Path(terminal).unlink()
        plan, pin = self.file("plan.json",{})
        inv, inv_pin = self.file("inventory.json",{"replacement_candidate_cases":[{
            "plan_path":plan,"plan_sha256":pin,"candidate_root":str(self.root)}],
            "replacement_rival_completed":[{"evidence_root":str(evidence),
                "case_sha256":case_pin,"terminal_sha256":terminal_pin}]})
        result = d.summarize({"kind":"selected"},{"inventory_path":inv,"inventory_sha256":inv_pin,
            "calibration_readbacks":[],"original_batches":[],"lanes":[]})
        self.assertEqual(result["by_role"]["existing_rival_case"],{"verified":1})
        self.assertEqual(result["by_role"]["existing_rival_terminal"],{"missing":1})
        self.assertEqual(result["by_role"]["candidate_input_root"],{"present_unverified":1})
        self.assertFalse(result["full_replay_verified"])

    def test_symlink_wrong_hash_and_malformed_metadata_never_verified(self):
        path, pin = self.file("not-json",b"invalid json")
        symlink = self.root/"link"
        symlink.symlink_to(path)
        checks = d.Checks()
        self.assertIsNone(checks.pinned("metadata",path,pin,document=True))
        checks.pinned("symlink",str(symlink),pin)
        checks.pinned("mismatch",path,"0"*64)
        self.assertEqual(checks.summary()["statuses"],
                         {"invalid_metadata":1,"unavailable_or_invalid":1,"digest_mismatch":1})
        self.assertTrue(d.summarize({"kind":"selected"}, {})["manifest_structure_error"])

    def test_nonregular_metadata_does_not_leak_open_descriptors(self):
        from unittest.mock import patch
        fifo=self.root/"fifo.json"
        os.mkfifo(fifo)
        opened=[]
        closed=[]
        actual_open=os.open
        actual_close=os.close
        def record_open(*args, **kwargs):
            fd=actual_open(*args, **kwargs)
            opened.append(fd)
            return fd
        def record_close(fd):
            closed.append(fd)
            actual_close(fd)
        checks=d.Checks()
        with patch.object(d.os,"open",side_effect=record_open), \
             patch.object(d.os,"close",side_effect=record_close):
            checks.pinned("directory",self.root,"a"*64,document=True)
            checks.pinned("fifo",fifo,"a"*64,document=True)
        self.assertEqual(len(opened),2)
        self.assertEqual(closed,opened)
        self.assertEqual(checks.summary()["statuses"],{"unavailable_or_invalid":2})

    def test_calibration_and_physical_pin_checks(self):
        campaign, campaign_pin = self.file("campaign.json",{})
        plan, plan_pin = self.file("plan.json",{})
        result = d.summarize({"kind":"frozen-calibration"},{"campaign_path":campaign,
            "campaign_sha256":campaign_pin,"plan_path":plan,"plan_sha256":plan_pin})
        self.assertEqual(result["statuses"],{"verified":2})
        req = {"kind":"physical-pair","baseline":plan,"baseline_sha256":plan_pin}
        self.assertEqual(d.summarize(req,{"baseline_sha256":plan_pin})["statuses"],{"verified":1})
        self.assertTrue(d.summarize(req,{"baseline_sha256":"a"*64})["manifest_structure_error"])

    def test_core_calibration_is_a_known_metadata_source(self):
        registry = self.root/"registry"
        (registry/"ready").mkdir(parents=True)
        campaign, campaign_pin = self.file("campaign.json", {})
        plan, plan_pin = self.file("plan.json", {})
        spec, pin = self.file("source.json", {
            "schema": v.CORE_CALIBRATION,
            "campaign_path": campaign, "campaign_sha256": campaign_pin,
            "plan_path": plan, "plan_sha256": plan_pin})
        request = v.register("core-calibration", Path(spec), pin, registry=registry)
        report = r.summarize([],registry)
        self.assertEqual(report["requests"][0]["request_sha256"],request)
        self.assertEqual(report["request_statuses"],{"awaiting_collection":1})
        self.assertEqual(report["requests_with_source_errors"],0)
        deps=report["requests"][0]["replay_dependencies"]
        self.assertEqual(deps["by_role"],{
            "core_campaign":{"verified":1},"calibration_plan":{"verified":1}})
        self.assertFalse(deps["full_replay_verified"])
        self.assertFalse(deps["deletion_authorized"])
        Path(plan).unlink()
        report=r.summarize([],registry)
        self.assertEqual(report["requests_with_dependency_issues"],1)
        self.assertEqual(report["requests"][0]["replay_dependencies"]["by_role"]
                         ["calibration_plan"],{"missing":1})

    def test_reconciliation_keeps_signed_receipts_with_missing_nested_source(self):
        registry = self.root/"registry"
        registry.mkdir()
        (registry/"ready").mkdir()
        spec, pin = self.file("source.json",{"schema":"ivanka.p1.development-campaign.v1",
            "plans":[{"path":str(self.root/"missing.json"),"sha256":"a"*64}]})
        request = v.register("overlay",Path(spec),pin,registry=registry)
        ready = registry/"ready"/(request+".json")
        ready.write_bytes(v.encode([version()]))
        before={str(p):p.read_bytes() for p in self.root.rglob("*.json")}
        report = r.summarize([version()],registry)
        self.assertEqual(report["request_statuses"],{"ready_receipts_signed":1})
        self.assertEqual(report["requests_with_source_errors"],0)
        self.assertEqual(report["requests_with_dependency_issues"],1)
        self.assertEqual(report["requests"][0]["replay_dependencies"]["statuses"],{"missing":1})
        self.assertEqual(report["dependency_reference_counts_by_role"],
                         {"overlay_plan":{"missing":1}})
        summary=r.summarize([version()],registry,include_requests=False)
        self.assertNotIn("requests",summary)
        self.assertNotIn("orphaned_ready_request_sha256",summary)
        self.assertEqual(summary["dependency_reference_counts_by_role"],
                         report["dependency_reference_counts_by_role"])
        self.assertEqual(summary["projected_publication_backlog"],
                         report["projected_publication_backlog"])
        self.assertNotIn(request,json.dumps(summary))
        self.assertEqual(before,{str(p):p.read_bytes() for p in self.root.rglob("*.json")})
