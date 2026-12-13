"""The read-only pool view must prove identity, not trust claim JSON."""
import contextlib
import io
import os
import tempfile
import unittest
from dataclasses import asdict
from pathlib import Path

from fail_closed_guard import heartbeat, lease, pool_status, resource_pool
from fail_closed_guard.errors import GuardExceeded
from fail_closed_guard.resource_budget import Budget, GIB, Request
from benchmarks.kernel_accounting.profile import ResourceProfile


class PoolStatusTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.budget = Budget(30, 30 * GIB, 5 * GIB, 3, 10, 4 * GIB)
        resource_pool.initialize(self.root, self.budget)
        self.digest = resource_pool.read_budget(self.root)[1]

    def request(self, key="core:opaque", priority=1):
        return Request(key, priority, ResourceProfile(10, 4 * GIB, priority == 3))

    def live_controller(self):
        return heartbeat.identity(os.getpid())

    def claim(self, key="core:opaque", *, priority=1, ident=None,
              controller=None):
        ident = ident or "p1-owner-" + ("a" * 24)
        row = {"schema": resource_pool.SCHEMA, "budget_sha256": self.digest,
               "request": asdict(self.request(key, priority)),
               "token": "b" * 32, "lease_id": ident, "lease_owner": "owner",
               "controller": controller or self.live_controller()}
        resource_pool._create(resource_pool._path(self.root, key), row)
        return ident

    def acquire(self, ident, *, owner="owner"):
        lease.acquire(self.root, ident, "pilot", owner=owner,
                      cidfile=str(self.root / "cidfiles" / (ident + ".cid")))

    def read(self):
        return pool_status.read(self.root)

    def test_empty_pool_is_ready_and_capacitous(self):
        report = self.read()
        self.assertTrue(report["admission_ready"], report["blocking"])
        self.assertEqual(report["claims"], [])
        self.assertEqual(report["capacity"]["core_free"], 3)
        self.assertEqual(report["capacity"]["background_free"], 3)

    def test_real_claim_without_lease_is_reported_live(self):
        with resource_pool.Slot(
                self.root, self.request(), "p1-owner-" + "a" * 24, "owner",
                readiness=lambda: {"ready": True, "identity_bound": True}):
            report = self.read()
        self.assertTrue(report["admission_ready"], report["blocking"])
        claim = report["claims"][0]
        self.assertEqual(claim["controller"], "live")
        self.assertEqual(claim["lease"], {"state": "absent", "proven": True})
        self.assertEqual(report["capacity"]["core_claimed"], 1)

    def test_dead_controller_is_never_free_capacity(self):
        self.claim(controller={"pid": 2 ** 22 + 7, "fingerprint": [1, 1],
                               "cmdline_sha": "c" * 64})
        report = self.read()
        self.assertFalse(report["admission_ready"])
        self.assertEqual(report["claims"][0]["controller"], "absent")
        self.assertIn("controller_absent:p1-owner-" + "a" * 24,
                      report["blocking"])

    def test_reused_controller_pid_is_not_the_original(self):
        controller = dict(self.live_controller(), fingerprint=[1, 1])
        self.claim(controller=controller)
        report = self.read()
        self.assertEqual(report["claims"][0]["controller"], "reused")
        self.assertFalse(report["admission_ready"])

    def test_active_lease_requires_owner_and_heartbeat(self):
        ident = self.claim()
        self.acquire(ident)
        report = self.read()
        self.assertFalse(report["admission_ready"])
        self.assertEqual(report["claims"][0]["lease"],
                         {"state": "active", "proven": False,
                          "reason": "heartbeat_missing"})
        heartbeat.emit(self.root, ident)
        report = self.read()
        self.assertTrue(report["admission_ready"], report["blocking"])
        self.assertEqual(report["claims"][0]["lease"]["state"], "active")

    def test_foreign_owner_lease_blocks_its_claim(self):
        ident = self.claim()
        self.acquire(ident, owner="someone-else")
        heartbeat.emit(self.root, ident)
        report = self.read()
        self.assertEqual(report["claims"][0]["lease"]["reason"],
                         "owner_or_mode")
        self.assertFalse(report["admission_ready"])

    def test_closed_lease_is_counted_but_not_blocking(self):
        ident = self.claim()
        self.acquire(ident)
        heartbeat.emit(self.root, ident)
        lease.release(self.root, ident, owner="owner",
                      proof={"method": "pre_spawn_abort", "reason": "test",
                             "stopped": True, "kernel_enforcement": False})
        report = self.read()
        self.assertTrue(report["admission_ready"], report["blocking"])
        self.assertEqual(report["claims"][0]["lease"]["state"], "released")
        self.assertEqual(report["capacity"]["core_claimed"], 1)

    def test_unclaimed_active_lease_blocks_admission(self):
        self.acquire("p1-owner-" + "d" * 24)
        report = self.read()
        self.assertEqual(report["unclaimed_active_leases"],
                         ["p1-owner-" + "d" * 24])
        self.assertFalse(report["admission_ready"])

    def test_duplicate_lease_and_damaged_claim_are_reported(self):
        self.claim(key="core:one", ident="p1-owner-" + "e" * 24)
        self.claim(key="core:two", ident="p1-owner-" + "e" * 24)
        (resource_pool._directory(self.root) / "garbage.json").write_text("{\n")
        report = self.read()
        self.assertFalse(report["admission_ready"])
        self.assertTrue(any(reason.startswith("duplicate_lease:")
                            for reason in report["blocking"]))
        self.assertTrue(any(reason.startswith("claim:garbage.json:")
                            for reason in report["blocking"]))
        self.assertEqual(report["capacity"]["core_claimed"], 2)

    def test_overcommitted_claims_are_not_reported_as_within_budget(self):
        for index in range(4):
            self.claim(key="core:%d" % index,
                       ident="p1-owner-" + ("%d" % index) * 24)
        report = self.read()
        self.assertFalse(report["capacity"]["within_budget"])
        self.assertEqual(report["capacity"]["core_free"], 0)
        self.assertIn("active_claims_exceed_budget", report["blocking"])

    def test_dangling_boundary_link_still_blocks(self):
        (self.root / "STOP").symlink_to(self.root / "missing")
        report = self.read()
        self.assertTrue(report["boundary"]["STOP"])
        self.assertFalse(report["admission_ready"])

    def test_inspection_never_mutates_the_pool(self):
        ident = self.claim()

        def tree():
            return {str(path.relative_to(self.root)): (
                path.stat().st_size, path.stat().st_mtime_ns)
                for path in sorted(self.root.rglob("*"))}

        before = tree()
        self.read()
        self.assertEqual(tree(), before)
        self.assertEqual(lease.latest(lease.events(self.root)), {})
        self.assertNotIn(ident, lease.latest(lease.events(self.root)))

    def test_cli_exit_status_reflects_readiness(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(pool_status.main(["--root", str(self.root)]), 0)
        self.claim(controller={"pid": 2 ** 22 + 9, "fingerprint": [1, 1],
                               "cmdline_sha": "c" * 64})
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(pool_status.main(["--root", str(self.root)]), 1)

    def test_damaged_lease_journal_still_reports_claims(self):
        self.claim()
        (self.root / ".worker-lease.jsonl").write_text("{not json\n")
        report = self.read()
        self.assertFalse(report["admission_ready"])
        self.assertEqual(len(report["claims"]), 1)
        self.assertEqual(report["claims"][0]["controller"], "live")
        self.assertEqual(report["claims"][0]["lease"]["state"], "unreadable")
        self.assertIn("journal_unreadable", report["blocking"])

    def test_damaged_budget_is_reported_not_raised(self):
        (self.root / "state" / "parallel-budget.json").write_text("{\n")
        report = self.read()
        self.assertIsNone(report["budget"])
        self.assertFalse(report["admission_ready"])
        self.assertIn("parallel_budget_unreadable", report["blocking"])

    def test_full_core_capacity_is_reported_unavailable(self):
        for index in range(3):
            self.claim(key="core:%d" % index,
                       ident="p1-owner-" + ("%d" % index) * 24)
        report = self.read()
        self.assertTrue(report["admission_ready"])
        self.assertFalse(report["capacity"]["core_available"])
        self.assertTrue(report["capacity"]["background_available"])

    def test_malformed_claim_is_a_guard_refusal(self):
        (resource_pool._directory(self.root) / "garbage.json").write_text("{\n")
        with self.assertRaises(GuardExceeded) as raised:
            with resource_pool.Slot(
                    self.root, self.request(), "p1-owner-" + "f" * 24, "owner",
                    readiness=lambda: {"ready": True, "identity_bound": True}):
                self.fail("admission accepted a roster with a damaged claim")
        self.assertEqual(raised.exception.reason, "parallel_claim_unreadable")

    def test_non_dict_budget_is_reported_not_raised(self):
        (self.root / "state" / "parallel-budget.json").write_text("[1, 2]\n")
        report = self.read()
        self.assertIsNone(report["budget"])
        self.assertIn("parallel_budget_unreadable", report["blocking"])

    def test_unreadable_claim_roster_is_reported_not_raised(self):
        directory = resource_pool._directory(self.root)
        directory.chmod(0o000)
        self.addCleanup(directory.chmod, 0o700)
        report = self.read()
        self.assertIsNone(report["capacity"])
        self.assertIn("parallel_claim_unreadable", report["blocking"])
        self.assertFalse(report["admission_ready"])


if __name__ == "__main__":
    unittest.main()
