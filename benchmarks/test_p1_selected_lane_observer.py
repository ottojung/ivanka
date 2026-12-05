import json
from pathlib import Path
import tempfile
import unittest
from scripts import p1_selected_lane_observer as o


class ObserverTests(unittest.TestCase):
    def doc(self):
        return {"owner":"lane","batches":[{"cases":["a","b"]}]}

    def test_plan_without_execution_is_not_running(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"queue"
            result=o.lane_status(self.doc(),p,"pin",[],{},10,{"status":"clear"})
            self.assertEqual(result["status"],"not_launched")
            self.assertEqual(result["sealed_arms"],0)

    def test_failed_service_is_blocked(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"test-queue"
            (p.parent/"test-service-terminal").write_text("1\n")
            result=o.lane_status(self.doc(),p,"pin",[],{},10,{"status":"clear"})
            self.assertEqual(result["status"],"blocked")
            self.assertIn("lane_blocked",result["warnings"])

    def test_only_live_matching_claim_counts(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"queue"
            claims=[{"owner":"lane-0000-a","controller_live":True},
                    {"owner":"lane-0000-b","controller_live":False},
                    {"owner":"other-0000-a","controller_live":True},
                    {"owner":"lane-successor-0000-a","controller_live":True},
                    {"owner":"lane-0001-a","controller_live":True},
                    {"owner":"lane-0000-c","controller_live":True}]
            result=o.lane_status(self.doc(),p,"pin",claims,{},10,{"status":"clear"})
            self.assertEqual(result["live_claims"],["lane-0000-a"])
            self.assertEqual(result["status"],"executing")

    def test_clean_drain_is_not_blocked_or_a_live_successor(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"test-queue";p.mkdir()
            (p/"lane.json").write_text(json.dumps({"schema":o.queue.SCHEMA,
                "plan_sha256":"pin","owner":"lane","qualification_claim":False}))
            (p/"DRAIN").touch()
            marker=p.parent/"test-terminal"
            marker.write_text("2\n")
            claims=[{"owner":"lane-successor-0000-a","controller_live":True}]
            r=o.lane_status(self.doc(),p,"pin",claims,{},10,{"status":"clear"})
            self.assertEqual(r["status"],"drained")
            self.assertEqual(r["live_claims"],[])
            self.assertEqual(r["warnings"],[])
            # An unsealed batch must not be called a clean drained boundary.
            (p/"batch-0000").mkdir()
            r=o.lane_status(self.doc(),p,"pin",claims,{},10,{"status":"clear"})
            self.assertEqual(r["status"],"blocked")
            marker.write_text("maintenance-timeout\n")
            r=o.lane_status(self.doc(),p,"pin",claims,{},10,{"status":"clear"})
            self.assertEqual(r["status"],"blocked")
            (p.parent/"test-service-terminal").write_text("2\n")
            with self.assertRaisesRegex(ValueError,"ambiguous"):
                o.lane_status(self.doc(),p,"pin",claims,{},10,{"status":"clear"})

    def test_receipt_hash_drift_refused(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"queue";p.mkdir()
            (p/"lane.json").write_text(json.dumps({"schema":o.queue.SCHEMA,
                "plan_sha256":"pin","owner":"lane","qualification_claim":False}))
            (p/"receipt-0000.json").write_text("{}")
            with self.assertRaises(FileNotFoundError):
                o.lane_status(self.doc(),p,"pin",[],{},10,{"status":"clear"})

    def test_disappearing_claim_controller_is_not_live(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)
            claims=o.resource_pool._directory(p)
            claims.mkdir(parents=True)
            (claims/"x.json").write_text(json.dumps({"controller":{"pid":123},
                                                     "lease_owner":"lane-0000-a"}))
            with patch.object(o.proc,"snapshot",return_value={}):
                result=o.claim_owners(p)
            self.assertEqual(result,[{"owner":"lane-0000-a","controller_live":False}])
