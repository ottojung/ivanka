"""The durable budget is a validated record, not trusted JSON.

Admission reads ``state/parallel-budget.json`` before it decides capacity,
and the same record is read by recovery, retirement, the PX supervisor and
the read-only pool status. A file that still parses as JSON can omit the
budget object, carry an unknown field or hold an impossible value; a
truncated file does not parse at all. On the authoritative admission path
those shapes escaped as raw JSONDecodeError/KeyError/TypeError/ValueError
instead of the documented guard refusal, so every caller had to classify
the same damage separately. The advisory status path already reports them
as ``parallel_budget_unreadable``; admission must reach the same verdict.
"""
import json
import tempfile
import unittest
from dataclasses import asdict
from pathlib import Path

from fail_closed_guard import resource_pool
from fail_closed_guard.errors import GuardExceeded
from fail_closed_guard.resource_budget import Budget, GIB, Request
from benchmarks.kernel_accounting.profile import ResourceProfile


class ParallelBudgetShapeTests(unittest.TestCase):
    BUDGET = Budget(30, 30 * GIB, 5 * GIB, 2, 10, 4 * GIB)

    def fresh_pool(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name).resolve()
        resource_pool.initialize(root, self.BUDGET)
        return root

    def budget_document(self):
        return {"schema": resource_pool.BUDGET_SCHEMA,
                "budget": asdict(self.BUDGET)}

    def write_budget(self, root, document):
        path = resource_pool.budget_path(root)
        path.write_bytes(json.dumps(document).encode())

    def request(self):
        return Request("core:opaque", 1, ResourceProfile(10, 4 * GIB, False))

    def test_damaged_budget_documents_are_one_guard_refusal(self):
        valid = asdict(self.BUDGET)
        damaged = {
            "truncated json": b'{"schema": "ivanka.benchmark.parallel-budget.v1",\n',
            "json list": [1, 2],
            "missing budget": {"schema": resource_pool.BUDGET_SCHEMA},
            "budget is not an object": {"schema": resource_pool.BUDGET_SCHEMA,
                                        "budget": [valid]},
            "unknown budget field": {"schema": resource_pool.BUDGET_SCHEMA,
                                     "budget": {**valid, "unknown": 1}},
            "missing budget field": {"schema": resource_pool.BUDGET_SCHEMA,
                                     "budget": {k: v for k, v in valid.items()
                                                if k != "threads"}},
            "impossible budget": {"schema": resource_pool.BUDGET_SCHEMA,
                                  "budget": {**valid, "core_slots": 0}},
            "deeply nested json": b"[" * 50000,
        }
        for label, document in damaged.items():
            with self.subTest(label):
                root = self.fresh_pool()
                path = resource_pool.budget_path(root)
                if isinstance(document, bytes):
                    path.write_bytes(document)
                else:
                    self.write_budget(root, document)
                with self.assertRaises(GuardExceeded) as raised:
                    resource_pool.read_budget(root)
                self.assertEqual(raised.exception.reason,
                                 "parallel_budget_unreadable")

    def test_slot_admission_refuses_damaged_budget(self):
        root = self.fresh_pool()
        resource_pool.budget_path(root).write_bytes(b"{\n")
        with self.assertRaises(GuardExceeded) as raised:
            with resource_pool.Slot(
                    root, self.request(), "lease-opaque", "owner-opaque",
                    readiness=lambda: {"ready": True, "identity_bound": True}):
                self.fail("admission accepted a damaged budget record")
        self.assertEqual(raised.exception.reason, "parallel_budget_unreadable")

    def test_wrong_schema_stays_an_explicit_config_refusal(self):
        root = self.fresh_pool()
        self.write_budget(root, {"schema": "ivanka.benchmark.other.v1",
                                 "budget": asdict(self.BUDGET)})
        with self.assertRaises(GuardExceeded) as raised:
            resource_pool.read_budget(root)
        self.assertEqual(raised.exception.reason, "invalid_config")

    def test_missing_budget_is_unavailable(self):
        root = self.fresh_pool()
        resource_pool.budget_path(root).unlink()
        with self.assertRaises(GuardExceeded) as raised:
            resource_pool.read_budget(root)
        self.assertEqual(raised.exception.reason, "parallel_budget_unavailable")

    def test_valid_budget_is_read_and_admitted(self):
        root = self.fresh_pool()
        budget, digest = resource_pool.read_budget(root)
        self.assertEqual(budget, self.BUDGET)
        self.assertEqual(len(digest), 64)
        with resource_pool.Slot(
                root, self.request(), "lease-opaque", "owner-opaque",
                readiness=lambda: {"ready": True, "identity_bound": True}):
            pass


if __name__ == "__main__":
    unittest.main()
