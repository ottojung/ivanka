"""Binding a frontier must stay under the lock quarantine needs.

The acquisition cursor and the lease append are separate journal writes.
Quarantine takes the watchdog journal inode's exclusive flock before it
publishes a replacement with ``os.replace``. If the cursor released its
shared lock before the lease append, quarantine could replace the journal in
that window and the lease would durably record a frontier of superseded
bytes. These tests drive the real quarantine (real flock, real
``os.replace``) against a real acquisition and require the replacement to
wait until the frontier is durable.
"""
import fcntl
import json
import os
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from fail_closed_guard import lease, watchdog
from scripts import quarantine_torn_watchdog_lines as quarantine


def event(worker, at_utc, action="teardown"):
    return {
        "schema": watchdog.SCHEMA, "action": action, "at_utc": at_utc,
        "cid": None, "cid_source": None, "durable_start": at_utc - 10.0,
        "enforcement": "userspace_observed", "kernel_enforcement": False,
        "lease_state": "absent", "observations": {}, "process_group": None,
        "reason": "wall_limit", "result": "fail_closed",
        "rss_limit_bytes": 4000000000, "rss_upper_bound_bytes": 4294967296,
        "teardown": None, "teardown_error": None, "worker": worker,
    }


def canonical(row):
    return json.dumps(row, sort_keys=True, default=str)


class FrontierBindingLockTests(unittest.TestCase):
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
        self.journal.write_bytes(self.torn)

    def repair(self):
        report = quarantine.quarantine(self.root, backup_dir=self.backup,
                                       apply=True)
        self.assertTrue(report["applied"])
        self.assertEqual(len(report["torn"]), 1)
        return report

    def test_quarantine_cannot_replace_between_cursor_and_append(self):
        real_append = lease.append
        state = {}
        workers = []

        def append_during_quarantine(root, row):
            finished = threading.Event()
            go = threading.Event()

            def repair():
                go.wait(10)
                self.repair()
                finished.set()

            worker = threading.Thread(target=repair)
            worker.start()
            workers.append((worker, finished))
            # Quarantine needs this inode's exclusive flock. The acquisition
            # must hold the shared lock until the frontier is durable, so this
            # nonblocking probe has to fail. It runs before ``go`` releases
            # the repair thread, so the probe's outcome is not a race.
            probe = os.open(self.journal, os.O_RDWR)
            try:
                fcntl.flock(probe, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                state["serialized"] = True
            else:
                state["serialized"] = False
                fcntl.flock(probe, fcntl.LOCK_UN)
            finally:
                os.close(probe)
                go.set()
            if not state["serialized"]:
                # Let the replacement finish so the frontier bound below is
                # genuinely stale; this is the exact failure being closed.
                self.assertTrue(finished.wait(10))
            return real_append(root, row)

        with patch.object(lease, "append", append_during_quarantine):
            lease.acquire(self.root, "new", "pilot", cid="a" * 64)
        for worker, finished in workers:
            worker.join(30)
            self.assertFalse(worker.is_alive())
            self.assertTrue(finished.is_set())
        self.assertTrue(
            state["serialized"],
            "quarantine replaced the journal before the frontier was bound")
        self.assertEqual(watchdog.read_evidence_for_lease(self.root, "new"),
                         [self.suffix])

    def test_lock_is_released_after_the_frontier_is_bound(self):
        # A held flock is kernel state of the open description, not a marker
        # file: once the binding append is durable the lock disappears and
        # quarantine can apply without any stale-lock cleanup.
        lease.acquire(self.root, "new", "pilot", cid="a" * 64)
        self.repair()
        self.assertEqual(watchdog.read_evidence_for_lease(self.root, "new"),
                         [self.suffix])


if __name__ == "__main__":
    unittest.main()
