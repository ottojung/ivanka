"""Canonical regressions for safe owner-bound terminal STOP recovery.

No live host mutation: every case runs in a private temporary PX root.
"""
import fcntl
import hashlib
import json
import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from assembler_bench import px_attempt_retention, px_supervisor, px_terminal_recovery
from fail_closed_guard import lease, terminal, watchdog
from fail_closed_guard.errors import GuardExceeded

OWNER = "agent-terminal-owner"
CID = "a" * 64


class TerminalRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="guard-terminal-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.stop = self.root / "STOP"
        self.stop.write_text(OWNER + "\n")
        self.record = terminal.arm(self.root, OWNER, slot="p1-0454")
        self.nonce = self.record["nonce"]

    def audits(self):
        return [event for event in lease.events(self.root)
                if event.get("event") == terminal.AUDIT_EVENT]

    def finish(self, outcome="failure", reason="precreated_output"):
        terminal.terminal(self.root, self.nonce, outcome, reason=reason)

    def test_arm_binds_exact_owner_and_one_current_record(self):
        self.assertEqual(self.stop.read_text().strip(), OWNER)
        paths = [p for p in (self.root / "state" / "terminal").glob("*.json")
                 if p.name != "current.json"]
        self.assertEqual(len(paths), 1)
        self.assertEqual(json.loads(paths[0].read_bytes())["nonce"], self.nonce)
        self.assertEqual(terminal.current(self.root)["nonce"], self.nonce)
        self.assertEqual(self.record["stop_sha256"], hashlib.sha256(
            self.stop.read_bytes()).hexdigest())
        self.assertEqual(stat.S_IMODE(paths[0].stat().st_mode), 0o600)
        self.assertEqual(len(terminal.records(self.root)), 1)

    def test_outcome_completes_same_record_only_once(self):
        self.finish()
        self.finish()  # identical replay is idempotent
        self.assertEqual(len(terminal.records(self.root)), 1)
        self.assertEqual(terminal.read(self.root, self.nonce)["outcome"],
                         "failure")
        with self.assertRaises(GuardExceeded):
            terminal.terminal(self.root, self.nonce, "success")

    def test_foreign_owner_stop_fails_closed(self):
        self.stop.write_text("someone-else\n")
        self.finish()
        with self.assertRaises(GuardExceeded) as caught:
            terminal.consume(self.root, self.nonce)
        self.assertEqual(caught.exception.reason, "stop_owner_unauthorized")
        self.assertTrue(self.stop.is_file())
        self.assertEqual(self.audits(), [])

    def test_active_lease_defers_and_preserves_stop(self):
        lease.acquire(self.root, "live", "pilot", cid=CID, owner=OWNER)
        self.finish()
        with self.assertRaises(GuardExceeded) as caught:
            terminal.consume(self.root, self.nonce)
        self.assertEqual(caught.exception.reason, "lease_active")
        self.assertTrue(self.stop.is_file())
        self.assertEqual(self.audits(), [])

    def test_busy_lock_defers(self):
        self.finish()
        lock = self.root / ".global-worker.lock"
        with lock.open("a+") as held:
            fcntl.flock(held.fileno(), fcntl.LOCK_EX)
            with self.assertRaises(GuardExceeded) as caught:
                terminal.consume(self.root, self.nonce)
            fcntl.flock(held.fileno(), fcntl.LOCK_UN)
        self.assertEqual(caught.exception.reason, "reservation_lock_busy")
        self.assertTrue(self.stop.is_file())

    def test_stale_record_cannot_retire_newer_same_owner_reservation(self):
        self.finish()
        newer = terminal.arm(self.root, OWNER, slot="p1-retry1")
        terminal.terminal(self.root, newer["nonce"], "failure",
                          reason="helper_copy")
        self.assertEqual(terminal.current(self.root)["nonce"], newer["nonce"])
        with self.assertRaises(GuardExceeded) as caught:
            terminal.consume(self.root, self.nonce)
        self.assertEqual(caught.exception.reason, "record_superseded")
        self.assertTrue(self.stop.is_file())
        terminal.consume(self.root, newer["nonce"])
        self.assertFalse(self.stop.exists())

    def test_recovery_writes_private_backup_and_one_audit(self):
        self.finish()
        audit = terminal.consume(self.root, self.nonce)
        self.assertEqual(audit["status"], "recovered")
        self.assertEqual(audit["event"], terminal.AUDIT_EVENT)
        backup = terminal._dir(self.root) / ("STOP." + self.nonce + ".bak")
        self.assertEqual(backup.read_bytes(), (OWNER + "\n").encode())
        self.assertEqual(stat.S_IMODE(backup.stat().st_mode), 0o600)
        self.assertFalse(self.stop.exists())
        self.assertEqual(len(self.audits()), 1)

    def test_retention_accepts_terminal_audit_without_changing_ownership(self):
        lease.acquire(self.root, "prior", "pilot", cid=CID, owner=OWNER)
        lease.release(self.root, "prior", owner=OWNER, cid=CID)
        self.finish()
        terminal.consume(self.root, self.nonce)
        lease.acquire(self.root, "next", "pilot", cid=CID, owner=OWNER)
        records = px_attempt_retention._leases(self.root)
        self.assertEqual(set(records), {"prior", "next"})
        self.assertIsNone(px_attempt_retention._latest_active(records["prior"]))
        self.assertEqual(px_attempt_retention._latest_active(records["next"])["cid"], CID)

    def test_retention_refuses_malformed_terminal_audit(self):
        self.finish()
        terminal.consume(self.root, self.nonce)
        audit = self.audits()[0]
        for changes in ({"nonce": "bad"}, {"stop_sha256": "bad"},
                        {"backup": "/foreign/path"}, {"outcome": "unknown"},
                        {"reason": None}, {"state": "released"},
                        {"extra": True}):
            with self.subTest(changes=changes):
                path = self.root / ".worker-lease.jsonl"
                path.write_text(json.dumps(dict(audit, **changes)) + "\n")
                with self.assertRaisesRegex(ValueError, "unknown worker lease schema"):
                    px_attempt_retention._leases(self.root)

    def test_restart_after_backup_before_audit_resumes(self):
        self.finish()
        backup = terminal._dir(self.root) / ("STOP." + self.nonce + ".bak")
        fd = os.open(backup, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as stream:
            stream.write(self.stop.read_bytes())
        self.assertEqual(terminal.consume(self.root, self.nonce)["event"],
                         terminal.AUDIT_EVENT)
        self.assertFalse(self.stop.exists())
        self.assertEqual(len(self.audits()), 1)

    def test_restart_after_audit_before_unlink_resumes(self):
        self.finish()
        backup = terminal._dir(self.root) / ("STOP." + self.nonce + ".bak")
        fd = os.open(backup, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as stream:
            stream.write(self.stop.read_bytes())
        lease.append(self.root, {"schema": lease.SCHEMA,
                                 "event": terminal.AUDIT_EVENT,
                                 "owner": OWNER, "nonce": self.nonce,
                                 "stop_sha256": self.record["stop_sha256"]})
        self.assertEqual(terminal.consume(self.root, self.nonce)["status"],
                         "resumed")
        self.assertFalse(self.stop.exists())
        self.assertEqual(len(self.audits()), 1)

    def test_replay_after_retirement_is_noop(self):
        self.finish()
        terminal.consume(self.root, self.nonce)
        self.assertEqual(terminal.consume(self.root, self.nonce)["status"],
                         "absent")
        self.assertEqual(len(self.audits()), 1)

    def test_consume_all_defers_blocked_then_recovers(self):
        lease.acquire(self.root, "live", "pilot", cid=CID, owner=OWNER)
        self.finish()
        self.assertEqual(terminal.consume_all(self.root), [
            {"slot": "p1-0454", "status": "deferred", "reason": "lease_active"}])
        lease.release(self.root, "live", owner=OWNER, cid=CID)
        self.assertEqual(terminal.consume_all(self.root)[0]["status"],
                         "recovered")
        self.assertFalse(self.stop.exists())

    def test_stale_history_cannot_block_current_recovery(self):
        """consume_all uses only the current pointer; old garbage is inert."""
        self.finish()
        terminal_dir = self.root / "state" / "terminal"
        # Malformed historical record that would abort an all-records scan.
        (terminal_dir / "00000000000000000000000000000000.json").write_bytes(
            b"not json")
        # A structurally invalid old record.
        (terminal_dir / "ffffffffffffffffffffffffffffffff.json").write_text(
            json.dumps({"schema": terminal.SCHEMA, "nonce": "bad"}))
        # STOP present: only the current pointer matters; recovery succeeds.
        result = terminal.consume_all(self.root)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["status"], "recovered")
        self.assertFalse(self.stop.exists())
        # STOP absent: return immediately, even with stale garbage present.
        self.stop.unlink(missing_ok=True)
        self.assertEqual(terminal.consume_all(self.root), [])

    def test_legacy_same_owner_recreate_cannot_be_unlinked_by_old_audit(self):
        """ABA: identical bytes on a recreated STOP must not replay old audit."""
        self.finish()
        self.assertEqual(terminal.consume(self.root, self.nonce)["status"],
                         "recovered")
        self.assertFalse(self.stop.exists())
        # Legacy same-owner STOP recreated later with identical bytes.
        self.stop.write_text(OWNER + "\n")
        before = self.stop.read_bytes()
        result = terminal.consume_all(self.root)
        self.assertEqual(result, [{"slot": "p1-0454", "status": "deferred",
                                   "reason": "stop_instance_mismatch"}])
        self.assertTrue(self.stop.exists())
        self.assertEqual(self.stop.read_bytes(), before)

    def test_watchdog_recovers_stale_exact_pilot_on_next_idle_tick(self):
        lease.acquire(self.root, "interrupted", "pilot", cid=CID, owner=OWNER)
        (self.root / ".global-worker.lock").touch()
        conf = self.root / "storage.conf"
        conf.write_text("[storage]\ngraphroot = \"/test/store\"\n")
        beat = watchdog.heartbeat.path(self.root, "interrupted")
        beat.write_text(json.dumps({
            "schema": watchdog.heartbeat.SCHEMA, "lease": "interrupted",
            "pid": 100, "fingerprint": [1, 2], "at_monotonic": 1, "cid": CID}))
        proof = {"cid": CID, "container_removed": False,
                 "fresh_absence_check": True, "method": "exact_cid_inspect",
                 "absence_proof": {"observed_absent": True}}
        with patch.object(watchdog, "verify_namespace", return_value="/test/store"), \
                patch.object(lease, "_command", return_value=""), \
                patch.object(watchdog.heartbeat, "advertise") as ready:
            watchdog.supervise(self.root, storage_conf=conf, graphroot="/test/store",
                               ticks=2, sleep=lambda _: None, monotonic=lambda: 100,
                               stop=lambda cid: proof if cid == CID else None)
        event = lease.latest(lease.events(self.root))["interrupted"]
        self.assertEqual(event["state"], "reconciled")
        self.assertEqual(event["owner"], OWNER)
        self.assertEqual(event["cid"], CID)
        self.assertEqual(event["reason"], "proven_absent")
        self.assertEqual(json.loads(watchdog.heartbeat.alive_path(self.root).read_bytes())
                         ["schema"], watchdog.heartbeat.WITHDRAWN_SCHEMA)
        self.assertEqual(self.stop.read_text().strip(), OWNER)
        self.assertEqual(ready.call_count, 1)

    def test_watchdog_stale_recovery_refuses_unproven_boundaries(self):
        lease.acquire(self.root, "interrupted", "pilot", cid=CID, owner=OWNER)
        conf = self.root / "storage.conf"
        conf.write_text("[storage]\ngraphroot = \"/test/store\"\n")
        lock_path = self.root / ".global-worker.lock"
        lock_path.touch()
        with patch.object(watchdog, "verify_namespace", return_value="/test/store"), \
                patch.object(lease, "_command", return_value=CID) as listed:
            watchdog._reconcile_stale_pilots(
                self.root, {"interrupted": CID}, storage_conf=conf,
                graphroot="/test/store", env={})
            self.assertEqual(listed.call_count, 1)
            with lock_path.open("a+") as held:
                fcntl.flock(held, fcntl.LOCK_EX)
                watchdog._reconcile_stale_pilots(
                    self.root, {"interrupted": CID}, storage_conf=conf,
                    graphroot="/test/store", env={})
            self.assertEqual(listed.call_count, 1)
            watchdog._reconcile_stale_pilots(
                self.root, {"interrupted": "b" * 64}, storage_conf=conf,
                graphroot="/test/store", env={})
            self.assertEqual(listed.call_count, 1)
        with patch.object(watchdog, "verify_namespace",
                          side_effect=GuardExceeded("store_namespace_mismatch")), \
                patch.object(lease, "_command") as listed:
            watchdog._reconcile_stale_pilots(
                self.root, {"interrupted": CID}, storage_conf=conf,
                graphroot="/test/store", env={})
            listed.assert_not_called()
        stale = GuardExceeded("heartbeat_stale")
        stale.watchdog_result = {"cid": CID}
        with patch.object(watchdog, "check_once", side_effect=stale), \
                patch.object(watchdog, "_reconcile_stale_pilots") as recover:
            watchdog.supervise(self.root, storage_conf=conf, graphroot="/test/store",
                               ticks=1, sleep=lambda _: None)
            recover.assert_not_called()
        lease.acquire(self.root, "build", "build", owner=OWNER)
        with patch.object(watchdog, "verify_namespace") as verify:
            watchdog._reconcile_stale_pilots(
                self.root, {"interrupted": CID}, storage_conf=conf,
                graphroot="/test/store", env={})
            verify.assert_not_called()
        self.assertEqual(lease.latest(lease.events(self.root))["interrupted"]["state"],
                         "active")
        self.assertEqual(self.stop.read_text().strip(), OWNER)

    def test_supervisor_reuses_the_one_shared_consumer(self):
        with tempfile.TemporaryDirectory(prefix="px-terminal-hook-") as tmp:
            root = Path(tmp)
            baseline = root / "baseline.json"
            baseline.write_text(json.dumps({}))
            source = type("Source", (), {"case": lambda self, c, a: None})()
            supervisor = px_supervisor.BackgroundSupervisor(
                root / "registry.json", baseline, source, root,
                runner=lambda *a, **k: None)

            def one_arm(plan_, pending):
                yield {"cohort": "synthetic", "tool_id": "minia",
                       "alias": "PX-A", "input_sha256": "c" * 64}

            with patch.object(px_supervisor.sched, "build_plan",
                              return_value={"tools": ["minia"], "pending": []}), \
                    patch.object(px_supervisor.sched, "resume", return_value=[]), \
                    patch.object(px_supervisor, "balanced_pending", one_arm), \
                    patch.object(px_supervisor, "verify_handoff",
                                 return_value=True), \
                    patch.object(px_supervisor.BackgroundSupervisor, "_run_arm",
                                 return_value="success"), \
                    patch.object(px_terminal_recovery, "consume_records") as hook:
                supervisor.start(armed=True)
            self.assertEqual(hook.call_count, 2)


if __name__ == "__main__":
    unittest.main()
