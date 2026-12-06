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

    def fixture_lane(self, p):
        p.mkdir()
        (p/"lane.json").write_text(json.dumps({"schema":o.queue.SCHEMA,
            "plan_sha256":"pin","owner":"lane","qualification_claim":False}))
        b=p/"batch-0000";b.mkdir()
        return b

    def test_torn_summary_preserves_terminal_controller_observation(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"test-queue"
            b=self.fixture_lane(p)
            (b/"controller-summary.json").write_bytes(b"")
            with patch.object(o.queue.core,"terminal_summary_valid",
                              side_effect=lambda result,case:case=="a"):
                result=o.lane_status(self.doc(),p,"pin",[],{},10,{"status":"clear"})
            self.assertEqual(result["unsealed_terminal_controllers"],1)
            self.assertEqual(result["status"],"blocked")
            self.assertIn("controller_summary_unreadable",result["warnings"])
            self.assertNotIn("controller_statuses",result)

    def test_torn_terminal_marker_is_blocked_not_success(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"test-queue"
            self.fixture_lane(p)
            marker=p.parent/"test-terminal"
            for data in (b"",b"\xff",b"256",b"0x0"):
                with self.subTest(data=data):
                    marker.write_bytes(data)
                    result=o.lane_status(self.doc(),p,"pin",[],{},10,{"status":"clear"})
                    self.assertEqual(result["status"],"blocked")
                    self.assertIn("service_terminal_unreadable",result["warnings"])
                    self.assertNotIn("service_returncode",result)

    def test_partial_duplicate_foreign_summary_rosters_blocked(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"test-queue"
            b=self.fixture_lane(p)
            for cases in (["a"],["a","a"],["a","b","x"]):
                with self.subTest(cases=cases):
                    (b/"controller-summary.json").write_text(json.dumps(
                        {"controllers":[{"case":c,"status":"controller_terminal"} for c in cases]}))
                    result=o.lane_status(self.doc(),p,"pin",[],{},10,{"status":"clear"})
                    self.assertEqual(result["status"],"blocked")
                    self.assertIn("controller_summary_unreadable",result["warnings"])

    def test_missing_inventory_is_explicit_no_stale_counts(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)
            result=o.collect({"inventory_path":str(p/"absent"),"inventory_sha256":"pin"},
                             p,{"lanes":{"old":{"sealed_arms":40}}},10)
            self.assertEqual(result["lanes"],{})
            self.assertEqual(result["errors"][0]["dependency"],"inventory")
            self.assertFalse(result["qualification_claim"])
