"""Proven-absent leases reconcile independently of unrelated blocked leases.

Real observed failure mode: an identity-verified absent resource (exact CID
absent from `podman ps -a`, or exact build fingerprint/PID gone) stayed
active indefinitely because an unrelated ambiguous lease blocked admission.
`reconcile` reported the absent lease as closed but refused to persist the
closure while any lease blocked, so every subsequent admission retried the
same proven work and never caught up automatically.

The fix persists each proven-absent closure independently while keeping
`require_clear` fail-closed whenever any lease blocks.
"""
import tempfile
import unittest
from pathlib import Path

from fail_closed_guard import lease
from fail_closed_guard.errors import OrphanLease

ABSENT_CID = "a" * 64
ALIVE_CID = "b" * 64


def _events_for(root, ident):
    return [e for e in lease.events(root) if e.get("lease") == ident]


class ProvenAbsenceIndependentTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="lease-proven-absent-")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.env = {}

    def test_absent_pilot_closes_despite_ambiguous_sibling(self):
        lease.acquire(self.root, "absent-pilot", "pilot",
                      owner="owner-a", cid=ABSENT_CID)
        # Ambiguous sibling: cidfile missing -> _cid_for returns None,
        # so this lease blocks with ambiguous_or_missing_cid.
        lease.acquire(self.root, "ambiguous-pilot", "pilot",
                      owner="owner-b",
                      cidfile="/nonexistent/cidfile-for-test")
        result = lease.reconcile(
            self.root, self.env,
            command=lambda argv, env: "")
        blocked = {b["lease"]: b["reason"] for b in result["blocked"]}
        closed = {c["lease"]: c["reason"] for c in result["closed"]}
        self.assertEqual(blocked.get("ambiguous-pilot"),
                         "ambiguous_or_missing_cid")
        self.assertEqual(closed.get("absent-pilot"), "proven_absent")
        # Persisted even though a sibling blocked.
        latest = lease.latest(lease.events(self.root))
        self.assertEqual(latest["absent-pilot"]["state"], "reconciled")
        self.assertEqual(latest["absent-pilot"]["reason"], "proven_absent")
        self.assertEqual(latest["ambiguous-pilot"]["state"], "active")
        # Admission still fails closed on the ambiguous sibling.
        with self.assertRaises(OrphanLease):
            lease.require_clear(self.root, self.env,
                                command=lambda argv, env: "")
        # Second pass does not duplicate the closure; only the ambiguous
        # lease still blocks.
        again = lease.reconcile(
            self.root, self.env,
            command=lambda argv, env: "")
        self.assertEqual([b["lease"] for b in again["blocked"]],
                         ["ambiguous-pilot"])
        self.assertEqual(again["closed"], [])
        self.assertEqual(
            len([e for e in _events_for(self.root, "absent-pilot")
                 if e.get("state") == "reconciled"]), 1)

    def test_absent_build_closes_despite_live_pilot_blocking(self):
        # Build with a bound PID that is gone from the snapshot.
        lease.acquire(self.root, "absent-build", "build", owner="owner-a")
        lease.bind(self.root, "absent-build", 999999, owner="owner-a")
        lease.acquire(self.root, "live-pilot", "pilot",
                      owner="owner-b", cid=ALIVE_CID)
        result = lease.reconcile(
            self.root, self.env,
            command=lambda argv, env: ALIVE_CID,
            snapshot=lambda: {})
        blocked = {b["lease"]: b["reason"] for b in result["blocked"]}
        closed = {c["lease"]: c["reason"] for c in result["closed"]}
        self.assertEqual(blocked.get("live-pilot"), "orphan_container_alive")
        self.assertEqual(closed.get("absent-build"), "proven_absent")
        latest = lease.latest(lease.events(self.root))
        self.assertEqual(latest["absent-build"]["state"], "reconciled")
        self.assertEqual(latest["live-pilot"]["state"], "active")
        with self.assertRaises(OrphanLease):
            lease.require_clear(
                self.root, self.env,
                command=lambda argv, env: ALIVE_CID,
                snapshot=lambda: {})

    def test_podman_outage_does_not_pin_absent_build(self):
        # `podman ps` failure blocks pilots with liveness_unknown, but an
        # independently proven-absent build (empty proc snapshot) must
        # still be durably reconciled.
        lease.acquire(self.root, "absent-build", "build", owner="owner-a")
        lease.bind(self.root, "absent-build", 999999, owner="owner-a")
        lease.acquire(self.root, "unknown-pilot", "pilot",
                      owner="owner-b", cid=ABSENT_CID)

        def failing_command(argv, env):
            raise RuntimeError("podman unavailable")

        result = lease.reconcile(
            self.root, self.env,
            command=failing_command, snapshot=lambda: {})
        blocked_reasons = {b.get("lease", "<global>"): b["reason"]
                           for b in result["blocked"]}
        closed = {c["lease"]: c["reason"] for c in result["closed"]}
        self.assertEqual(closed.get("absent-build"), "proven_absent")
        self.assertIn("liveness_unknown", set(blocked_reasons.values()))
        latest = lease.latest(lease.events(self.root))
        self.assertEqual(latest["absent-build"]["state"], "reconciled")
        self.assertEqual(latest["unknown-pilot"]["state"], "active")


if __name__ == "__main__":
    unittest.main()
