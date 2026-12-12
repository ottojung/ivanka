"""Recovery must never be conditional on already-restored watchdog readiness."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from fail_closed_guard import parallel_recovery_monitor as m
from fail_closed_guard.errors import GuardExceeded


class MonitorTests(unittest.TestCase):
    LIVE = {"pid": 41, "fingerprint": [7, 9], "cmdline_sha": "a" * 64}
    TABLE = {41: {"starttime": 7, "pid_ns": 9, "cmdline_sha": "a" * 64}}

    def exercise(self, ready, *, claims=True, valid=True, controller=None):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            base = root / "budget-baseline.json"
            base.write_text(json.dumps({"image_store": str(root / "images")}))
            directory = root / "state" / "parallel-claims"
            directory.mkdir(parents=True)
            if claims:
                (directory / "claim.json").write_text(
                    "{}" if controller is None else json.dumps({"controller": controller}))
            recover = Mock(return_value=[{"state": "recovered", "lease": "exact"}])
            check = Mock(side_effect=ready) if isinstance(ready, Exception) else Mock(return_value=ready)
            with patch("assembler_bench.exploratory_policy.checked", return_value={}), \
                 patch("assembler_bench.px_execution.checked_baseline", return_value=base if valid else None):
                if not valid:
                    with self.assertRaisesRegex(GuardExceeded, "parallel_recovery_invalid_config"):
                        m.once(root, root / "registry.json", readiness=check, recover=recover)
                    recover.assert_not_called()
                    check.assert_not_called()
                    return
                row = m.once(root, root / "registry.json", readiness=check, recover=recover,
                             snapshot=lambda: self.TABLE)
                self.assertEqual(check.call_args.kwargs["graphroot"], str(root / "images" / "store"))
                if row["status"] == "maintenance":
                    recover.assert_called_once_with(root, root / "registry.json")
                else:
                    recover.assert_not_called()
                return row

    def test_healthy_does_not_sweep(self):
        self.assertEqual(self.exercise({"ready": True}, controller=self.LIVE)["status"], "ready")
        self.assertEqual(self.exercise({"ready": True}, claims=False)["status"], "ready")

    def test_ready_watchdog_still_sweeps_dead_controller_claim(self):
        # A dead peer's claim refuses every new admission even while the
        # watchdog is ready; the monitor must offer it to exact recovery.
        for controller in (None, dict(self.LIVE, pid=42), dict(self.LIVE, fingerprint=[8, 9])):
            with self.subTest(controller=controller):
                row = self.exercise({"ready": True}, controller=controller)
                self.assertEqual(row["status"], "maintenance")
                self.assertEqual(row["reason"], "parallel_peer_identity_lost")
                self.assertEqual(row["recovery"], [{"state": "recovered", "lease": "exact"}])

    def test_stale_readiness_recovers_without_granting_readiness(self):
        for reason in ("watchdog_unavailable", "watchdog_failed"):
            with self.subTest(reason=reason):
                row = self.exercise(GuardExceeded(reason))
                self.assertEqual(row["status"], "maintenance")
                self.assertEqual(row["recovery"], [{"state": "recovered", "lease": "exact"}])
                self.assertNotIn("ready", row)

    def test_unbound_namespace_never_recovers(self):
        self.assertEqual(self.exercise(GuardExceeded("watchdog_unbound"))["status"], "blocked")

    def test_no_claims_waits(self):
        self.assertEqual(self.exercise(GuardExceeded("watchdog_unavailable"), claims=False)["status"], "waiting")

    def test_bad_baseline_never_attempts(self):
        self.exercise({"ready": True}, valid=False)
