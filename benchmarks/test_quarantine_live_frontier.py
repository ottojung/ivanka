"""An offline quarantine rewrite must not strand a live acquisition frontier.

The quarantine tool replaces the watchdog evidence journal with its rewritten
form. A v2 acquisition frontier records the logical digest of that exact
rewrite, so it stays valid. A v1 frontier records only its raw prefix and can
never be revalidated once the rewrite changes bytes before it. The tool holds
the journal's exclusive flock while it decides, and every acquisition keeps
the shared flock from the frontier snapshot through the binding lease append,
so no lease can be mid-acquisition: checking the durable lease journal under
that lock is exact, not a race.
"""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from fail_closed_guard import lease, watchdog, watchdog_frontier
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


def legacy_lease(frontier, ident="legacy"):
    return {"schema": lease.SCHEMA, "lease": ident, "owner": ident,
            "state": "active", "mode": "pilot", "cid": "a" * 64,
            "cidfile": None, "pid": None, "fingerprint": None,
            "at_utc": 2000.0, "watchdog_acquisition_frontier": frontier}


class LiveFrontierQuarantineTests(unittest.TestCase):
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
        self.clean = (canonical(event("old-worker", 1000.0)) + "\n").encode()
        self.journal.write_bytes(self.clean + self.torn)

    def write_lease(self, frontier):
        lease.path(self.root).write_text(
            canonical(legacy_lease(frontier)) + "\n")

    def apply(self):
        return quarantine.quarantine(self.root, backup_dir=self.backup,
                                     apply=True)

    def test_v1_frontier_spanning_the_rewrite_blocks_apply(self):
        raw = self.journal.read_bytes()
        self.write_lease({"schema": watchdog_frontier.SCHEMA_V1,
                          "bytes": len(raw),
                          "sha256": hashlib.sha256(raw).hexdigest()})
        # Precondition: the bound frontier resolves against the journal now.
        watchdog.read_evidence_for_lease(self.root, "legacy")
        with self.assertRaises(RuntimeError):
            self.apply()
        self.assertEqual(self.journal.read_bytes(), raw)
        watchdog.read_evidence_for_lease(self.root, "legacy")

    def test_v1_frontier_before_the_rewrite_still_applies(self):
        self.write_lease({"schema": watchdog_frontier.SCHEMA_V1,
                          "bytes": len(self.clean),
                          "sha256": hashlib.sha256(self.clean).hexdigest()})
        report = self.apply()
        self.assertTrue(report["applied"])
        watchdog.read_evidence_for_lease(self.root, "legacy")

    def test_v2_frontier_still_applies(self):
        lease.acquire(self.root, "current", "pilot", cid="b" * 64)
        report = self.apply()
        self.assertTrue(report["applied"])
        rows = watchdog.read_evidence_for_lease(self.root, "current")
        self.assertEqual(rows[-1], self.suffix)

    def test_unreadable_lease_journal_blocks_apply(self):
        lease.path(self.root).write_bytes(b'{"schema": "wrong"}\n')
        raw = self.journal.read_bytes()
        with self.assertRaises(RuntimeError):
            self.apply()
        self.assertEqual(self.journal.read_bytes(), raw)
        lease.path(self.root).write_bytes(
            b'{"schema": "ivanka.worker-lease.v1"')
        with self.assertRaisesRegex(RuntimeError, "journal_unreadable"):
            self.apply()
        self.assertEqual(self.journal.read_bytes(), raw)

    def test_absent_lease_journal_still_applies(self):
        report = self.apply()
        self.assertTrue(report["applied"])


if __name__ == "__main__":
    unittest.main()
