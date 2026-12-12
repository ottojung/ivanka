"""A quarantine replacement around the lease append must not strand a lease.

The offline quarantine tool may replace the watchdog journal around the
binding append (or later, while the lease is still being read back). The
binding append holds the journal's shared flock, so quarantine waits for the
lease to be durable; a replacement that happens afterwards still rewrites the
journal into its logical form. A frontier recorded over the pre-quarantine
bytes then no longer matches the raw journal at the path, and readback must
validate the logical prefix instead of failing closed forever while the
journal is healthy.

These tests drive the real quarantine transformation (real flock, real
``os.replace``) at both interleaves and require the recorded frontier to keep
validating against the journal's logical form. They also require that a new
torn line after the replacement still fails closed: the tolerance is exactly
the quarantine transformation, not arbitrary journal drift.
"""
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from fail_closed_guard import lease, watchdog
from fail_closed_guard.errors import GuardExceeded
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


class QuarantineAppendInterleaveTests(unittest.TestCase):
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

    def test_quarantine_around_the_binding_append_keeps_readback(self):
        real_append = lease.append
        workers, failures = [], []

        def repair():
            try:
                self.repair()
            except BaseException as exc:  # noqa: BLE001
                failures.append(exc)

        def append_during_repair(root, row):
            # Quarantine runs concurrently with the binding append. It needs
            # the journal's exclusive flock, so it waits until the frontier
            # is durable and then replaces the journal.
            worker = threading.Thread(target=repair)
            worker.start()
            workers.append(worker)
            return real_append(root, row)

        with patch.object(lease, "append", append_during_repair):
            lease.acquire(self.root, "new", "pilot", cid="a" * 64)
        for worker in workers:
            worker.join(30)
            self.assertFalse(worker.is_alive())
        self.assertEqual(failures, [])
        rows = watchdog.read_evidence_for_lease(self.root, "new")
        self.assertEqual(rows, [self.suffix])

    def test_quarantine_after_append_keeps_readback(self):
        lease.acquire(self.root, "new", "pilot", cid="a" * 64)
        self.repair()
        rows = watchdog.read_evidence_for_lease(self.root, "new")
        self.assertEqual(rows, [self.suffix])

    def test_unrepaired_journal_still_reads_the_quarantined_marker(self):
        lease.acquire(self.root, "new", "pilot", cid="a" * 64)
        rows = watchdog.read_evidence_for_lease(self.root, "new")
        self.assertEqual(len(rows), 2)
        self.assertTrue(rows[0]["quarantined"])
        self.assertIsNone(rows[0]["worker"])
        self.assertEqual(rows[1], self.suffix)

    def test_normalized_matches_the_applied_quarantine(self):
        from fail_closed_guard import evidence_quarantine
        self.repair()
        after = self.journal.read_bytes()
        self.assertEqual(evidence_quarantine.normalized(self.torn), after)
        self.assertEqual(evidence_quarantine.normalized(after), after)

    def test_crlf_journal_reads_across_quarantine(self):
        # The journal itself is CRLF when the frontier is recorded; the tool
        # rewrites it LF-only, and the recorded logical prefix must still
        # validate. (A clean CRLF journal is never rewritten by the tool, so
        # its readback relies on the raw prefix only - see the next test.)
        self.journal.write_bytes(self.torn.replace(b"\n", b"\r\n"))
        lease.acquire(self.root, "crlf", "pilot", cid="b" * 64)
        self.repair()
        rows = watchdog.read_evidence_for_lease(self.root, "crlf")
        self.assertEqual(rows, [self.suffix])

    def test_clean_crlf_journal_validates_by_raw_prefix(self):
        # No torn line: the tool refuses to touch the journal, so a clean
        # CRLF frontier must validate through its exact raw bytes.
        clean = (canonical(self.suffix) + "\r\n").encode()
        self.journal.write_bytes(clean)
        lease.acquire(self.root, "clean", "pilot", cid="c" * 64)
        report = quarantine.quarantine(self.root, backup_dir=self.backup,
                                       apply=True)
        self.assertFalse(report["applied"])
        self.assertEqual(self.journal.read_bytes(), clean)
        rows = watchdog.read_evidence_for_lease(self.root, "clean")
        self.assertEqual(rows, [self.suffix])

    def test_new_torn_line_after_repair_still_fails_closed(self):
        lease.acquire(self.root, "new", "pilot", cid="a" * 64)
        self.repair()
        with self.journal.open("ab") as stream:
            stream.write(self.torn)
        with self.assertRaises(GuardExceeded):
            watchdog.read_evidence_for_lease(self.root, "new")


if __name__ == "__main__":
    unittest.main()
