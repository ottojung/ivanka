"""A frontier must still name the journal when the lease that binds it lands.

``watchdog_frontier.cursor`` proves the journal under a shared flock and then
releases it. A caller that appends the lease afterwards is not serialized
against the offline quarantine (or any other repair) replacing the path in
that window, so it can durably bind a frontier that no later readback of the
path can validate. ``lease.append`` is the durable chokepoint: an event that
carries an acquisition frontier has to re-prove it against the journal at the
path while holding the flock every replacing writer needs, and fail closed
instead of binding a stale one.
"""
import fcntl
import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fail_closed_guard import lease, watchdog, watchdog_frontier
from fail_closed_guard.errors import GuardExceeded
from scripts import quarantine_torn_watchdog_lines as quarantine


def event(worker, at_utc):
    return {
        "schema": watchdog.SCHEMA, "action": "teardown", "at_utc": at_utc,
        "cid": None, "cid_source": None, "durable_start": at_utc - 10.0,
        "enforcement": "userspace_observed", "kernel_enforcement": False,
        "lease_state": "absent", "observations": {}, "process_group": None,
        "reason": "wall_limit", "result": "fail_closed",
        "rss_limit_bytes": 4000000000, "rss_upper_bound_bytes": 4294967296,
        "teardown": None, "teardown_error": None, "worker": worker,
    }


def canonical(row):
    return json.dumps(row, sort_keys=True, default=str)


class FrontierAppendRevalidationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.journal = watchdog.evidence_path(self.root)
        self.backup = self.root / "backup"
        self.suffix = event("fresh-worker", 1010.0)
        prefix = canonical(event("old-worker", 1000.0))
        cut = prefix.find('"enforcement"') + 5
        self.torn = (prefix[:cut] + canonical(self.suffix) + "\n").encode()

    def lease_event(self, frontier):
        return {"schema": lease.SCHEMA, "lease": "legacy", "owner": "legacy",
                "state": "active", "mode": "pilot", "cid": "a" * 64,
                "pid": None, "at_utc": 2000.0,
                "watchdog_acquisition_frontier": frontier}

    def repair(self):
        report = quarantine.quarantine(self.root, backup_dir=self.backup,
                                       apply=True)
        self.assertTrue(report["applied"])
        return report

    def test_quarantine_between_cursor_and_append_never_binds_v1(self):
        # A legacy v1 frontier proves only its exact raw prefix. Quarantine
        # cannot see a lease that is not durable yet, so it rewrites the
        # journal and the later append would strand that frontier forever.
        self.journal.write_bytes(self.torn)
        frontier = {"schema": watchdog_frontier.SCHEMA_V1,
                    "bytes": len(self.torn),
                    "sha256": hashlib.sha256(self.torn).hexdigest()}
        self.repair()
        with self.assertRaises(GuardExceeded):
            lease.append(self.root, self.lease_event(frontier))
        self.assertEqual(lease.events(self.root), [])

    def test_repair_between_cursor_and_append_never_binds(self):
        # Any replacement that is not the recorded logical form invalidates a
        # cursor, including a repair that never consults the quarantine rule.
        self.journal.write_bytes(canonical(event("old-worker", 1000.0)).encode()
                                 + b"\n")
        frontier = watchdog_frontier.cursor(self.root)
        fd = os.open(self.journal, os.O_RDWR)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            replacement = self.journal.with_name("replacement.tmp")
            replacement.write_bytes(
                canonical(event("other-worker", 2000.0)).encode() + b"\n")
            os.replace(replacement, self.journal)
        finally:
            os.close(fd)
        with self.assertRaises(GuardExceeded):
            lease.append(self.root, self.lease_event(frontier))
        self.assertEqual(lease.events(self.root), [])

    def test_valid_cursor_still_appends(self):
        self.journal.write_bytes(canonical(event("old-worker", 1000.0)).encode()
                                 + b"\n")
        frontier = watchdog_frontier.cursor(self.root)
        lease.append(self.root, self.lease_event(frontier))
        self.assertEqual(len(lease.events(self.root)), 1)
        self.assertEqual(watchdog.read_evidence_for_lease(self.root, "legacy"),
                         [event("old-worker", 1000.0)])

    def test_quarantine_between_cursor_and_append_keeps_v2(self):
        # The quarantine rewrite is exactly the recorded logical form, so a v2
        # frontier must keep working rather than fail closed on healthy bytes.
        self.journal.write_bytes(self.torn)
        frontier = watchdog_frontier.cursor(self.root)
        self.repair()
        lease.append(self.root, self.lease_event(frontier))
        self.assertEqual(watchdog.read_evidence_for_lease(self.root, "legacy"),
                         [self.suffix])

    def test_torn_tail_between_cursor_and_append_never_binds(self):
        # A crashed watchdog append leaves a partial final line after an
        # otherwise valid cursor. read_bound refuses any journal that does not
        # end at a line boundary, so binding the frontier would durably strand
        # the lease; the append must fail closed instead.
        clean = canonical(event("old-worker", 1000.0)).encode() + b"\n"
        self.journal.write_bytes(clean)
        frontier = watchdog_frontier.cursor(self.root)
        partial = canonical(event("crash-worker", 1010.0)).encode()[:-7]
        with self.journal.open("ab") as stream:
            stream.write(partial)
        with self.assertRaises(GuardExceeded) as raised:
            lease.append(self.root, self.lease_event(frontier))
        self.assertEqual(raised.exception.reason, "journal_unreadable")
        self.assertEqual(lease.events(self.root), [])

    def test_complete_tail_between_cursor_and_append_still_binds(self):
        # A complete later observation is ordinary post-frontier evidence;
        # only an unfinished final line makes the journal unreadable.
        clean = canonical(event("old-worker", 1000.0)).encode() + b"\n"
        self.journal.write_bytes(clean)
        frontier = watchdog_frontier.cursor(self.root)
        later = event("later-worker", 1010.0)
        with self.journal.open("ab") as stream:
            stream.write(canonical(later).encode() + b"\n")
        lease.append(self.root, self.lease_event(frontier))
        self.assertEqual(watchdog.read_evidence_for_lease(self.root, "legacy"),
                         [event("old-worker", 1000.0), later])

    def test_disappearing_journal_between_cursor_and_append_never_binds(self):
        # The bound bytes are gone from the path, so the frontier can never be
        # read back; do not record it as durable authority.
        self.journal.write_bytes(canonical(event("old-worker", 1000.0)).encode()
                                 + b"\n")
        frontier = watchdog_frontier.cursor(self.root)
        self.journal.unlink()
        with self.assertRaises(GuardExceeded):
            lease.append(self.root, self.lease_event(frontier))
        self.assertEqual(lease.events(self.root), [])

    def test_binding_retries_are_bounded_on_an_unstable_path(self):
        # Every retry sees a different inode at the path; the snapshot reader
        # gives up with journal_replaced instead of spinning forever.
        self.journal.write_bytes(canonical(event("old-worker", 1000.0)).encode()
                                 + b"\n")
        frontier = watchdog_frontier.cursor(self.root)
        with patch.object(watchdog_frontier, "_path_identity",
                          return_value=(0, 0)):
            with self.assertRaises(GuardExceeded) as raised:
                lease.append(self.root, self.lease_event(frontier))
        self.assertEqual(raised.exception.reason, "journal_replaced")
        self.assertEqual(lease.events(self.root), [])


if __name__ == "__main__":
    unittest.main()
