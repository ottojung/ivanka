#!/usr/bin/env python3
"""Focused tests for the delegated-cgroup measurement scope."""
import os
import tempfile
import unittest
from pathlib import Path

from cgroup_scope import CgroupError, CgroupScope, HEADROOM_RESERVE_BYTES, parent_headroom

GIB = 1024 ** 3
GB = 1_000_000_000


class FakeKernelScope(CgroupScope):
    """A tmpdir that mimics the control files a real cgroupfs creates."""

    def _make(self):
        self.path.mkdir()
        (self.path / "cgroup.procs").write_text("")
        (self.path / "memory.max").write_text("max")
        (self.path / "memory.peak").write_text("0")
        (self.path / "memory.events").write_text(
            "low 0\nhigh 0\nmax 0\noom 0\noom_kill 0\n")
        (self.path / "memory.swap.max").write_text("max")
        (self.path / "cgroup.controllers").write_text("memory pids\n")

    def _rmdir(self):
        for entry in self.path.iterdir():
            entry.unlink()
        self.path.rmdir()


class CgroupScopeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "parent"
        self.root.mkdir()
        (self.root / "memory.max").write_text(str(32 * GIB))
        (self.root / "memory.current").write_text(str(4 * GIB))
        (self.root / "memory.stat").write_text(
            "anon 1000\nfile 2000\nkernel 100\ninactive_file 0\n")
        self.path = self.root / "scope"

    def tearDown(self):
        self.tmp.cleanup()

    def scope(self):
        return FakeKernelScope(self.path)

    def test_create_applies_exact_limit_and_disables_swap(self):
        scope = self.scope().create(8 * GB)
        self.assertEqual(scope.memory_max, 8 * GB)
        self.assertEqual(scope.memory_swap_max, 0)
        self.assertEqual((self.path / "memory.max").read_text(), f"{8 * GB}\n")
        self.assertEqual((self.path / "memory.swap.max").read_text(), "0\n")
        self.assertEqual(scope.parent["limit"], 32 * GIB)
        scope.close()

    def test_create_refuses_existing_scope(self):
        self.path.mkdir()
        with self.assertRaisesRegex(CgroupError, "already exists"):
            self.scope().create(GB)

    def test_create_refuses_missing_control_file(self):
        class MissingScale(FakeKernelScope):
            def _make(self):
                super()._make()
                (self.path / "memory.peak").unlink()

        with self.assertRaisesRegex(CgroupError, "memory.peak"):
            MissingScale(self.path).create(GB)
        self.assertFalse(self.path.exists())

    def test_create_refuses_without_memory_controller(self):
        class NoMemory(FakeKernelScope):
            def _make(self):
                super()._make()
                (self.path / "cgroup.controllers").write_text("pids\n")

        with self.assertRaisesRegex(CgroupError, "memory controller"):
            NoMemory(self.path).create(GB)
        self.assertFalse(self.path.exists())

    def test_create_refuses_insufficient_shared_headroom(self):
        (self.root / "memory.current").write_text(str(30 * GIB))
        with self.assertRaisesRegex(CgroupError, "insufficient headroom"):
            self.scope().create(8 * GB)
        self.assertFalse(self.path.exists())

    def test_reclaimable_file_cache_counts_as_headroom(self):
        (self.root / "memory.current").write_text(str(30 * GIB))
        (self.root / "memory.stat").write_text(
            f"anon 1000\nfile 9000\nkernel 100\ninactive_file {8 * GIB}\n")
        self.assertGreaterEqual(parent_headroom(self.path), 8 * GB + HEADROOM_RESERVE_BYTES)
        scope = self.scope().create(8 * GB)
        scope.close()

    def test_attach_moves_exactly_one_child(self):
        scope = self.scope().create(GB)
        scope.attach(4321)
        self.assertEqual((self.path / "cgroup.procs").read_text(), "4321\n")
        with self.assertRaisesRegex(CgroupError, "not empty"):
            scope.attach(9999)

    def test_attach_rejects_invalid_pid(self):
        scope = self.scope().create(GB)
        with self.assertRaisesRegex(CgroupError, "invalid pid"):
            scope.attach(0)
        scope.close()

    def test_peak_and_events_are_kernel_values(self):
        scope = self.scope().create(GB)
        (self.path / "memory.peak").write_text("123456789\n")
        (self.path / "memory.events").write_text(
            "low 0\nhigh 2\nmax 3\noom 1\noom_kill 1\n")
        self.assertEqual(scope.peak(), 123456789)
        self.assertEqual(scope.events()["oom_kill"], 1)
        scope.close()

    def test_close_refuses_populated_scope(self):
        scope = self.scope().create(GB)
        (self.path / "cgroup.procs").write_text("4321\n")
        with self.assertRaisesRegex(CgroupError, "populated"):
            scope.close(force_empty=False)
        self.assertTrue(self.path.exists())

    def test_close_removes_empty_scope_once(self):
        scope = self.scope().create(GB)
        scope.close()
        self.assertFalse(self.path.exists())
        self.assertFalse(scope.created)
        scope.close()  # idempotent

    def test_as_dict_reports_peak_only_while_created(self):
        scope = self.scope().create(GB)
        (self.path / "memory.peak").write_text("77\n")
        data = scope.as_dict()
        self.assertEqual(data["memory_peak_bytes"], 77)
        self.assertEqual(data["memory_events"]["oom_kill"], 0)
        scope.close()
        self.assertNotIn("memory_peak_bytes", scope.as_dict())


if __name__ == "__main__":
    unittest.main()
