"""COPY build races seen on the slow drive inside the storage runner.

1. The lease is acquired before the controller's first heartbeat; nothing is
   spawned in between, so a watchdog tick in that gap observes, it does not
   fail closed, until the bind grace runs out.
2. The helper exits before its controller reaps it; a leader that is a
   stat-proven zombie of the bound group has ended, like an absent one.
"""
import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fail_closed_guard import lease, watchdog
from fail_closed_guard.errors import GuardExceeded


class CopyStartupRaces(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name)
        self.conf = self.root / "storage.conf"
        self.conf.write_text("fixture")
        self.env = {"CONTAINERS_STORAGE_CONF": str(self.conf)}
        self.ident, self.base, self.graph = "copy-exact", "a" * 64, "/fixture/store"
        lease.acquire(self.root, self.ident, "copy_overlay", owner=self.ident)
        patches = [patch.object(watchdog, "pin_env", return_value=self.env),
                   patch.object(watchdog, "verify_namespace", return_value=True),
                   patch.object(watchdog.heartbeat, "withdraw"),
                   patch.object(watchdog.heartbeat, "advertise"),
                   patch.object(watchdog.orphans, "capture_baseline", return_value={})]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)

    def bind(self):
        lease.bind_group(self.root, self.ident, 17, 17, [11, 22], owner=self.ident,
                         plan_sha256="b" * 64, graphroot=self.graph, helper=True,
                         base_image=self.base, base_layers=["c" * 64],
                         storage_conf_sha256=hashlib.sha256(self.conf.read_bytes()).hexdigest())

    def observe(self, **kw):
        kw.setdefault("snapshot", lambda: {})
        return watchdog.check_once(self.root, self.ident, storage_conf=self.conf,
                                   graphroot=self.graph, **kw)

    def test_copy_controller_writes_its_heartbeat_before_spawning(self):
        # The pending-heartbeat observation relies on this order in run().
        import inspect
        from fail_closed_guard import copy_overlay
        src = inspect.getsource(copy_overlay.run)
        self.assertLess(src.index("emitter.before_spawn()"), src.index("handle = maker("))
        self.assertLess(src.index("handle = maker("), src.index("lease.bind_group("))
        self.assertLess(src.index("lease.bind_group("), src.index('(permission or os.write)(write_fd, b"G")'))

    def test_missing_first_heartbeat_before_bind_is_observed(self):
        event = self.observe()
        self.assertEqual((event["result"], event["reason"]), ("observing", "copy_heartbeat_pending"))
        self.assertEqual(event["lease_state"], "pending_group")

    def test_pending_heartbeat_observation_grants_no_readiness(self):
        self.observe()
        watchdog.heartbeat.advertise.assert_not_called()
        self.assertEqual(watchdog.read_evidence(self.root)[-1]["result"], "observing")

    def test_zombie_leader_through_check_once_is_observing_but_unknown_fails(self):
        self.bind()
        zombie = {17: {"pid": 17, "pgid": 17, "starttime": 11, "pid_ns": 22, "state": "Z",
                       "rss": None, "structural_unavailable": False}}
        unknown = {99: {"pid": 99, "pgid": None, "starttime": None, "pid_ns": None,
                        "structural_unavailable": True}}
        beat = {"pid": 42, "cid": None, "age_seconds": 0.1}
        common = [patch.object(watchdog, "read_heartbeat", return_value=beat),
                  patch.object(watchdog, "observe_controller", return_value={"pid": 42}),
                  patch.object(watchdog, "verify_bound",
                               side_effect=GuardExceeded("measurement_unavailable"))]
        for p in common:
            p.start()
            self.addCleanup(p.stop)
        event = self.observe(snapshot=lambda: zombie)
        self.assertEqual(event["reason"], "copy_group_exit_pending_receipt")
        with patch.object(watchdog, "teardown_group_if_owned", return_value={
                "action": "teardown", "cid": None, "process_group": 17, "teardown": None}):
            with self.assertRaises(GuardExceeded) as cm:
                self.observe(snapshot=lambda: {**zombie, **unknown})
        self.assertEqual(cm.exception.reason, "measurement_unavailable")

    def test_missing_heartbeat_after_the_grace_still_fails_closed(self):
        start = watchdog.bound_from_lease(self.root, self.ident, self.env)["durable_start"]
        with self.assertRaises(GuardExceeded) as cm:
            self.observe(wall_clock=lambda: start + watchdog.DEFAULT_STARTUP_BIND_GRACE + 1)
        self.assertEqual(cm.exception.reason, "heartbeat_missing")

    def test_missing_heartbeat_once_bound_still_fails_closed(self):
        self.bind()
        with patch.object(watchdog, "teardown_group_if_owned", return_value={
                "action": "teardown", "cid": None, "process_group": 17, "teardown": None}):
            with self.assertRaises(GuardExceeded) as cm:
                self.observe()
        self.assertEqual(cm.exception.reason, "heartbeat_missing")

    def test_zombie_leader_counts_as_exited(self):
        self.bind()
        bound = watchdog.bound_from_lease(self.root, self.ident, self.env)
        zombie = {17: {"pid": 17, "pgid": 17, "starttime": 11, "pid_ns": 22, "state": "Z",
                       "rss": None, "structural_unavailable": False}}
        outside = {1: {"pid": 1, "pgid": 1, "starttime": 3, "pid_ns": None,
                       "structural_unavailable": True}}
        table = {**zombie, **outside}
        with patch.object(watchdog, "observe_controller", return_value={"pid": 42}):
            self.assertTrue(watchdog.pending_copy_exit(self.root, self.ident, bound, self.env,
                            self.graph, {"pid": 42}, lambda: table, table))
        unknown = {99: {"pid": 99, "pgid": None, "starttime": None, "pid_ns": None,
                        "structural_unavailable": True}}
        for bad in ({17: dict(zombie[17], state="R")}, {17: dict(zombie[17], rss=4096)},
                    {**zombie, **unknown},
                    {17: dict(zombie[17], starttime=99)},
                    {**zombie, 18: {"pid": 18, "pgid": 17, "starttime": 5, "pid_ns": 22,
                                    "state": "S", "rss": 100, "structural_unavailable": False}}):
            with self.subTest(bad=bad), patch.object(watchdog, "observe_controller",
                                                     return_value={"pid": 42}):
                self.assertFalse(watchdog.pending_copy_exit(self.root, self.ident, bound, self.env,
                                 self.graph, {"pid": 42}, lambda bad=bad: bad, bad))


if __name__ == "__main__":
    unittest.main()
