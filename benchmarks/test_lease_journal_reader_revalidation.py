"""The authoritative lease-journal reader must never return a superseded inode.

Writers serialize on the journal inode's flock, but a reader that opened the
old inode before an offline replacement can acquire the shared lock afterwards
and parse stale ownership rows: a lease that is actually active may look
closed, or a just-acquired arm may be invisible to ``require_clear``. The
reader must therefore revalidate the locked inode against the path and retry
on the current one, and it must refuse a non-regular inode without blocking.

These tests drive the exact interleaves with real flocks and a real
``os.replace``/FIFO replacement. No shared journal is touched.
"""
import fcntl
import json
import os
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from fail_closed_guard import lease
from fail_closed_guard.errors import GuardExceeded


def event(ident, state, at_utc):
    return {"schema": lease.SCHEMA, "lease": ident, "owner": ident,
            "state": state, "mode": "build", "cid": None, "cidfile": None,
            "pid": None, "fingerprint": None, "at_utc": at_utc}


def canonical(row):
    return json.dumps(row, sort_keys=True) + "\n"


class LeaseReaderRevalidationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.journal = lease.path(self.root)
        self.journal.write_text(canonical(event("old", "active", 1000.0)))

    def _reader_across(self, replace):
        """Block a reader on the old inode, run ``replace``, then release."""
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
                results.append(lease.events(self.root))
            except BaseException as exc:  # noqa: BLE001
                failures.append(exc)

        reader = threading.Thread(target=run_reader)
        try:
            with patch.object(lease.fcntl, "flock", signaling_flock):
                reader.start()
                self.assertTrue(attempting.wait(10),
                                "reader did not try the journal lock")
                replace()
        finally:
            real_flock(held, fcntl.LOCK_UN)
            os.close(held)
        reader.join(30)
        self.assertFalse(reader.is_alive(), "reader did not finish")
        return results, failures

    def test_reader_waiting_across_replace_reads_the_current_inode(self):
        newer = canonical(event("newer", "active", 2000.0)).encode()

        def replace():
            replacement = self.journal.with_name("replacement.tmp")
            replacement.write_bytes(newer)
            os.replace(replacement, self.journal)

        results, failures = self._reader_across(replace)
        self.assertEqual(failures, [])
        self.assertEqual([row["lease"] for row in results[0]], ["newer"])

    def test_reader_waiting_across_fifo_replacement_refuses_without_blocking(self):
        def replace():
            self.journal.unlink()
            os.mkfifo(self.journal)

        results, failures = self._reader_across(replace)
        self.assertEqual(results, [])
        self.assertEqual(len(failures), 1)
        self.assertIsInstance(failures[0], GuardExceeded)

    def test_symlinked_journal_is_refused(self):
        target = self.root / "foreign.jsonl"
        target.write_text(canonical(event("foreign", "active", 1.0)))
        self.journal.unlink()
        self.journal.symlink_to(target)
        with self.assertRaises(GuardExceeded):
            lease.events(self.root)

    def test_damaged_json_line_is_one_guard_refusal(self):
        """Torn or deeply nested JSON is journal damage, not a raw decoder."""
        for raw in (b'{"schema": "ivanka.worker-lease.v1"\n',
                    b"[" * 50000 + b"\n"):
            with self.subTest(prefix=raw[:24]):
                self.journal.write_bytes(raw)
                with self.assertRaises(GuardExceeded) as raised:
                    lease.events(self.root)
                self.assertEqual(raised.exception.reason, "journal_unreadable")

    def test_non_utf8_journal_bytes_are_one_guard_refusal(self):
        """The journal is UTF-8; foreign bytes are damage, not a decoder crash."""
        self.journal.write_bytes(
            b'{"schema": "ivanka.worker-lease.v1", "note": "\xff"}\n')
        with self.assertRaises(GuardExceeded) as raised:
            lease.events(self.root)
        self.assertEqual(raised.exception.reason, "journal_unreadable")

    def test_utf8_journal_text_is_decoded_exactly(self):
        """Explicit UTF-8 must not reject a valid non-ASCII record."""
        row = event("worker-\u00e9", "active", 1000.0)
        self.journal.write_bytes(
            (json.dumps(row, sort_keys=True, ensure_ascii=False) + "\n").encode())
        self.assertEqual(lease.events(self.root), [row])


if __name__ == "__main__":
    unittest.main()
