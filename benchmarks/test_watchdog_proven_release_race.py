"""A closed exact-CID pilot is not a failed observation of an active lease."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fail_closed_guard import lease, watchdog
from fail_closed_guard.errors import GuardExceeded

CID = "a" * 64
OWNER = "operator-p1"
WORKER = "p1-exact-case"


class ProvenReleaseRaceTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.proof = {"cid": CID, "container_removed": True,
                      "fresh_absence_check": True}
        lease.acquire(self.root, WORKER, "pilot", owner=OWNER, cid=CID)
        self.assertEqual(watchdog.discover_workers(self.root), [WORKER])
        self.patches = [
            patch.object(watchdog, "pin_env", return_value={}),
            patch.object(watchdog, "verify_namespace", return_value=True),
            patch.object(watchdog.heartbeat, "advertise"),
            patch.object(watchdog.heartbeat, "withdraw"),
            patch.object(watchdog.teardown, "_inspected", return_value=False),
        ]
        self.pin, self.namespace, self.advertise, self.withdraw, self.inspect = [
            p.start() for p in self.patches]
        for p in self.patches:
            self.addCleanup(p.stop)

    def release(self, proof=None):
        lease.release(self.root, WORKER, owner=OWNER, cid=CID, proof=proof)

    def observe(self):
        return watchdog.check_once(self.root, WORKER, storage_conf="fixture",
                                   graphroot="fixture")

    def test_proven_release_is_neutral_and_preserves_readiness(self):
        self.release(self.proof)
        result = self.observe()
        self.assertEqual(result["result"], "released")
        self.assertEqual(result["reason"], "lease_released_before_observation")
        self.inspect.assert_called_once_with({}, CID)
        self.withdraw.assert_not_called()
        self.advertise.assert_not_called()
        e = watchdog.read_evidence(self.root)[-1]
        self.assertEqual(e["result"], "released")
        self.assertEqual(e["action"], "none")

    def test_ordinary_px_cleanup_proof_is_neutral(self):
        self.release({"pilot_container_id": CID, "container_removed": False,
                      "fresh_absence_check": True, "kernel_enforcement": False})
        self.assertEqual(self.observe()["result"], "released")
        self.withdraw.assert_not_called()

    def test_ordinary_px_cleanup_missing_fresh_proof_fails_closed(self):
        self.release({"pilot_container_id": CID, "container_removed": True,
                      "kernel_enforcement": False})
        with self.assertRaises(GuardExceeded):
            self.observe()
        self.withdraw.assert_called_once()

    def test_no_proof_remains_fail_closed(self):
        self.release()
        with self.assertRaises(GuardExceeded) as ctx:
            self.observe()
        self.assertEqual(ctx.exception.reason, "invalid_lease")
        self.withdraw.assert_called_once()

    def test_surviving_container_remains_fail_closed(self):
        self.release(self.proof)
        self.inspect.return_value = True
        with self.assertRaises(GuardExceeded):
            self.observe()
        self.withdraw.assert_called_once()

    def test_reactivated_identity_is_not_silently_skipped(self):
        self.release(self.proof)
        def reactivated(*_):
            lease.acquire(self.root, WORKER, "pilot", owner=OWNER, cid=CID)
            return False
        self.inspect.side_effect = reactivated
        with self.assertRaises(GuardExceeded):
            self.observe()
        self.withdraw.assert_called_once()

    def test_supervisor_discovery_release_race_does_not_withdraw(self):
        self.release(self.proof)
        # Discovery's first result was captured immediately before release.
        with patch.object(watchdog, "discover_workers",
                          side_effect=[[WORKER], []]):
            result = watchdog.supervise(
                self.root, storage_conf="fixture", graphroot="fixture",
                ticks=2, sleep=lambda _: None)
        self.assertEqual(result["ticks"], 2)
        self.withdraw.assert_not_called()
        self.advertise.assert_called_once()

    def test_foreign_proof_remains_fail_closed(self):
        self.release(dict(self.proof, cid="b" * 64))
        with self.assertRaises(GuardExceeded):
            self.observe()
        self.inspect.assert_not_called()
        self.withdraw.assert_called_once()

    def observe_limit_race(self, proof):
        # The first read observes an expired live lease; the ownership
        # recheck sees a controller's exact-CID release.
        current = watchdog.bound_from_lease(self.root, WORKER, {})
        def close_during_recheck(*args):
            self.release(proof)
            return {"state": "released", "cid": CID}
        with patch.object(watchdog, "bound_from_lease") as lookup:
            def resolve(*args):
                if lookup.call_count == 1:
                    return current
                return close_during_recheck(*args)
            lookup.side_effect = resolve
            return watchdog.check_once(self.root, WORKER, storage_conf="fixture",
                graphroot="fixture", wall_clock=lambda: current["durable_start"]+2500)

    def test_proven_release_during_limit_teardown_preserves_peers(self):
        result = self.observe_limit_race(self.proof)
        self.assertEqual(result["reason"], "lease_released_during_limit_teardown")
        self.assertEqual(result["result"], "released")
        self.withdraw.assert_not_called()
        self.advertise.assert_not_called()
        self.inspect.assert_called_once_with({}, CID)
        self.assertEqual(watchdog.read_evidence(self.root)[-1]["result"], "released")

    def test_release_during_limit_without_proof_still_withdraws(self):
        with self.assertRaises(GuardExceeded) as ctx:
            self.observe_limit_race(None)
        self.assertEqual(ctx.exception.reason, "wall_limit")
        self.withdraw.assert_called_once()
        self.advertise.assert_not_called()

    def test_release_during_limit_with_live_cid_still_withdraws(self):
        self.inspect.return_value = True
        with self.assertRaises(GuardExceeded):
            self.observe_limit_race(self.proof)
        self.withdraw.assert_called_once()
        self.advertise.assert_not_called()
