import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from benchmarks.expanded import p1_development_overlay as d


class DevelopmentOverlayTests(unittest.TestCase):
    def test_plan_cannot_inject_argv_or_use_frozen_as_candidate_image(self):
        with tempfile.TemporaryDirectory() as root:
            p = Path(root)/"plan.json"
            doc = dict(schema=d.SCHEMA,base_image=d.r.PARENT_IMAGE,source_commit="a"*40,
                       artifact_path=str(Path(root)/"sealed/ivanka"),artifact_sha256="b"*64,
                       case="clonal-s000",owner="test-owner",evidence_root=str(Path(root)/"out"))
            with patch.object(d,"check_artifact"):
                p.write_text(json.dumps(doc))
                self.assertEqual(d.load_plan(p,d.r.sha256(p)),doc)
                for key,value in (("extra_argv",["--privileged"]),("base_image","1"*64),
                                  ("case","../hidden-truth"),("owner","a/b")):
                    p.write_text(json.dumps({**doc,key:value}))
                    with self.assertRaisesRegex(ValueError,"invalid development plan"):
                        d.load_plan(p,d.r.sha256(p))
                p.write_text(json.dumps(doc))
                with self.assertRaisesRegex(ValueError,"digest differs"):
                    d.load_plan(p,"0"*64)

    def test_only_extra_mount_is_read_only_binary(self):
        doc={"artifact_path":"/tmp/sealed/ivanka","artifact_sha256":"a"*64,
             "base_image":d.r.PARENT_IMAGE}
        with patch.object(d,"check_artifact",return_value=Path(doc["artifact_path"])):
            cmd=d.command(doc,"/tmp/case","/tmp/results","/tmp/timer.py","container","/tmp/cid",10)
        mounts=[cmd[i+1] for i,a in enumerate(cmd) if a=="-v"]
        self.assertEqual(mounts,["/tmp/case/reads:/reads:ro","/tmp/results:/results:rw",
                                "/tmp/timer.py:/ivanka-timer.py:ro",
                                "/tmp/sealed/ivanka:/usr/local/bin/ivanka:ro"])
        self.assertIn("--network=none",cmd)
        self.assertIn("--memory=4000000000",cmd)
        self.assertNotIn("--privileged",cmd)

    def test_live_mount_drift_fails_before_reading_proc(self):
        argv=["-v","/tmp/r:/reads:ro","-v","/tmp/o:/results:rw","-v",
              "/tmp/t:/ivanka-timer.py:ro","-v","/tmp/i:/usr/local/bin/ivanka:ro"]
        info={"Id":"a"*64,"Image":"b"*64,"State":{"Pid":123},"Mounts":[]}
        with self.assertRaisesRegex(ValueError,"bind mounts differ"):
            d.verify_mounts(info,cid="a"*64,image="b"*64,argv=argv,
                            artifact="/tmp/i",digest="c"*64,pid=123)
        with self.assertRaisesRegex(ValueError,"identity differs"):
            d.verify_mounts(info,cid="e"*64,image="b"*64,argv=argv,
                            artifact="/tmp/i",digest="c"*64,pid=123)

    def test_calibration_fields_are_paired_and_pinned(self):
        with tempfile.TemporaryDirectory() as root:
            p = Path(root)/"plan.json"
            cal = Path(root)/"cal.json"
            cal.write_text("{}")
            doc = dict(schema=d.SCHEMA, base_image=d.r.PARENT_IMAGE, source_commit="a"*40,
                       artifact_path=str(Path(root)/"sealed/ivanka"), artifact_sha256="b"*64,
                       case="clonal-s000-bg180", owner="test-owner", evidence_root=str(Path(root)/"out"))
            with patch.object(d,"check_artifact"):
                for bad in ({**doc,"calibration_plan_path":str(cal)},
                            {**doc,"calibration_plan_sha256":"c"*64},
                            {**doc,"calibration_plan_path":str(cal),"calibration_plan_sha256":"c"*64}):
                    p.write_text(json.dumps(bad))
                    with self.assertRaises(ValueError):
                        d.load_plan(p,d.r.sha256(p))
                good = {**doc,"calibration_plan_path":str(cal),"calibration_plan_sha256":d.r.sha256(cal)}
                p.write_text(json.dumps(good))
                self.assertEqual(d.load_plan(p,d.r.sha256(p)),good)
                cal.write_text('{"drift":true}')
                with self.assertRaisesRegex(ValueError,"calibration plan digest differs"):
                    d.load_plan(p,d.r.sha256(p))

    def test_replacement_binding_uses_exact_candidate_not_parent(self):
        with tempfile.TemporaryDirectory() as root:
            root = Path(root)
            cal = root/"cal.json"
            cal.write_text("{}")
            candidate = root/"calibrated"/"clonal-s000-bg180"
            candidate.mkdir(parents=True)
            manifest = candidate/"manifest.json"
            manifest.write_text("{}")
            hashes = {"reads/R1.fastq.gz":"a"*64,"reads/R2.fastq.gz":"b"*64}
            binding = {"candidate_root":str(candidate.parent),"cases":{
                candidate.name:{"candidate_sha256":hashes,"candidate_manifest_sha256":d.r.sha256(manifest)}}}
            doc = {"case":candidate.name,"calibration_plan_path":str(cal),
                   "calibration_plan_sha256":d.r.sha256(cal)}
            with patch("benchmarks.expanded.calibration_execution.load_plan",return_value=binding) as loader, \
                 patch.object(d,"verify_reads") as verify, \
                 patch.object(d.r,"load_frozen",side_effect=AssertionError("parent rival reuse")):
                self.assertEqual(d.case_binding(doc,root/"parent",root/"ledger"),
                                 (candidate,hashes,d.r.sha256(manifest),binding))
                loader.assert_called_once_with(cal,d.r.sha256(cal),root/"parent",[candidate.name])
                verify.assert_called_once_with(candidate,hashes)
                manifest.write_text('{"changed":true}')
                with self.assertRaisesRegex(ValueError,"calibration manifest differs"):
                    d.case_binding(doc,root/"parent",root/"ledger")

    def test_preflight_rejects_forbidden_token_in_evidence_path(self):
        doc = {"artifact_path":"/tmp/sealed/ivanka","artifact_sha256":"a"*64,
               "base_image":d.r.PARENT_IMAGE,"source_commit":"a"*40,
               "case":"complex_mixture-s001","owner":"test-owner",
               "evidence_root":"/tmp/panel-candidate/complex_mixture-s001"}
        contract = {"profile":{"threads":10,"memory_bytes":4000000000,"background":False}}
        with patch.object(d,"check_artifact",return_value=Path(doc["artifact_path"])):
            with self.assertRaisesRegex(ValueError,"reference or truth"):
                d.preflight_command(doc,"/tmp/case","/tmp/timer.py",contract)
            good = {**doc,"evidence_root":"/tmp/canary-candidate/complex_mixture-s001"}
            cmd = d.preflight_command(good,"/tmp/case","/tmp/timer.py",contract)
        self.assertIn("--cpus=10",cmd)
        self.assertIn("/tmp/canary-candidate/complex_mixture-s001/outputs:/results:rw",cmd)

    def test_prepare_validates_spawn_argv_before_any_grant(self):
        doc = {"artifact_path":"/tmp/sealed/ivanka","artifact_sha256":"a"*64,
               "base_image":d.r.PARENT_IMAGE,"source_commit":"a"*40,
               "case":"complex_mixture-s001","owner":"test-owner",
               "evidence_root":"/tmp/panel-candidate/complex_mixture-s001"}
        contract = {"priority":1,"profile":{"threads":10,"memory_bytes":4000000000,
                                            "background":False}}
        with patch.object(d.r,"verify_pins"), \
             patch.object(d,"case_binding",return_value=(Path("/tmp/case"),{"reads/R1.fastq.gz":"r"*64,"reads/R2.fastq.gz":"s"*64},"m"*64,None)), \
             patch.object(d.r,"verify_guard_source_pins",return_value={}), \
             patch.object(d.r,"verify_px_store_binding",return_value={"graphroot":"/tmp/store"}), \
             patch.object(d.r,"verify_shared_px_boundary",return_value={}), \
             patch.object(d.r,"pinned_podman_env",return_value={}), \
             patch.object(d.frozen,"pinned",return_value={"ivanka":d.r.PARENT_IMAGE}), \
             patch.object(d.r,"_default_inspect",return_value=(0,"sha256:"+d.r.PARENT_IMAGE)), \
             patch.object(d.r,"parallel_contract",return_value=contract), \
             patch.object(d,"check_artifact",return_value=Path(doc["artifact_path"])):
            with self.assertRaisesRegex(ValueError,"reference or truth"):
                d.prepare(doc,"p"*64)
            good = {**doc,"evidence_root":"/tmp/canary-candidate/complex_mixture-s001"}
            prepared, _, case_dir, _ = d.prepare(good,"p"*64)
        self.assertEqual(prepared["plan"],good)
        self.assertEqual(case_dir,Path("/tmp/case"))
