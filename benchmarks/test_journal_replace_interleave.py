"""Append and quarantine serialize on the journal inode's flock, but
``os.replace`` publishes a different inode. A waiter that acquires the old
inode's lock must revalidate the path before writing: otherwise an append is
fsynced into the unlinked file and silently lost, and a stale quarantine
overwrites newer evidence. These tests drive that exact interleave with real
locks, a real quarantine and no shared journal.
"""
import fcntl
import json
import os
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from fail_closed_guard import journal_append, watchdog
from scripts import quarantine_torn_watchdog_lines as quarantine


def canonical(row):
    return json.dumps(row, sort_keys=True, default=str)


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


class ReplaceInterleaveTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.journal = watchdog.evidence_path(self.root)

    def seed_torn_line(self):
        prefix = canonical(event("old-worker", 1000.0))
        suffix = canonical(event("fresh-worker", 1010.0))
        torn = prefix[:prefix.find('"enforcement"') + 5] + suffix
        self.journal.write_text(canonical(event("first", 900.0)) + "\n"
                                + torn + "\n")
        return suffix

    def test_append_waiting_across_quarantine_replace_is_preserved(self):
        self.seed_torn_line()
        late = canonical(event("late-worker", 2000.0))
        opened, replaced = threading.Event(), threading.Event()
        real_flock = journal_append.fcntl.flock
        real_replace = os.replace

        def blocking_flock(fd, operation):
            opened.set()
            self.assertTrue(replaced.wait(10), "quarantine did not replace")
            return real_flock(fd, operation)

        def recording_replace(source, target):
            result = real_replace(source, target)
            replaced.set()
            return result

        failures, reports = [], []

        def run_append():
            try:
                journal_append.append(self.journal, (late + "\n").encode())
            except BaseException as exc:  # noqa: BLE001
                failures.append(exc)

        def run_quarantine():
            try:
                reports.append(quarantine.quarantine(
                    self.root, backup_dir=self.root / "backup", apply=True))
            except BaseException as exc:  # noqa: BLE001
                failures.append(exc)

        with patch.object(journal_append, "fcntl",
                          SimpleNamespace(flock=blocking_flock,
                                          LOCK_EX=fcntl.LOCK_EX)), \
                patch.object(os, "replace", recording_replace):
            appender = threading.Thread(target=run_append)
            appender.start()
            self.assertTrue(opened.wait(10), "appender did not open the journal")
            repairer = threading.Thread(target=run_quarantine)
            repairer.start()
            self.assertTrue(replaced.wait(10), "quarantine did not replace")
            repairer.join(30)
            appender.join(30)

        self.assertFalse(repairer.is_alive())
        self.assertFalse(appender.is_alive())
        self.assertEqual(failures, [])
        self.assertTrue(reports and reports[0]["applied"])
        # The line was written exactly once to the inode now at the path.
        self.assertEqual(self.journal.read_text().splitlines().count(late), 1)

    def test_stale_quarantine_fails_closed_instead_of_overwriting_newer_inode(self):
        self.seed_torn_line()
        newer = canonical(event("newer-worker", 3000.0))
        held = os.open(self.journal, os.O_RDWR)
        real_flock = fcntl.flock
        real_flock(held, fcntl.LOCK_EX)
        attempting = threading.Event()
        failures, reports = [], []

        def signaling_flock(fd, operation):
            attempting.set()
            return real_flock(fd, operation)

        def run_quarantine():
            try:
                reports.append(quarantine.quarantine(
                    self.root, backup_dir=self.root / "backup", apply=True))
            except BaseException as exc:  # noqa: BLE001
                failures.append(exc)

        waiting = None
        try:
            with patch.object(fcntl, "flock", signaling_flock):
                waiting = threading.Thread(target=run_quarantine)
                waiting.start()
                self.assertTrue(attempting.wait(10),
                                "quarantine did not try the lock")
                # A second replace wins while the first quarantine waits.
                replacement = self.journal.with_name("replacement.tmp")
                replacement.write_text(newer + "\n")
                os.replace(replacement, self.journal)
        finally:
            real_flock(held, fcntl.LOCK_UN)
            os.close(held)
        waiting.join(30)

        self.assertFalse(waiting.is_alive())
        self.assertEqual(len(failures), 1)
        self.assertIsInstance(failures[0], RuntimeError)
        self.assertEqual(reports, [])
        self.assertEqual(self.journal.read_text(), newer + "\n")


if __name__ == "__main__":
    unittest.main()
