"""Prior corruption cannot be dropped, nor confused with a fresh lease."""
import os
import tempfile
import unittest
from pathlib import Path

from fail_closed_guard import lease, watchdog, watchdog_frontier as f
from fail_closed_guard.errors import GuardExceeded


class FrontierTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.path = watchdog.evidence_path(self.root)
        self.partial = {"action": "none", "at_utc": 10.0, "cid": None,
                        "cid_source": None, "durable_start": None,
                        "enforcement": "userspace_observed", "kernel_enforcement": False,
                        "lease_state": "absent", "observations": {}, "process_group": None,
                        "reason": "inspection_unavailable", "result": "fail_closed"}
        self.follow = {"action": "teardown", "at_utc": 11.0, "cid": "b"*64,
                       "schema": watchdog.SCHEMA, "worker": "old", "result": "fail_closed"}
        self.torn = f.canonical(self.partial)[:-1] + b', "' + f.canonical(self.follow) + b"\n"
        self.path.write_bytes(self.torn)

    def acquire(self, ident="new"):
        return lease.acquire(self.root, ident, "pilot", cid="a"*64)

    def test_fresh_cursor_preserves_prior_failed_records(self):
        event = self.acquire()
        self.assertEqual(event["watchdog_acquisition_frontier"]["bytes"], len(self.torn))
        rows = watchdog.read_evidence_for_lease(self.root, "new")
        self.assertEqual(rows[0]["result"], "fail_closed")
        self.assertIsNone(rows[0]["worker"])
        self.assertTrue(rows[0]["unattributed"])
        self.assertEqual(rows[1], self.follow)
        self.assertEqual(self.path.read_bytes(), self.torn)
        # The strict legacy readback quarantines the same proven torn shape
        # instead of failing the whole journal: the fragment stays an
        # explicit unattributed failure, the complete record is preserved,
        # raw bytes are untouched, and nothing is reported as a success.
        strict = watchdog.read_evidence(self.root)
        self.assertEqual(len(strict), 2)
        self.assertEqual(strict[0]["result"], "fail_closed")
        self.assertIsNone(strict[0]["worker"])
        self.assertTrue(strict[0]["recovered_from_partial_write"])
        self.assertEqual(strict[1], self.follow)
        self.assertFalse(any(row.get("result") not in ("fail_closed", "released")
                             and not row.get("recovered_from_partial_write")
                             for row in strict if row.get("worker") == "new"))
        self.assertEqual(self.path.read_bytes(), self.torn)

    def test_new_exact_failure_not_hidden(self):
        self.acquire()
        failure = dict(self.follow, worker="new", cid="a"*64)
        watchdog.append_evidence(self.root, failure)
        self.assertEqual(watchdog.read_evidence_for_lease(self.root, "new")[-1], failure)

    def test_new_damage_rejected(self):
        self.acquire()
        with self.path.open("ab") as stream:
            stream.write(self.torn)
        with self.assertRaises(GuardExceeded):
            watchdog.read_evidence_for_lease(self.root, "new")

    def test_prefix_drift_rejected(self):
        self.acquire()
        self.path.write_bytes(self.torn.replace(b"10.0", b"10.1"))
        with self.assertRaises(GuardExceeded):
            watchdog.read_evidence_for_lease(self.root, "new")

    def test_legacy_and_reused_identity_not_exempt(self):
        lease.append(self.root, {"schema": lease.SCHEMA, "lease": "old",
                                "owner": "old", "state": "active", "mode": "pilot",
                                "cid": "b"*64, "pid": None, "at_utc": 1.0})
        # No clean bill of health for the legacy identity: every row bound
        # to "old" is an explicit failure, and the torn fragment stays
        # unattributed instead of being attributed to "old" as a success.
        rows = watchdog.read_evidence_for_lease(self.root, "old")
        self.assertTrue(rows)
        for row in rows:
            if row.get("worker") == "old":
                self.assertEqual(row.get("result"), "fail_closed")
            if row.get("recovered_from_partial_write"):
                self.assertIsNone(row.get("worker"))
        self.assertEqual(self.path.read_bytes(), self.torn)
        self.acquire("old")
        rows = watchdog.read_evidence_for_lease(self.root, "old")
        self.assertTrue(rows)
        for row in rows:
            if row.get("worker") == "old":
                self.assertEqual(row.get("result"), "fail_closed")
            if row.get("recovered_from_partial_write"):
                self.assertIsNone(row.get("worker"))
        self.assertEqual(self.path.read_bytes(), self.torn)

    def test_existing_observation_for_new_identity_rejected(self):
        self.follow["worker"] = "new"
        self.path.write_bytes(f.canonical(self.partial)[:-1] + b', "' +
                              f.canonical(self.follow) + b"\n")
        self.acquire()
        with self.assertRaises(GuardExceeded):
            watchdog.read_evidence_for_lease(self.root, "new")

    def test_unrecognized_damage_rejected(self):
        self.path.write_bytes(b"unrecognized corrupt line\n")
        with self.assertRaises(GuardExceeded):
            self.acquire()
        self.assertEqual(lease.events(self.root), [])

    def test_future_partial_failure_blocks_acquisition(self):
        import time
        self.partial["at_utc"] = time.time() + 3600
        self.follow["at_utc"] = self.partial["at_utc"] + 1
        self.path.write_bytes(f.canonical(self.partial)[:-1] + b', "' +
                              f.canonical(self.follow) + b"\n")
        with self.assertRaises(GuardExceeded):
            self.acquire()
        self.assertEqual(lease.events(self.root), [])

    def test_partial_last_line_blocks_cursor(self):
        self.path.write_bytes(b'{"unfinished":')
        with self.assertRaises(GuardExceeded):
            self.acquire()

    def _legacy_frontier(self):
        import hashlib
        raw = self.path.read_bytes()
        frontier = {"schema": f.SCHEMA_V1, "bytes": len(raw),
                    "sha256": hashlib.sha256(raw).hexdigest()}
        lease.append(self.root, {"schema": lease.SCHEMA, "lease": "legacy",
                                 "owner": "legacy", "state": "active",
                                 "mode": "pilot", "cid": "a"*64, "pid": None,
                                 "at_utc": 100.0,
                                 "watchdog_acquisition_frontier": frontier})
        return frontier

    def test_v1_frontier_still_validates_the_raw_prefix(self):
        self.assertEqual(self._legacy_frontier()["schema"], f.SCHEMA_V1)
        rows = watchdog.read_evidence_for_lease(self.root, "legacy")
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[1], self.follow)

    def test_v1_frontier_cannot_bind_a_replaced_journal(self):
        self._legacy_frontier()
        # A v1 frontier has no logical digest: any replacement that changes
        # bytes before it makes the journal unreadable for that lease.
        replacement = self.path.with_name("replacement.tmp")
        replacement.write_bytes(f.canonical(dict(self.follow, worker="old")) + b"\n")
        os.replace(replacement, self.path)
        with self.assertRaises(GuardExceeded):
            watchdog.read_evidence_for_lease(self.root, "legacy")

    def test_v1_frontier_blocks_a_replacement_that_would_strand_it(self):
        self._legacy_frontier()
        from scripts import quarantine_torn_watchdog_lines as quarantine
        # The rewrite would drop the torn prefix before the v1 frontier, so
        # the tool refuses instead of stranding a live acquisition.
        with self.assertRaises(RuntimeError):
            quarantine.quarantine(self.root, backup_dir=self.root / "backup",
                                  apply=True)
        self.assertEqual(self.path.read_bytes(), self.torn)
        watchdog.read_evidence_for_lease(self.root, "legacy")
