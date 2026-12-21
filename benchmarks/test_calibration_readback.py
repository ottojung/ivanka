import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from benchmarks.expanded import calibration_readback as readback


class ReadbackTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.campaign = {
            "schema": "ivanka.core.parallel-campaign.v1",
            "armed": True, "candidate_source_commit": "a"*40,
            "candidate_image": "b"*64, "calibration_plan_sha256": "c"*64,
            "receipt_sha256": "d"*64, "calibration_rival": None,
            "explicit_case_list": ["case-a", "case-b"],
        }
        self.args = dict(tool="ivanka", source="a"*40, image="b"*64,
                         plan_sha="c"*64, receipt_sha="d"*64)

    def identity(self):
        return readback.campaign_identity(self.campaign, **self.args)

    def test_extended_output_roster(self):
        names=("conseq.csv","conseq_all.csv","unstitched_contigs.fasta","nuc.csv")
        outputs={}
        for name in names:
            p=self.root/name;p.write_text(name)
            outputs[name]={"sha256":readback.sha256(p)}
        readback.verify_successful_outputs(self.root,outputs)
        with self.assertRaisesRegex(ValueError,"roster"):
            readback.verify_successful_outputs(self.root,{**outputs,"../bad":{}})
        (self.root/"unstitched_contigs.fasta").write_text("changed")
        with self.assertRaisesRegex(ValueError,"output differs"):
            readback.verify_successful_outputs(self.root,outputs)

    def test_identity_requires_armed_exact_unique_roster(self):
        self.assertEqual(self.identity(), ["case-a", "case-b"])
        for key, value in [("armed", False), ("candidate_image", "e"*64),
                           ("calibration_plan_sha256", "e"*64),
                           ("receipt_sha256", "e"*64),
                           ("calibration_rival", "spades"),
                           ("explicit_case_list", ["case-a", "case-a"])]:
            with self.subTest(key=key), patch.dict(self.campaign, {key: value}):
                with self.assertRaises(ValueError):
                    self.identity()

    def test_partial_report_separates_deferred_and_measured(self):
        p = self.root / "campaign.json"
        p.write_text(json.dumps(self.campaign))
        a = self.root / "case-a"
        a.mkdir()
        (a / "retry-0001").mkdir()
        deferred = {"case": "case-a", "status": "deferred"}
        measured = {"case": "case-a", "status": "verified", "meets_admission": True}
        plan = self.root / "plan.json"
        plan.write_text(json.dumps({"schema": readback.execution.SCHEMA}))
        self.args["plan_sha"] = readback.sha256(plan)
        self.campaign["calibration_plan_sha256"] = self.args["plan_sha"]
        p.write_text(json.dumps(self.campaign))
        kwargs = dict(campaign_sha=readback.sha256(p),
                      plan_path=self.root / "plan.json", parent_root=self.root,
                      **self.args)
        with patch.object(readback.execution, "load_plan", return_value={}), \
                patch.object(readback, "verify_attempt", side_effect=[deferred, measured]):
            report = readback.collect(self.root, **kwargs)
        self.assertEqual(report["records"], [measured])
        self.assertEqual(report["pending"], ["case-b"])
        self.assertEqual(report["deferred"], [deferred])
        self.assertEqual(report["witnessed"], 1)
        self.assertFalse(report["cohort_qualified"])
        with patch.object(readback.execution, "load_plan", return_value={}), \
                patch.object(readback, "verify_attempt", side_effect=[measured, measured]):
            with self.assertRaisesRegex(ValueError, "duplicate measured"):
                readback.collect(self.root, **kwargs)
        from benchmarks.expanded import fresh_seed_experiment as fresh
        plan.write_text(json.dumps({"schema": fresh.SCHEMA}))
        kwargs["plan_sha"] = readback.sha256(plan)
        self.campaign["calibration_plan_sha256"] = kwargs["plan_sha"]
        p.write_text(json.dumps(self.campaign))
        kwargs["campaign_sha"] = readback.sha256(p)
        with patch.object(readback.execution, "load_plan", return_value={}), \
                patch.object(readback, "verify_attempt", side_effect=[deferred, measured]):
            experiment = readback.collect(self.root, **kwargs)
        self.assertEqual(experiment["schema"], fresh.READBACK_SCHEMA)
        self.assertNotEqual(experiment["schema"], readback.SCHEMA)
        self.assertFalse(experiment["cohort_qualified"])
        with self.assertRaisesRegex(ValueError, "campaign digest"):
            readback.collect(self.root, **dict(kwargs, campaign_sha="e"*64))

    def test_rival_ram_remeasure_plan_is_a_calibration_readback(self):
        p = self.root / "campaign.json"
        (self.root / "case-a").mkdir()
        plan = self.root / "plan.json"
        plan.write_text(json.dumps({"schema": readback.rival_ram_remeasure.SCHEMA}))
        self.args["plan_sha"] = readback.sha256(plan)
        self.campaign["calibration_plan_sha256"] = self.args["plan_sha"]
        p.write_text(json.dumps(self.campaign))
        measured = {"case": "case-a", "status": "verified", "meets_admission": True}
        kwargs = dict(campaign_sha=readback.sha256(p), plan_path=plan,
                      parent_root=self.root, **self.args)
        with patch.object(readback.execution, "load_plan", return_value={}), \
                patch.object(readback, "verify_attempt", return_value=measured):
            report = readback.collect(self.root, **kwargs)
        self.assertEqual(report["schema"], readback.SCHEMA)
        self.assertEqual(report["records"], [measured])
        self.assertEqual(report["pending"], ["case-b"])

    def test_plan_tool_roster_is_enforced(self):
        folder = self.root / "case-a/result/case-a"
        folder.mkdir(parents=True)
        plan = {"plan_sha256": "c" * 64,
                "cases": {"case-a": {"case_id": "case-a", "tools": ["megahit"]}}}
        (folder / "case.json").write_text(json.dumps({"case_id": "case-a",
                                                      "role": "calibration"}))
        binding = {"tool": "spades", "attestation_sha256": "d" * 64}
        with patch.object(readback, "check_prepared", return_value=binding), \
                self.assertRaisesRegex(ValueError, "authorize"):
            readback.verify_attempt(self.root / "case-a", {}, "case-a", plan, tool="spades")

    def test_unsealed_case_without_receipt_cannot_be_witness(self):
        with patch.object(readback, "check_prepared", side_effect=AssertionError("unexpected")):
            self.assertIsNone(readback.verify_attempt(self.root, {}, "case-a", {}, tool="ivanka"))
