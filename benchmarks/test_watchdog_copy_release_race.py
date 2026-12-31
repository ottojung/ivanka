"""COPY release is neutral only after fresh exact group and store proof."""
import hashlib
import tempfile
import unittest
from pathlib import Path
import unittest.mock
from unittest.mock import patch

from fail_closed_guard import lease, watchdog
from fail_closed_guard.errors import GuardExceeded


class CopyReleaseTests(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name)
        self.conf = self.root / "storage.conf"
        self.conf.write_text("fixture")
        self.env = {"CONTAINERS_STORAGE_CONF": str(self.conf)}
        self.ident, self.base, self.graph = "copy-exact", "a"*64, "/fixture/store"
        lease.acquire(self.root, self.ident, "copy_overlay", owner=self.ident)
        lease.bind_group(self.root, self.ident, 17, 17, [11, 22], owner=self.ident,
                         plan_sha256="b"*64, graphroot=self.graph, helper=True,
                         base_image=self.base, base_layers=["c"*64],
                         storage_conf_sha256=hashlib.sha256(self.conf.read_bytes()).hexdigest())
        self.proof = {"process_group": 17, "method": "verified_exact_group",
                      "pre_exited": True, "stopped": True, "kernel_enforcement": False,
                      "orphan_cleanup": {"method": "exact_full_id_base_proof",
                                         "graphroot": self.graph, "expected_base": self.base,
                                         "expected_name": self.base[:12]+"-working-container",
                                         "baseline_ids": [], "removed": [],
                                         "fresh_absence_check": True, "kernel_enforcement": False}}
        patches = [patch.object(watchdog, "pin_env", return_value=self.env),
                   patch.object(watchdog, "verify_namespace", return_value=True),
                   patch.object(watchdog.heartbeat, "withdraw"),
                   patch.object(watchdog.heartbeat, "advertise"),
                   patch.object(watchdog.orphans, "capture_baseline", return_value={})]
        self.pin, self.namespace, self.withdraw, self.advertise, self.baseline = [p.start() for p in patches]
        for p in patches:
            self.addCleanup(p.stop)

    def release(self):
        lease.release(self.root, self.ident, owner=self.ident, proof=self.proof)

    def observe(self, snapshot=lambda: {}):
        return watchdog.check_once(self.root, self.ident, storage_conf=self.conf,
                                   graphroot=self.graph, snapshot=snapshot)

    def test_clean_race_is_neutral(self):
        self.release()
        self.assertEqual(self.observe()["result"], "released")
        self.withdraw.assert_not_called()
        self.advertise.assert_not_called()
        self.baseline.assert_called_once_with(self.env, self.graph)
        self.assertEqual(watchdog.read_evidence(self.root)[-1]["action"], "none")

    def test_wrong_group_rejected(self):
        self.proof["process_group"] = 99
        self.release()
        with self.assertRaises(GuardExceeded):
            self.observe()

    def test_reused_pid_or_live_group_rejected(self):
        self.release()
        for table in ({17: {"pgid": 55, "starttime": 90, "pid_ns": 91}},
                      {23: {"pgid": 17, "starttime": 90, "pid_ns": 91}},
                      {23: {"structural_unavailable": True}}):
            with self.subTest(table=table), self.assertRaises(GuardExceeded):
                self.observe(lambda table=table: table)

    def test_nonempty_store_rejected(self):
        self.release()
        self.baseline.return_value = {"foreign": {}}
        with self.assertRaises(GuardExceeded):
            self.observe()

    def test_storage_drift_rejected(self):
        self.release()
        self.conf.write_text("changed")
        with self.assertRaises(GuardExceeded):
            self.observe()

    def test_reactivated_identity_rejected(self):
        self.release()
        def changed(*_):
            lease.acquire(self.root, self.ident, "copy_overlay", owner=self.ident)
            return {}
        self.baseline.side_effect = changed
        with self.assertRaises(GuardExceeded):
            self.observe()

    def test_absence_is_observing_not_release_or_readiness(self):
        beat = {"pid": 42, "cid": None, "age_seconds": 0.1}
        with patch.object(watchdog, "read_heartbeat", return_value=beat), \
                patch.object(watchdog, "observe_controller", return_value={"pid": 42}), \
                patch.object(watchdog, "verify_bound", side_effect=GuardExceeded("identity_lost")):
            event = self.observe(lambda: {})
        self.assertEqual(event["result"], "observing")
        self.assertEqual(event["reason"], "copy_group_exit_pending_receipt")
        self.assertEqual(event["action"], "none")
        self.assertEqual(watchdog.bound_from_lease(self.root, self.ident, self.env)["state"], "bound_group")
        self.withdraw.assert_not_called()
        self.advertise.assert_not_called()

    def test_uncertain_or_reused_group_is_not_neutral(self):
        bound = watchdog.bound_from_lease(self.root, self.ident, self.env)
        beat = {"pid": 42}
        for table in ({17: {"pgid": 55, "starttime": 90, "pid_ns": 91}},
                      {23: {"pgid": 17}}, {23: {"structural_unavailable": True}}):
            with self.subTest(table=table), patch.object(watchdog, "observe_controller", return_value={"pid": 42}):
                self.assertFalse(watchdog.pending_copy_exit(self.root, self.ident, bound,
                    self.env, self.graph, beat, lambda: {}, table))
                self.assertFalse(watchdog.pending_copy_exit(self.root, self.ident, bound,
                    self.env, self.graph, beat, lambda table=table: table, {}))

    def test_foreign_store_or_dead_controller_or_changed_lease_is_not_neutral(self):
        bound = watchdog.bound_from_lease(self.root, self.ident, self.env)
        beat = {"pid": 42}
        self.baseline.return_value = {"foreign": {}}
        self.assertFalse(watchdog.pending_copy_exit(self.root, self.ident, bound,
            self.env, self.graph, beat, lambda: {}, {}))
        self.baseline.return_value = {}
        with patch.object(watchdog, "observe_controller", side_effect=GuardExceeded("identity_lost")):
            self.assertFalse(watchdog.pending_copy_exit(self.root, self.ident, bound,
                self.env, self.graph, beat, lambda: {}, {}))
        self.release()
        with patch.object(watchdog, "observe_controller", return_value={"pid": 42}):
            self.assertFalse(watchdog.pending_copy_exit(self.root, self.ident, bound,
                self.env, self.graph, beat, lambda: {}, {}))

    def test_wall_limit_does_not_enter_pending_receipt_path(self):
        start = watchdog.bound_from_lease(self.root, self.ident, self.env)["durable_start"]
        with patch.object(watchdog, "pending_copy_exit") as pending, \
                patch.object(watchdog, "teardown_group_if_owned", return_value={
                    "action": "teardown", "cid": None, "process_group": 17, "teardown": self.proof}):
            with self.assertRaises(GuardExceeded) as cm:
                watchdog.check_once(self.root, self.ident, storage_conf=self.conf,
                                    graphroot=self.graph, snapshot=lambda: {},
                                    wall_clock=lambda: start + watchdog.DEFAULT_WALL_SECONDS)
            self.assertEqual(cm.exception.reason, "wall_limit")
            pending.assert_not_called()

    def test_unavailable_inspection_does_not_enter_pending_receipt_path(self):
        beat = {"pid": 42, "cid": None, "age_seconds": 0.1}
        with patch.object(watchdog, "read_heartbeat", return_value=beat), \
                patch.object(watchdog, "observe_controller", return_value={"pid": 42}), \
                patch.object(watchdog, "verify_bound", side_effect=GuardExceeded("inspection_unavailable")), \
                patch.object(watchdog, "pending_copy_exit") as pending, \
                patch.object(watchdog, "teardown_group_if_owned", return_value={
                    "action": "teardown", "cid": None, "process_group": 17, "teardown": self.proof}):
            with self.assertRaises(GuardExceeded) as cm:
                self.observe(lambda: {})
            self.assertEqual(cm.exception.reason, "inspection_unavailable")
            pending.assert_not_called()

    def race(self, *, raised="identity_lost"):
        """Bound at the first lease read; released before the ownership recheck."""
        beat = {"pid": 42, "cid": None, "age_seconds": 0.1}

        def verify(*_args, **_kwargs):
            # The helper group finished and its controller released the lease
            # just after check_once read it as bound_group.
            self.release()
            raise GuardExceeded(raised)

        stop, cleanup = unittest.mock.Mock(), unittest.mock.Mock()
        with patch.object(watchdog, "read_heartbeat", return_value=beat), \
                patch.object(watchdog, "observe_controller", return_value={"pid": 42}), \
                patch.object(watchdog, "verify_bound", side_effect=verify):
            try:
                return watchdog.check_once(
                    self.root, self.ident, storage_conf=self.conf, graphroot=self.graph,
                    snapshot=lambda: {}, stop=stop, group_cleanup=cleanup), stop, cleanup
            finally:
                stop.assert_not_called()
                cleanup.assert_not_called()

    def fail_closed_evidence(self):
        return [e for e in watchdog.read_evidence_for_lease(self.root, self.ident)
                if e.get("result") == "fail_closed"]

    def test_release_between_bound_read_and_recheck_is_neutral(self):
        event, _stop, _cleanup = self.race()
        self.assertEqual(event["result"], "released")
        self.assertEqual(event["reason"], "copy_lease_released_during_observation")
        self.assertEqual(event["action"], "release_raced")
        self.assertEqual(self.fail_closed_evidence(), [])
        self.assertEqual(watchdog.read_evidence(self.root)[-1], event)
        self.withdraw.assert_not_called()
        self.advertise.assert_not_called()

    def test_release_race_without_valid_proof_still_fails_closed(self):
        self.proof["pre_exited"] = False
        with self.assertRaises(GuardExceeded) as cm:
            self.race()
        self.assertEqual(cm.exception.reason, "identity_lost")
        self.assertEqual(cm.exception.watchdog_result["action"], "release_raced")
        [event] = self.fail_closed_evidence()
        self.assertEqual(event["action"], "release_raced")
        self.withdraw.assert_called_once()

    def test_release_race_for_other_failure_still_fails_closed(self):
        with self.assertRaises(GuardExceeded) as cm:
            self.race(raised="inspection_unavailable")
        self.assertEqual(cm.exception.reason, "inspection_unavailable")
        self.assertEqual(len(self.fail_closed_evidence()), 1)
