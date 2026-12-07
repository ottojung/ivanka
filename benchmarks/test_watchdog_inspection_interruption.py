"""A torn historical inspection remains failure evidence, never success."""
import hashlib
import tempfile
import unittest
from pathlib import Path

from fail_closed_guard import lease, watchdog, watchdog_frontier as f
from fail_closed_guard.errors import GuardExceeded


class InspectionInterruptionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.path = watchdog.evidence_path(self.root)
        self.cid = "b"*64
        self.active = {"schema": lease.SCHEMA, "lease": "old", "owner": "old",
                       "state": "active", "mode": "pilot", "cid": self.cid,
                       "pid": 42, "at_utc": 1.0}
        self.closed = {**self.active, "state": "reconciled",
                       "reason": "proven_absent", "at_utc": 20.0}
        self.partial = {"action": "teardown", "at_utc": 10.0, "cid": self.cid,
                        "cid_source": "journal", "durable_start": 1.0,
                        "enforcement": "userspace_observed", "kernel_enforcement": False,
                        "lease_state": "bound", "observations": {"binding_sample": {
                            "sample_after_inspect": False, "stage": "first_exact_cid_inspect"}}}
        self.follow = {"schema": watchdog.SCHEMA, "worker": "other",
                       "action": "teardown", "at_utc": 11.0, "cid": "c"*64,
                       "result": "fail_closed", "reason": "identity_lost"}

    def line(self):
        return f.canonical(self.partial)[:-2] + b', "heartbeat": {"ag' + f.canonical(self.follow)

    def write(self):
        lease.append(self.root, self.active)
        lease.append(self.root, self.closed)
        self.path.write_bytes(self.line()+b"\n")

    def test_fresh_frontier_preserves_both_observations(self):
        self.write()
        before = self.path.read_bytes()
        event = lease.acquire(self.root, "new", "pilot", cid="a"*64)
        self.assertEqual(event["watchdog_acquisition_frontier"]["sha256"],
                         hashlib.sha256(before).hexdigest())
        recovered, following = watchdog.read_evidence_for_lease(self.root, "new")
        self.assertEqual(recovered["worker"], "old")
        self.assertEqual(recovered["cid"], self.cid)
        self.assertEqual(recovered["result"], "fail_closed")
        self.assertEqual(recovered["reason"], "interrupted_evidence_write")
        self.assertEqual(recovered["raw_line_sha256"], hashlib.sha256(self.line()).hexdigest())
        self.assertEqual(following, self.follow)
        self.assertEqual(self.path.read_bytes(), before)
        # Merged strict readback quarantines the proven torn shape instead
        # of failing the whole journal: the fragment stays an explicit
        # fail-closed marker, the complete record is preserved, raw bytes
        # are untouched, and nothing is reported as a success.
        strict = watchdog.read_evidence_for_lease(self.root, "old")
        self.assertEqual(len(strict), 2)
        self.assertEqual(strict[0]["result"], "fail_closed")
        self.assertEqual(strict[0]["reason"], "interrupted_evidence_write")
        self.assertEqual(strict[0]["worker"], "old")
        self.assertTrue(strict[0]["recovered_from_partial_write"])
        self.assertEqual(strict[1], self.follow)
        self.assertFalse(any(row.get("result") not in ("fail_closed", "released")
                             for row in strict if row.get("worker") == "old"))
        self.assertEqual(self.path.read_bytes(), before)

    def test_active_unknown_and_ambiguous_owners_refused(self):
        for events in ([], [self.active], [self.active, self.closed,
                       {**self.active, "lease": "other", "owner": "other"}]):
            with self.subTest(events=len(events)), self.assertRaises(GuardExceeded):
                f.historical_inspection_interruption(self.line(), events)

    def test_wrong_owner_or_unproven_closure_refused(self):
        for closed in ({**self.closed, "owner": "other"},
                       {**self.closed, "reason": "unknown"},
                       {**self.closed, "at_utc": 9.0},
                       {**self.closed, "state": "released"}):
            with self.subTest(closed=closed), self.assertRaises(GuardExceeded):
                f.historical_inspection_interruption(self.line(), [self.active, closed])

    def test_wrong_prefix_and_following_refused(self):
        for old,new in ((b'first_exact_cid_inspect', b'other_stage'),
                        (b'"sample_after_inspect": false', b'"sample_after_inspect": 0'),
                        (b'"ag', b'"age'),
                        (b'1.0, "enforcement"', b'2.0, "enforcement"'),
                        (b'11.0, "cid"', b'9.0, "cid"'),
                        (b'ivanka.watchdog-evidence.v1', b'wrong-schema')):
            with self.subTest(old=old), self.assertRaises(GuardExceeded):
                self.assertIn(old,self.line())
                f.historical_inspection_interruption(
                    self.line().replace(old,new,1), [self.active,self.closed])
        with self.assertRaises(GuardExceeded):
            f.historical_inspection_interruption(self.line()[:-1], [self.active,self.closed])

    def test_damage_after_frontier_not_recovered(self):
        self.write()
        lease.acquire(self.root, "new", "pilot", cid="a"*64)
        with self.path.open("ab") as stream:
            stream.write(self.line()+b"\n")
        with self.assertRaises(GuardExceeded):
            watchdog.read_evidence_for_lease(self.root, "new")
