"""A durable claim is an identity record; structural damage is one refusal.

Every claim consumer dereferences the recorded controller identity and the
lease owner: admission binds them against the live process table, recovery
and retirement prove them before archiving, and status reports them. JSON
that merely carries the right schema can still omit or mistype those fields,
and a raw KeyError/TypeError/ValueError would escape as an unclassified
crash instead of the documented ``parallel_claim_unreadable`` refusal. These
tests pin the shared parser so every consumer classifies the same damage the
same way.
"""
import json
import os
import tempfile
import unittest
from dataclasses import asdict
from pathlib import Path

from fail_closed_guard import heartbeat, resource_pool
from fail_closed_guard.errors import GuardExceeded
from fail_closed_guard.resource_budget import Budget, GIB, Request
from benchmarks.kernel_accounting.profile import ResourceProfile


class ParallelClaimShapeTests(unittest.TestCase):
    BUDGET = Budget(30, 30 * GIB, 5 * GIB, 3, 10, 4 * GIB)

    def setUp(self):
        self.root = self.fresh_pool()
        self.digest = resource_pool.read_budget(self.root)[1]
        self.request = Request("core:opaque", 1, ResourceProfile(10, 4 * GIB, False))
        self.ident = "p1-owner-" + "a" * 24

    def fresh_pool(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name).resolve()
        resource_pool.initialize(root, self.BUDGET)
        return root

    def claim(self, **overrides):
        row = {"schema": resource_pool.SCHEMA,
               "budget_sha256": self.digest,
               "request": asdict(self.request), "token": "b" * 32,
               "lease_id": self.ident, "lease_owner": "owner",
               "controller": heartbeat.identity(os.getpid())}
        row.update(overrides)
        return row

    def publish(self, root, row):
        resource_pool._create(resource_pool._path(root, self.request.key), row)

    def assertUnreadable(self, row):
        root = self.fresh_pool()
        digest = resource_pool.read_budget(root)[1]
        self.publish(root, row)
        with self.assertRaises(GuardExceeded) as raised:
            resource_pool.active_claims(root, digest)
        self.assertEqual(raised.exception.reason, "parallel_claim_unreadable")

    def test_valid_claim_is_a_live_peer(self):
        self.publish(self.root, self.claim())
        self.assertEqual(resource_pool.active_claims(self.root, self.digest),
                         [self.request])

    def test_damaged_controller_is_unreadable(self):
        pid = os.getpid()
        for value in (
                None, "controller", [],
                {"pid": pid},
                {"pid": "pid", "fingerprint": [1, 2], "cmdline_sha": "c" * 64},
                {"pid": True, "fingerprint": [1, 2], "cmdline_sha": "c" * 64},
                {"pid": 0, "fingerprint": [1, 2], "cmdline_sha": "c" * 64},
                {"pid": pid, "fingerprint": None, "cmdline_sha": "c" * 64},
                {"pid": pid, "fingerprint": [1], "cmdline_sha": "c" * 64},
                {"pid": pid, "fingerprint": ["1", 2], "cmdline_sha": "c" * 64},
                {"pid": pid, "fingerprint": [1, 2], "cmdline_sha": None},
                {"pid": pid, "fingerprint": [1, 2], "cmdline_sha": ""}):
            with self.subTest(controller=value):
                self.assertUnreadable(self.claim(controller=value))

    def test_damaged_lease_owner_is_unreadable(self):
        for value in (None, "", 5, {"owner": "owner"}):
            with self.subTest(lease_owner=value):
                self.assertUnreadable(self.claim(lease_owner=value))

    def test_admission_refuses_damaged_claim_with_guard_reason(self):
        row = self.claim()
        del row["controller"]
        self.publish(self.root, row)
        with self.assertRaises(GuardExceeded) as raised:
            with resource_pool.Slot(
                    self.root, self.request, self.ident, "owner",
                    readiness=lambda: {"ready": True, "identity_bound": True}):
                self.fail("admission accepted a claim without a controller")
        self.assertEqual(raised.exception.reason, "parallel_claim_unreadable")

    def raw_claim(self, raw):
        path = resource_pool._path(self.root, self.request.key)
        path.write_bytes(raw)

    def test_oversized_claim_is_refused_before_parsing(self):
        """A claim is a small canonical record; padding never makes it one."""
        row = json.dumps(self.claim(), sort_keys=True).encode()
        self.raw_claim(b" " * (1 << 20) + row)
        with self.assertRaises(GuardExceeded) as raised:
            resource_pool.active_claims(self.root, self.digest)
        self.assertEqual(raised.exception.reason, "parallel_claim_unreadable")

    def test_deeply_nested_claim_is_one_guard_refusal(self):
        """Decoder depth is damage, not a RecursionError escaping admission."""
        self.raw_claim(b"[" * 50000)
        with self.assertRaises(GuardExceeded) as raised:
            resource_pool.active_claims(self.root, self.digest)
        self.assertEqual(raised.exception.reason, "parallel_claim_unreadable")

    def test_non_regular_entry_is_refused_without_leaking_descriptors(self):
        """Refusal must close the descriptor; status retries cannot exhaust it."""
        resource_pool._path(self.root, self.request.key).mkdir()
        before = len(os.listdir("/proc/self/fd"))
        for _ in range(20):
            with self.assertRaises(GuardExceeded) as raised:
                resource_pool.active_claims(self.root, self.digest)
            self.assertEqual(raised.exception.reason,
                             "parallel_claim_unreadable")
        self.assertEqual(len(os.listdir("/proc/self/fd")), before)


if __name__ == "__main__":
    unittest.main()
