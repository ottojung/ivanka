"""Exercise the production default stopper after an independent observer wins."""
from contextlib import nullcontext
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from benchmarks.fail_closed_guard import binding, lease, p1_harness, teardown, watch
from benchmarks.fail_closed_guard.errors import GuardExceeded

CID = "a"*64


class ExactTeardownTests(unittest.TestCase):
    def run_arm(self, root, *, inspect_absent, reason="measurement_unavailable"):
        stop_path = root/"STOP"
        stop_path.write_text("owner\n")
        table = {100: {"pid": 100, "ppid": 1, "starttime": 5, "pid_ns": 7,
                       "cmdline_sha": "x", "rss": 1000, "cgroup": "0::/",
                       "structural_unavailable": False}}
        def spawn(cidfile, env):
            Path(cidfile).write_text(CID+"\n")

        def bound(*args, **kwargs):
            return {"cid": CID, "pid": 100, "fingerprint": [5, 7],
                    "starttime": 5, "pid_ns": 7, "stable": True, "cmdline_sha": "x"}

        def interrupted(_bound, **kwargs):
            proof = kwargs["stop"](CID)
            teardown.require_proof(proof, CID)
            raise GuardExceeded(reason, teardown=proof, guard_result={"teardown": proof})

        with patch.object(binding, "inspect_pid", return_value=100), \
                patch.object(watch, "watch_bound", side_effect=interrupted), \
                patch.object(teardown, "_inspected", side_effect=inspect_absent) as inspect, \
                patch.object(teardown.subprocess, "run") as rm:
            # Guard internals also use subprocess.run only via patched inspect.
            # Reconcile starts from the empty journal, so no Podman call is needed.
            with self.assertRaises(GuardExceeded) as raised:
                p1_harness.run_prospective(
                    owner="owner", lease_root=root, stop_path=stop_path, disk_path=str(root),
                    spawn=spawn, env={}, lock=nullcontext(),
                    watchdog_ready=lambda: {"ready": True, "identity_bound": True,
                                            "starttime": 1, "pid_ns": 7},
                    running=lambda: True, measure=lambda: True, snapshot=lambda: table,
                    bind_container=bound, wall_seconds=30)
            self.assertFalse(rm.called)
            self.assertGreaterEqual(inspect.call_count, 1)
            return raised.exception, stop_path

    def test_observer_already_removed_exact_cid_closes_lease_not_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # Initial empty-journal lease clearance lists the store.
            with patch.object(lease, "reconcile", return_value={"blocked": [], "closed": []}):
                err, stop_path = self.run_arm(root, inspect_absent=[False, False])
            self.assertEqual(err.reason, "measurement_unavailable")
            self.assertTrue(teardown.valid_proof(err.teardown, CID))
            self.assertFalse(err.teardown["container_removed"])
            self.assertEqual(err.teardown["method"], "exact_cid_inspect")
            self.assertFalse(stop_path.exists())
            self.assertEqual([r["state"] for r in lease.latest(lease.events(root)).values()],
                             ["released"])

    def test_unrelated_inspect_error_cannot_close_lease(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch.object(lease, "reconcile", return_value={"blocked": [], "closed": []}):
                err, stop_path = self.run_arm(root, inspect_absent=subprocess.CalledProcessError(125, ["podman"]))
            self.assertEqual(err.reason, "measurement_unavailable")
            self.assertTrue(stop_path.exists())
            self.assertEqual([r["state"] for r in lease.latest(lease.events(root)).values()],
                             ["active"])

    def run_spawn_failure(self, root, spawn):
        stop_path = root / "STOP"
        stop_path.write_text("owner\n")
        with patch.object(lease, "reconcile",
                          return_value={"blocked": [], "closed": []}):
            with self.assertRaises(GuardExceeded) as raised:
                p1_harness.run_prospective(
                    owner="owner", lease_root=root, stop_path=stop_path,
                    disk_path=str(root), spawn=spawn, env={}, lock=nullcontext(),
                    watchdog_ready=lambda: {"ready": True, "identity_bound": True,
                                            "starttime": 1, "pid_ns": 7},
                    running=lambda: True, measure=lambda: True,
                    snapshot=lambda: {}, wall_seconds=30)
        return raised.exception

    def test_spawn_failure_preserves_no_cid_abort_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            def spawn(cidfile, env):
                raise OSError("launcher refused before Popen")

            err = self.run_spawn_failure(root, spawn)
            self.assertEqual(err.reason, "spawn_failed")
            self.assertIsNone(err.teardown)
            abort = err.guard_result["startup_abort"]
            self.assertEqual((abort["event"], abort["reason"], abort["lease_state"]),
                             ("startup_abort", "spawn_failed", "active_unreleased"))
            self.assertEqual((abort["late_cid"], abort["late_cid_after_reap"]),
                             ("absent", "absent"))
            self.assertNotIn("cid", abort)
            self.assertNotIn("teardown", abort)
            # A failed spawn never releases the lease; an operator reconciles it.
            self.assertEqual([r["state"] for r in
                              lease.latest(lease.events(root)).values()], ["active"])

    def test_spawn_failure_after_cidfile_records_exact_teardown(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            def spawn(cidfile, env):
                Path(cidfile).write_text(CID + "\n")
                raise OSError("launcher died after writing the cidfile")

            with patch.object(teardown, "_inspected", return_value=False):
                err = self.run_spawn_failure(root, spawn)
            abort = err.guard_result["startup_abort"]
            self.assertEqual(abort["cid"], CID)
            self.assertTrue(teardown.valid_proof(abort["teardown"], CID))
