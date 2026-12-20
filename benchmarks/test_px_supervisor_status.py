"""Durable PX supervisor status is bounded, public and only advisory."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from assembler_bench import px_cohort_scheduler as sched
from assembler_bench import px_parallel_supervisor as parallel
from assembler_bench import px_supervisor as sup
from assembler_bench import px_supervisor_status as status
from fail_closed_guard import resource_pool
from fail_closed_guard.resource_budget import Budget, GIB


class DocumentTests(unittest.TestCase):
    def test_every_row_and_text_is_bounded(self):
        blocked = [{"arm": {"tool_id": "minia", "cohort": "physical",
                            "alias": "PX-R001"},
                    "reason": "missing_retry_history", "missing_attempt": 1}
                   ] * (status.MAX_ROWS + 20)
        document = status.document(
            {"status": "deferred", "completed": [], "deferred": [],
             "remaining": 3, "blocked": blocked},
            mode="parallel", now=7,
            deferred_reasons={
                "px:minia-physical-PX-R001": "x" * (status.MAX_TEXT + 50)},
            safety_gates=[{"gate": "startup_recovery", "state": "refused",
                           "stop": "STOP.abc",
                           "reason": "stale_stop_lease_ambiguous"}])
        self.assertEqual(document["schema"], status.SCHEMA)
        self.assertEqual(document["remaining"], 3)
        self.assertEqual(len(document["blocked"]), status.MAX_ROWS)
        self.assertEqual(document["blocked"][0]["arm"],
                         "minia-physical-PX-R001")
        self.assertEqual(document["blocked"][0]["missing_attempt"], 1)
        self.assertEqual(len(document["deferred"][0]["reason"]),
                         status.MAX_TEXT)
        self.assertEqual(document["safety_gates"][0]["reason"],
                         "stale_stop_lease_ambiguous")

    def test_deferred_arm_without_a_reason_stays_visible(self):
        document = status.document(
            {"status": "deferred", "completed": [],
             "deferred": ["px:ray-physical-PX-R001"], "remaining": 1},
            mode="parallel", now=1)
        self.assertEqual(document["deferred"],
                         [{"arm": "px:ray-physical-PX-R001"}])

    def test_invalid_cycle_inputs_are_refused(self):
        for result, mode, now in (({"status": "unknown"}, "parallel", 1),
                                  ({"status": "idle"}, "other", 1),
                                  ({"status": "idle"}, "parallel", "1")):
            with self.subTest(result=result, mode=mode, now=now):
                with self.assertRaises(ValueError):
                    status.document(result, mode=mode, now=now)

    def test_private_text_is_refused_before_it_is_written(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                status.publish(
                    Path(tmp), {"status": "idle"}, mode="parallel", now=1,
                    safety_gates=[{"gate": "startup_recovery",
                                   "reason": "/workspace/private"}])
            self.assertFalse(status.status_path(tmp).exists())

    def test_publish_replaces_the_document_atomically(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first = status.publish(root, {"status": "idle"}, mode="parallel",
                                   now=1)
            second = status.publish(root, {"status": "stopped"}, mode="serial",
                                    now=2)
            self.assertNotEqual(first, second)
            document = json.loads(status.status_path(root).read_text())
            self.assertEqual(document["cycle_status"], "stopped")
            self.assertEqual(document["mode"], "serial")
            self.assertEqual([p.name for p in (root / "state").iterdir()],
                             ["supervisor-status.json"])

    def test_failed_publish_is_advisory_and_leaves_no_temporary(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            result = {"status": "idle"}
            with patch.object(status.sched.os, "replace",
                              side_effect=OSError("no space")):
                self.assertIsNone(status.publish(
                    root, result, mode="parallel", now=1))
            self.assertEqual(result, {"status": "idle"})
            self.assertEqual(list((root / "state").iterdir()), [])

    def test_reasons_of_no_longer_deferred_arms_are_dropped(self):
        reasons = {"px:ray-physical-PX-R001": "retry preservation",
                   "px:minia-physical-PX-R159": "deferred"}
        self.assertEqual(
            status.live_reasons({"deferred": ["px:minia-physical-PX-R159"]},
                                reasons),
            {"px:minia-physical-PX-R159": "deferred"})
        self.assertEqual(status.live_reasons({"deferred": []}, reasons), {})
        self.assertEqual(status.live_reasons({"deferred": ["px:x"]}, None), {})


class ParallelPublicationTests(unittest.TestCase):
    def _supervisor(self, root):
        supervisor = MagicMock()
        supervisor.root = root
        supervisor.registry = root / "registry.json"
        supervisor.remap_runner = None
        supervisor._stopped.return_value = False
        return supervisor

    def _root(self, tmp):
        root = Path(tmp)
        (root / "state").mkdir()
        (root / "receipts").mkdir()
        resource_pool.initialize(
            root, Budget(10, 10*GIB, 1, 1, 10, 4_000_000_000))
        return root

    def test_deferred_cycle_records_arm_reason_and_remaining(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._root(tmp)
            supervisor = self._supervisor(root)
            supervisor._run_arm.return_value = "deferred"
            arm = {"tool_id": "opaque", "alias": "PX-R001",
                   "cohort": "physical"}
            plan = {"tools": ["opaque"],
                    "expected_counts": {"physical": 1, "synthetic": 1},
                    "remap_all_ids": []}
            with patch.object(parallel.sup.terminal_recovery,
                              "consume_records"), \
                    patch.object(parallel.sup, "eligibility_fingerprint",
                                 return_value="pin"), \
                    patch.object(sched, "build_plan", return_value=plan), \
                    patch.object(sched, "resume", return_value=[arm]), \
                    patch.object(sched, "verify_receipt", return_value=None), \
                    patch.object(parallel.sup, "verify_handoff",
                                 return_value=True), \
                    patch.object(sched, "write_checkpoint"):
                result = parallel.start_parallel(supervisor)
            self.assertEqual(result["status"], "deferred")
            document = json.loads(status.status_path(root).read_text())
            self.assertEqual(document["cycle_status"], "deferred")
            self.assertEqual(document["remaining"], 1)
            self.assertEqual(document["deferred"],
                             [{"arm": parallel.request_key(arm),
                               "reason": "deferred"}])

    def test_blocked_plan_and_startup_gates_are_recorded(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._root(tmp)
            supervisor = self._supervisor(root)
            blocked = [{"arm": {"tool_id": "savage-denovo",
                                "cohort": "physical", "alias": "PX-R040"},
                        "reason": "missing_retry_history", "missing_attempt": 1}]
            plan = {"tools": ["opaque"],
                    "expected_counts": {"physical": 0, "synthetic": 0},
                    "remap_all_ids": [], "blocked": blocked}
            recovery = [{"state": "refused", "stop": "STOP.abc",
                         "reason": "stale_stop_lease_active"}]
            with patch.object(parallel.sup.terminal_recovery,
                              "consume_records"), \
                    patch.object(parallel.sup, "eligibility_fingerprint",
                                 return_value="pin"), \
                    patch.object(parallel.parallel_stale_stop, "tokens",
                                 return_value=["STOP.abc"]), \
                    patch.object(parallel.parallel_recovery_sweep,
                                 "from_registry", return_value=recovery), \
                    patch.object(sched, "build_plan", return_value=plan), \
                    patch.object(sched, "resume", return_value=[]), \
                    patch.object(parallel.sup, "verify_handoff",
                                 return_value=True):
                result = parallel.start_parallel(supervisor)
            self.assertEqual(result["status"], "idle")
            document = json.loads(status.status_path(root).read_text())
            self.assertEqual(document["blocked"], [
                {"arm": "savage-denovo-physical-PX-R040",
                 "reason": "missing_retry_history", "missing_attempt": 1}])
            self.assertEqual(document["safety_gates"], [
                {"gate": "startup_recovery", "state": "refused",
                 "stop": "STOP.abc", "reason": "stale_stop_lease_active"}])


class SerialPublicationTests(unittest.TestCase):
    def test_serial_cycle_publishes_its_status(self):
        with tempfile.TemporaryDirectory(prefix="px-status-") as tmp:
            root = Path(tmp)
            baseline = root / "baseline.json"
            baseline.write_text(json.dumps({}))
            source = type("Source", (), {"case": lambda self, c, a: None})()
            supervisor = sup.BackgroundSupervisor(
                root / "registry.json", baseline, source, root,
                runner=lambda *a, **k: None)

            def one_arm(plan_, pending):
                yield {"cohort": "synthetic", "tool_id": "minia",
                       "alias": "PX-A", "input_sha256": "c" * 64}

            with patch.object(sup.sched, "build_plan",
                              return_value={"tools": ["minia"],
                                            "pending": []}), \
                    patch.object(sup.sched, "resume", return_value=[]), \
                    patch.object(sup, "balanced_pending", one_arm), \
                    patch.object(sup, "verify_handoff", return_value=True), \
                    patch.object(sup.BackgroundSupervisor, "_run_arm",
                                 return_value="success"), \
                    patch.object(sup.terminal_recovery, "consume_records"):
                supervisor.start(armed=True)
            document = json.loads(status.status_path(root).read_text())
            self.assertEqual(document["mode"], "serial")
            self.assertEqual(document["cycle_status"], "idle")


if __name__ == "__main__":
    unittest.main()
