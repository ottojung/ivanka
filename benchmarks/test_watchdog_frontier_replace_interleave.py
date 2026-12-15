"""A frontier cursor serializes on the journal inode's flock, but quarantine
publishes a different inode with ``os.replace``. A cursor that opened the old
inode before waiting must revalidate the path after acquiring the lock:
otherwise a fresh lease binds a frontier of superseded bytes, and its own
watchdog readback fails closed forever. These tests drive that exact
interleave with real locks and a real replacement.
"""
import fcntl
import hashlib
import json
import os
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from fail_closed_guard import watchdog, watchdog_frontier
from fail_closed_guard.errors import GuardExceeded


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


class FrontierReplaceInterleaveTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.journal = watchdog.evidence_path(self.root)
        self.journal.write_text(canonical(event("old-worker", 1000.0)) + "\n")

    def test_cursor_waiting_across_replace_reads_the_current_inode(self):
        held = os.open(self.journal, os.O_RDWR)
        real_flock = fcntl.flock
        real_flock(held, fcntl.LOCK_EX)
        attempting = threading.Event()
        results, failures = [], []

        def signaling_flock(fd, operation):
            attempting.set()
            return real_flock(fd, operation)

        def run_cursor():
            try:
                results.append(watchdog_frontier.cursor(self.root))
            except BaseException as exc:  # noqa: BLE001
                failures.append(exc)

        reader = threading.Thread(target=run_cursor)
        try:
            with patch.object(watchdog_frontier.fcntl, "flock",
                              signaling_flock):
                reader.start()
                self.assertTrue(attempting.wait(10),
                                "cursor did not try the journal lock")
                newer = (canonical(event("newer-worker", 2000.0)) + "\n").encode()
                replacement = self.journal.with_name("replacement.tmp")
                replacement.write_bytes(newer)
                os.replace(replacement, self.journal)
        finally:
            real_flock(held, fcntl.LOCK_UN)
            os.close(held)
        reader.join(30)

        self.assertFalse(reader.is_alive())
        self.assertEqual(failures, [])
        self.assertEqual(len(results), 1)
        # A frontier of the superseded inode can never validate against the
        # journal now at the path.
        self.assertEqual(results[0]["bytes"], len(newer))
        self.assertEqual(results[0]["sha256"], hashlib.sha256(newer).hexdigest())

    def test_cursor_absent_journal_stays_empty(self):
        self.journal.unlink()
        empty = hashlib.sha256(b"").hexdigest()
        self.assertEqual(watchdog_frontier.cursor(self.root),
                         {"schema": watchdog_frontier.SCHEMA, "bytes": 0,
                          "sha256": empty, "normalized_bytes": 0,
                          "normalized_sha256": empty})

    def test_cursor_fifo_journal_refuses_without_blocking(self):
        self.journal.unlink()
        os.mkfifo(self.journal)
        with self.assertRaises(GuardExceeded):
            watchdog_frontier.cursor(self.root)

    def test_cursor_unstable_identity_fails_closed(self):
        with patch.object(watchdog_frontier, "_path_identity",
                          return_value=(0, 0)):
            with self.assertRaises(GuardExceeded) as raised:
                watchdog_frontier.cursor(self.root)
        self.assertEqual(raised.exception.reason, "journal_replaced")

    def test_cursor_symlinked_journal_refuses(self):
        target = self.root / "foreign-journal"
        target.write_text(canonical(event("foreign", 1.0)) + "\n")
        self.journal.unlink()
        self.journal.symlink_to(target)
        with self.assertRaises(GuardExceeded):
            watchdog_frontier.cursor(self.root)

    def test_cursor_refuses_encodings_the_evidence_reader_rejects(self):
        """The evidence journal is UTF-8, but json.loads(bytes) sniffs BOMs.

        A frontier bound over bytes that ``watchdog.read_evidence`` refuses
        would authorize a lease whose own evidence can never be read back.
        """
        text = canonical(event("foreign", 1000.0))
        for label, raw in {
                "utf-16": text.encode("utf-16") + b"\n",
                "utf-32": text.encode("utf-32") + b"\n",
                "utf-8-sig": text.encode("utf-8-sig") + b"\n",
        }.items():
            with self.subTest(label):
                self.journal.write_bytes(raw)
                with self.assertRaises(GuardExceeded) as reader:
                    watchdog.read_evidence(self.root)
                self.assertEqual(reader.exception.reason, "journal_unreadable")
                with self.assertRaises(GuardExceeded) as frontier:
                    watchdog_frontier.cursor(self.root)
                self.assertEqual(frontier.exception.reason, "journal_unreadable")


if __name__ == "__main__":
    unittest.main()
