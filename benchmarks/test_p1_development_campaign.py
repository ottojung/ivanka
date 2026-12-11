import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from scripts import p1_development_campaign as c


class CampaignTests(unittest.TestCase):
    def test_duplicate_scientific_arm_refused(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            plans = []
            for i in range(2):
                p=root/f"plan{i}"
                p.write_text("{}")
                plans.append(dict(path=str(p),sha256=c.d.r.sha256(p)))
            manifest=root/"manifest"
            manifest.write_text(json.dumps({"schema":c.SCHEMA,"plans":plans}))
            def fake(path, pin):
                return {"source_commit":"a"*40,"artifact_sha256":"b"*64,"case":"same",
                        "owner":path.stem,"evidence_root":str(root/path.stem)}
            with patch.object(c.d,"load_plan",side_effect=fake), patch.object(c.d,"prepare",return_value=({},None,None,None)):
                with self.assertRaisesRegex(ValueError,"duplicate scientific"):
                    c.load_manifest(manifest,c.d.r.sha256(manifest))

    def test_admission_wait_does_not_issue_grant(self):
        with tempfile.TemporaryDirectory() as temp:
            entry={"plan":{"owner":"owner","case":"case","source_commit":"a"*40},"sha256":"b"*64}
            row=c.run_entry(entry,Path(temp),wait_seconds=1,
                            admission=lambda *a,**k:False,
                            grant=lambda _:self.fail("issued grant"))
            self.assertEqual(row["status"],"controller_unsealed")
            self.assertEqual(row["returncode"],2)

    def test_watchdog_mismatch_precedes_grant_or_spawn(self):
        with tempfile.TemporaryDirectory() as temp:
            entry={"plan":{"owner":"owner","case":"case","source_commit":"a"*40},
                   "sha256":"b"*64}
            reason = "watchdog_source_mismatch: parallel_p1_reservation.py"
            row=c.run_entry(entry,Path(temp),wait_seconds=1,
                            admission=lambda *a,**k:True,
                            watchdog_check=lambda _:reason,
                            grant=lambda _:self.fail("issued grant"),
                            spawn=lambda *a,**k:self.fail("spawned"))
            self.assertEqual(row["status"],"controller_unsealed")
            self.assertEqual(row["reason"],"watchdog_preflight_refused")
            self.assertEqual(row["error"],reason)

    def test_global_watchdog_mismatch_does_not_create_campaign(self):
        with tempfile.TemporaryDirectory() as temp:
            out=Path(temp)/"campaign"
            plan={"plan":{"owner":"owner"},"sha256":"b"*64}
            argv=["--manifest",str(Path(temp)/"manifest"),"--manifest-sha256","a"*64,
                  "--out",str(out),"--slots","1","--armed"]
            with (patch.object(c,"load_manifest",return_value=[plan]),
                  patch.object(c.resource_pool,"read_budget",return_value=(SimpleNamespace(core_slots=3),"c"*64)),
                  patch.object(c,"retained_watchdog_refusal",return_value="watchdog_source_mismatch"),
                  patch("builtins.print") as output):
                self.assertEqual(c.main(argv),2)
            self.assertFalse(out.exists())
            self.assertEqual(json.loads(output.call_args.args[0])["global_preflight_reason"],
                             "watchdog_source_mismatch")

    def test_success_requires_independent_readback(self):
        with tempfile.TemporaryDirectory() as temp:
            entry={"plan":{"owner":"owner","case":"case","source_commit":"a"*40},
                   "sha256":"b"*64,"path":"/tmp/plan"}
            old={"schema":"ivanka.p1.development-readback.v1",
                 "qualification_claim":False,"plan_sha256":"b"*64,
                 "diagnostic_sha256":"c"*64,"score":100,"ratio_to_best_rival":1}
            new={**old,"schema":"ivanka.p1.development-hybrid-readback.v1",
                 "score":50,"ratio_to_best_rival":.5,
                 "score_origin":"raw_multitruth_exclusive_alignment_v1","status":"success"}
            row=c.run_entry(entry,Path(temp),wait_seconds=1,
                            admission=lambda *a,**k:True,grant=lambda _:"slot",
                            watchdog_check=lambda _:None,
                            spawn=lambda *a,**k:SimpleNamespace(returncode=0),
                            retire=lambda *_:{"policy_verified":True},
                            verify=lambda *_:old,hybrid_verify=lambda *_:(old,new))
            self.assertEqual(row["status"],"controller_terminal")
            self.assertEqual(row["score"],50)
            self.assertEqual(row["historical_max_score"],100)
            self.assertEqual(c.d.r.sha256(Path(row["readback_path"])),row["readback_sha256"])
            self.assertEqual(c.d.r.sha256(Path(row["hybrid_readback_path"])),row["hybrid_readback_sha256"])
            self.assertEqual(json.loads(Path(row["readback_path"]).read_bytes()),old)
            self.assertEqual(json.loads(Path(row["hybrid_readback_path"]).read_bytes()),new)

    def test_stop_or_boundary_prevents_advisory_admission(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            for name in ("STOP","P1_BOUNDARY_CLAIM"):
                p=root/name;p.write_text("hold")
                with patch.object(c,"capacity_hint",side_effect=AssertionError("should not call")):
                    self.assertFalse(c.ready(root))
                p.unlink()

    def test_unavailable_hybrid_does_not_become_a_legacy_score(self):
        with tempfile.TemporaryDirectory() as temp:
            entry={"plan":{"owner":"owner","case":"case","source_commit":"a"*40},
                   "sha256":"b"*64,"path":"/tmp/plan"}
            old={"schema":"ivanka.p1.development-readback.v1","qualification_claim":False,
                 "plan_sha256":"b"*64,"diagnostic_sha256":"c"*64,
                 "score":100,"ratio_to_best_rival":1}
            new={**old,"schema":"ivanka.p1.development-hybrid-readback.v1",
                 "score":None,"ratio_to_best_rival":None,
                 "score_origin":"raw_multitruth_exclusive_alignment_v1",
                 "status":"alignment_unavailable"}
            row=c.run_entry(entry,Path(temp),wait_seconds=1,
                            admission=lambda *a,**k:True,grant=lambda _:"slot",
                            watchdog_check=lambda _:None,
                            spawn=lambda *a,**k:SimpleNamespace(returncode=0),
                            retire=lambda *_:{"policy_verified":True},
                            verify=lambda *_:old,hybrid_verify=lambda *_:(old,new))
            self.assertEqual(row["status"],"controller_terminal")
            self.assertEqual(row["alignment_status"],"alignment_unavailable")
            self.assertIsNone(row["score"])
            self.assertIsNone(row["ratio_to_best_rival"])
            self.assertEqual(row["historical_max_score"],100)
