"""Boundary sentinels block parallel admission in every representation.

A sentinel is a coordination signal, not a regular-file convention: a
replaced or dangling symlink must fail closed exactly like a live file.
Retirement and recovery paths already treat ``exists() or is_symlink()`` as
present; admission is the authoritative gate and must not be the exception.
"""
from pathlib import Path
import tempfile
import unittest

from fail_closed_guard import resource_pool
from fail_closed_guard.errors import GuardExceeded
from fail_closed_guard.resource_budget import Budget, Request, GIB

from benchmarks.kernel_accounting.profile import ResourceProfile


class BoundaryAdmissionTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        resource_pool.initialize(
            self.root, Budget(30, 30 * GIB, 5 * GIB, 2, 10, 4 * GIB))
        self.request = Request("opaque", 1,
                               ResourceProfile(10, 4 * GIB, False))

    def slot(self):
        return resource_pool.Slot(
            self.root, self.request, "lease-opaque", "owner-opaque",
            readiness=lambda: {"ready": True, "identity_bound": True})

    def assert_refused(self, reason):
        with self.assertRaises(GuardExceeded) as raised:
            with self.slot():
                self.fail("admission ignored the boundary sentinel")
        self.assertEqual(raised.exception.reason, reason)
        claims = self.root / "state" / "parallel-claims"
        self.assertEqual(list(claims.iterdir()), [])

    def test_regular_stop_still_refuses(self):
        (self.root / "STOP").write_text("owner\n")
        self.assert_refused("global_stop")

    def test_dangling_stop_symlink_refuses(self):
        (self.root / "STOP").symlink_to(self.root / "missing-stop-target")
        self.assert_refused("global_stop")

    def test_dangling_boundary_claim_symlink_refuses(self):
        (self.root / "P1_BOUNDARY_CLAIM").symlink_to(
            self.root / "missing-claim-target")
        self.assert_refused("global_stop")

    def test_symlinked_boundary_to_live_file_refuses(self):
        target = self.root / "foreign-sentinel"
        target.write_text("foreign\n")
        (self.root / "STOP").symlink_to(target)
        self.assert_refused("global_stop")

    def test_self_referential_boundary_symlink_refuses(self):
        (self.root / "STOP").symlink_to(self.root / "STOP")
        self.assert_refused("global_stop")

    def test_absent_boundaries_do_not_block_admission(self):
        with self.slot() as slot:
            self.assertIsNotNone(slot.record)
        claims = self.root / "state" / "parallel-claims"
        self.assertEqual(len(list(claims.iterdir())), 0)


if __name__ == "__main__":
    unittest.main()
