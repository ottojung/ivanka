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
