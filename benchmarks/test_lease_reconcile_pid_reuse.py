"""PID reuse never overrides exact kernel identity in lease reconcile.

Real observed failure mode family (helper exit / lease fingerprint
mismatch): a build or COPY helper exits and its PID is later reused by an
unrelated process. Reconcile must decide on the exact immutable identity
(starttime, pid_ns, cmdline_sha), never on a bare PID:

- build lease: zero fingerprint matches means the bound launcher is gone,
  even when the bound PID number is present again with a different
  identity. The lease is proven absent (PID reuse is not resurrection).
- copy_overlay lease: the lease owns a process *group*; zero fingerprint
  matches with the bound PID number present and re-identified is
  ambiguous group state, so it stays fail-closed (identity_lost) and is
  never closed. Conservatism for groups must not pin an independently
  proven-absent build sibling: per-lease persistence still applies.
- pilot lease: absence is an exact CID match against `podman ps -a`, not
  an empty listing. A listing with other live containers but not ours is
  still proven absence.
"""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fail_closed_guard import lease
from fail_closed_guard.errors import OrphanLease

ABSENT_CID = "a" * 64
OTHER_CID_1 = "b" * 64
OTHER_CID_2 = "c" * 64

OLD_START = 1001
OLD_NS = 2002
OLD_CMD = "deadbeef"
REUSED_START = 9999


def _build_snapshot(reused_pid):
    """Snapshot where the bound PID number is alive but re-identified."""
    return {reused_pid: {"starttime": REUSED_START, "pid_ns": OLD_NS,
                         "cmdline_sha": "unrelated", "pgid": reused_pid}}


class PidReuseIdentityTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="lease-pid-reuse-")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.env = {}

    def test_build_fingerprint_wins_over_reused_pid(self):
        lease.acquire(self.root, "old-build", "build", owner="owner-a")
        lease.bind(self.root, "old-build", 5000,
                   [OLD_START, OLD_NS, OLD_CMD], owner="owner-a")
        lease.acquire(self.root, "ambiguous-pilot", "pilot",
                      owner="owner-b",
                      cidfile="/nonexistent/cidfile-for-test")
        result = lease.reconcile(
            self.root, self.env, command=lambda argv, env: "",
            snapshot=lambda: _build_snapshot(5000))
        blocked = {b["lease"]: b["reason"] for b in result["blocked"]}
        closed = {c["lease"]: c["reason"] for c in result["closed"]}
        self.assertEqual(blocked.get("ambiguous-pilot"),
                         "ambiguous_or_missing_cid")
        self.assertEqual(closed.get("old-build"), "proven_absent")
        latest = lease.latest(lease.events(self.root))
        self.assertEqual(latest["old-build"]["state"], "reconciled")
        self.assertEqual(latest["ambiguous-pilot"]["state"], "active")
        # Admission still fails closed on the ambiguous sibling (hermetic:
        # reconcile sees the reused-PID table, not this host's /proc).
        with patch.object(lease.proc, "snapshot",
                          return_value=_build_snapshot(5000)), \
                self.assertRaises(OrphanLease):
            lease.require_clear(self.root, self.env,
                                command=lambda argv, env: "")
        again = lease.reconcile(
            self.root, self.env, command=lambda argv, env: "",
            snapshot=lambda: _build_snapshot(5000))
        self.assertEqual(again["closed"], [])
        self.assertEqual(
            len([e for e in lease.events(self.root)
                 if e.get("lease") == "old-build"
                 and e.get("state") == "reconciled"]), 1)

    def test_copy_reused_pid_stays_blocked_without_pinning_sibling(self):
        lease.acquire(self.root, "copy-group", "copy_overlay",
                      owner="owner-a")
        lease.bind_group(self.root, "copy-group", 6000, 6000,
                         [OLD_START, OLD_NS, OLD_CMD], owner="owner-a")
        lease.acquire(self.root, "gone-build", "build", owner="owner-b")
        lease.bind(self.root, "gone-build", 7000,
                   [OLD_START, OLD_NS, OLD_CMD], owner="owner-b")
        table = _build_snapshot(6000)
        result = lease.reconcile(
            self.root, self.env, command=lambda argv, env: "",
            snapshot=lambda: dict(table))
        blocked = {b["lease"]: b["reason"] for b in result["blocked"]}
        closed = {c["lease"]: c["reason"] for c in result["closed"]}
        self.assertEqual(blocked.get("copy-group"), "identity_lost")
        self.assertEqual(closed.get("gone-build"), "proven_absent")
        latest = lease.latest(lease.events(self.root))
        self.assertEqual(latest["copy-group"]["state"], "active")
        self.assertEqual(latest["gone-build"]["state"], "reconciled")
        # NB: require_clear's own `snapshot` parameter feeds the watchdog
        # readiness check, not reconcile; control reconcile's process view
        # by patching proc.snapshot for this admission attempt.
        with patch.object(lease.proc, "snapshot",
                          return_value=dict(table)), \
                self.assertRaises(OrphanLease):
            lease.require_clear(self.root, self.env,
                                command=lambda argv, env: "")

    def test_pilot_absent_among_other_live_containers(self):
        lease.acquire(self.root, "gone-pilot", "pilot",
                      owner="owner-a", cid=ABSENT_CID)
        listing = OTHER_CID_1 + "\n" + OTHER_CID_2 + "\n"
        result = lease.reconcile(
            self.root, self.env,
            command=lambda argv, env: listing)
        closed = {c["lease"]: c["reason"] for c in result["closed"]}
        self.assertEqual(closed.get("gone-pilot"), "proven_absent")
        self.assertEqual(result["blocked"], [])
        latest = lease.latest(lease.events(self.root))
        self.assertEqual(latest["gone-pilot"]["state"], "reconciled")
        self.assertEqual(latest["gone-pilot"]["cid"], ABSENT_CID)


if __name__ == "__main__":
    unittest.main()
