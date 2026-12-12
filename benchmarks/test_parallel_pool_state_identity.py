"""Admission state is the exact real directory under the pool root.

Every retirement, recovery and spawn-permit transaction already refuses a
symlinked ``state`` directory: it publishes archives and permits only under
the checked project-owned path. The authoritative Slot admission was the
exception. It followed a symlinked ``state`` to a foreign budget and claim
roster and created its claim there, so a relocated or planted link could
admit an arm against capacity the real pool never granted. These tests pin
initialize, budget read and Slot admission to the real directory identity.
"""
import json
import tempfile
import unittest
from pathlib import Path

from fail_closed_guard import resource_pool
from fail_closed_guard.errors import GuardExceeded
from fail_closed_guard.resource_budget import Budget, Request, GIB
from benchmarks.kernel_accounting.profile import ResourceProfile


class PoolStateIdentityTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()

    def budget(self):
        return Budget(30, 30 * GIB, 5 * GIB, 2, 10, 4 * GIB)

    def request(self):
        return Request("opaque", 1, ResourceProfile(10, 4 * GIB, False))

    def slot(self):
        return resource_pool.Slot(
            self.root, self.request(), "lease-opaque", "owner-opaque",
            readiness=lambda: {"ready": True, "identity_bound": True})

    def foreign_state(self, *, budget=True):
        foreign = self.root / "foreign-state"
        foreign.mkdir()
        if budget:
            (foreign / "parallel-budget.json").write_text(json.dumps({
                "schema": resource_pool.BUDGET_SCHEMA,
                "budget": {"logical_cpus": 30, "memory_bytes": 30 * GIB,
                           "overhead_bytes": 5 * GIB, "core_slots": 2,
                           "threads": 10, "arm_memory_bytes": 4 * GIB}}))
        (foreign / "parallel-claims").mkdir()
        return foreign

    def replace_state_with_link(self, target):
        (self.root / "state").rename(self.root / "state-real")
        (self.root / "state").symlink_to(target)

    def test_slot_admission_refuses_symlinked_state(self):
        resource_pool.initialize(self.root, self.budget())
        foreign = self.foreign_state()
        self.replace_state_with_link(foreign)
        with self.assertRaises(GuardExceeded):
            with self.slot():
                self.fail("admission followed a symlinked state directory")
        self.assertEqual(list((foreign / "parallel-claims").iterdir()), [])

    def test_slot_admission_refuses_link_to_the_real_state(self):
        # Content equality is not identity: the same bytes reached through a
        # link are still not the admitted project-owned directory.
        resource_pool.initialize(self.root, self.budget())
        real = self.root / "state-real"
        self.replace_state_with_link(real)
        with self.assertRaises(GuardExceeded):
            with self.slot():
                self.fail("admission followed a link to the real state")

    def test_initialize_refuses_symlinked_state(self):
        foreign = self.root / "foreign-empty"
        foreign.mkdir()
        (self.root / "state").symlink_to(foreign)
        with self.assertRaises(GuardExceeded):
            resource_pool.initialize(self.root, self.budget())
        self.assertEqual(list(foreign.iterdir()), [])

    def test_budget_read_refuses_symlinked_state(self):
        resource_pool.initialize(self.root, self.budget())
        foreign = self.foreign_state()
        self.replace_state_with_link(foreign)
        with self.assertRaises(GuardExceeded):
            resource_pool.read_budget(self.root)

    def test_state_file_instead_of_directory_refuses(self):
        (self.root / "state").write_text("not a directory\n")
        with self.assertRaises(GuardExceeded):
            resource_pool.initialize(self.root, self.budget())

    def test_real_state_directory_still_admits(self):
        # Negative control: the ordinary project-owned directory is unchanged.
        resource_pool.initialize(self.root, self.budget())
        with self.slot() as slot:
            self.assertIsNotNone(slot.record)
        claims = self.root / "state" / "parallel-claims"
        self.assertEqual(list(claims.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
