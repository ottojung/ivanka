"""The strict evidence reader must not return a superseded journal inode.

Quarantine publishes a new inode with ``os.replace`` under the old inode's
exclusive flock. A reader that opened the old inode before waiting acquires
the shared lock after the replacement and would otherwise return the stale
snapshot: a fail-closed teardown appended to the current journal could be
missed and a failed arm could keep a finished receipt. Every evidence reader
therefore revalidates the locked inode against the path, retrying on the
current one.
"""
import fcntl
import json
import os
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from fail_closed_guard import watchdog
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


class ReadEvidenceReplaceInterleaveTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.journal = watchdog.evidence_path(self.root)
        self.journal.write_text(canonical(event("old-worker", 1000.0)) + "\n")

    def test_reader_waiting_across_replace_reads_the_current_inode(self):
        held = os.open(self.journal, os.O_RDWR)
        real_flock = fcntl.flock
        real_flock(held, fcntl.LOCK_EX)
        attempting = threading.Event()
        results, failures = [], []

        def signaling_flock(fd, operation):
            attempting.set()
            return real_flock(fd, operation)

        def run_reader():
            try:
                results.append(watchdog.read_evidence(self.root))
            except BaseException as exc:  # noqa: BLE001
                failures.append(exc)

        reader = threading.Thread(target=run_reader)
        try:
            with patch.object(watchdog.fcntl, "flock", signaling_flock):
                reader.start()
                self.assertTrue(attempting.wait(10),
                                "read_evidence did not try the journal lock")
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
        self.assertEqual([row["worker"] for row in results[0]], ["newer-worker"])

    def test_absent_journal_stays_empty(self):
        self.journal.unlink()
        self.assertEqual(watchdog.read_evidence(self.root), [])

    def test_fifo_journal_refuses_without_blocking(self):
        self.journal.unlink()
        os.mkfifo(self.journal)
        with self.assertRaises(GuardExceeded):
            watchdog.read_evidence(self.root)

    def test_non_utf8_journal_bytes_are_one_guard_refusal(self):
        """The journal is UTF-8; foreign bytes are damage, not a decoder crash."""
        self.journal.write_bytes(
            b'{"schema": "ivanka.watchdog-evidence.v1", "note": "\xff"}\n')
        with self.assertRaises(GuardExceeded) as raised:
            watchdog.read_evidence(self.root)
        self.assertEqual(raised.exception.reason, "journal_unreadable")

    def test_utf8_journal_text_is_decoded_exactly(self):
        """Explicit UTF-8 must not reject a valid non-ASCII record."""
        row = event("worker-\u00e9", 1000.0)
        self.journal.write_bytes(
            (json.dumps(row, sort_keys=True, ensure_ascii=False) + "\n").encode())
        self.assertEqual(watchdog.read_evidence(self.root), [row])


if __name__ == "__main__":
    unittest.main()
