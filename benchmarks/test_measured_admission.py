"""Measured admission is a scheduling charge, never a weaker hard cap.

The container limit and every arm's ResourceProfile stay at the fixed
per-arm cap. Only the capacity charged while admitting another arm may be
lowered from recorded whole-tree RSS evidence.
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from fail_closed_guard import resource_pool
from fail_closed_guard.resource_budget import Budget, Request, GIB
from benchmarks.kernel_accounting.profile import ResourceProfile

ROOT = Path(__file__).resolve().parents[1]
CAP = 4_000_000_000


def budget(admission=None, *, threads=1):
    return Budget(32, 30 * GIB, 5 * GIB, 2, threads, CAP, admission)


def request(key, *, priority=3, threads=1, memory=CAP):
    return Request(key, priority,
                   ResourceProfile(threads, memory, priority == 3))


class MeasuredAdmissionTests(unittest.TestCase):
    def test_default_admission_is_the_hard_cap(self):
        b = budget()
        self.assertEqual(b.admission_memory_bytes, CAP)
        self.assertEqual(b.background_slots, 4)

    def test_lower_charge_admits_more_arms_under_the_same_cap(self):
        self.assertEqual(budget(1_500_000_000).background_slots, 15)
        # CPU is the next bound once memory stops being the only one.
        self.assertEqual(budget(1_500_000_000, threads=2).background_slots, 15)
        self.assertEqual(budget(1_000_000_000, threads=2).background_slots, 16)

    def test_hard_cap_profile_is_still_the_only_valid_request(self):
        b = budget(1_500_000_000)
        b.validate(request("opaque"))
        with self.assertRaises(ValueError):
            b.validate(request("opaque", memory=1_500_000_000))

    def test_charge_above_the_cap_is_refused(self):
        with self.assertRaises(ValueError):
            budget(CAP + 1)

    def test_charge_must_leave_room_for_reserved_core_slots(self):
        # 5 GiB overhead + 2 foreground slots at 13 GiB cannot fit in 30 GiB.
        with self.assertRaises(ValueError):
            Budget(32, 30 * GIB, 5 * GIB, 2, 1, 13 * GIB, 13 * GIB)

    def test_decide_admits_exactly_the_charged_slots(self):
        b = budget(1_500_000_000)
        pending = [request("px-%02d" % i) for i in range(20)]
        chosen = b.decide([], pending)
        self.assertEqual(len(chosen), b.background_slots)
        self.assertEqual(b.decide(chosen, pending), [])
        self.assertTrue(all(r.profile.memory_bytes == CAP for r in chosen))

    def test_foreground_priority_is_unchanged(self):
        b = budget(1_500_000_000)
        pending = [request("core-p2", priority=2),
                   request("core-p1", priority=1),
                   request("core-p0", priority=0)]
        self.assertEqual([r.key for r in b.decide([], pending)],
                         ["core-p0", "core-p1"])

    def test_persisted_budget_round_trips_the_charge(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            resource_pool.initialize(root, budget(1_500_000_000))
            loaded, _ = resource_pool.read_budget(root)
            self.assertEqual(loaded.admission_memory_bytes, 1_500_000_000)
            self.assertEqual(loaded.arm_memory_bytes, CAP)

    def test_legacy_budget_record_defaults_to_the_cap(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            state = root / "state"
            state.mkdir()
            (state / "parallel-budget.json").write_text(json.dumps({
                "schema": resource_pool.BUDGET_SCHEMA,
                "budget": {"logical_cpus": 30, "memory_bytes": 30 * GIB,
                           "overhead_bytes": 5 * GIB, "core_slots": 2,
                           "threads": 10, "arm_memory_bytes": 4 * GIB}}))
            loaded, _ = resource_pool.read_budget(root)
            self.assertEqual(loaded.admission_memory_bytes, 4 * GIB)


class MeasuredAdmissionCliTests(unittest.TestCase):
    def evidence(self, directory, observed):
        path = Path(directory) / "evidence.json"
        path.write_text(json.dumps({
            "schema": "ivanka.benchmark.measured-working-set.v1",
            "source": "unit-test",
            "max_sampled_process_tree_rss_bytes": observed}))
        return path

    def cgroup(self, directory, *, memory="32212254720", cpu="max 100000"):
        """A synthetic cgroup so the CLI test never depends on the runner."""
        group = Path(directory) / "cgroup"
        group.mkdir(exist_ok=True)
        if memory is not None:
            (group / "memory.max").write_text(memory)
        if cpu is not None:
            (group / "cpu.max").write_text(cpu)
        return group

    def run_cli(self, cgroup, *args):
        return subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "px_parallel_budget.py"),
             "--root", str(Path(cgroup).parent / "pool"),
             "--cgroup", str(cgroup), "--logical-cpus", "1",
             "--overhead-gib", "5", "--core-slots", "1", "--threads", "1",
             *args], capture_output=True, text=True, timeout=60)

    def test_evidence_derives_the_charge_and_keeps_the_cap(self):
        with tempfile.TemporaryDirectory() as temporary:
            evidence = self.evidence(temporary, 1_004_650_496)
            run = self.run_cli(self.cgroup(temporary),
                               "--admission-evidence", str(evidence))
            self.assertEqual(run.returncode, 0, run.stderr)
            row = json.loads(run.stdout)
            self.assertEqual(row["hard_cap_bytes"], CAP)
            self.assertEqual(row["budget"]["arm_memory_bytes"], CAP)
            self.assertEqual(row["budget"]["admission_memory_bytes"],
                             1_507_852_288)
            self.assertEqual(row["measured_max_rss_bytes"], 1_004_650_496)

    def test_a_margin_below_the_floor_is_refused(self):
        with tempfile.TemporaryDirectory() as temporary:
            evidence = self.evidence(temporary, 1_004_650_496)
            run = self.run_cli(self.cgroup(temporary),
                               "--admission-evidence", str(evidence),
                               "--admission-margin", "1.0")
            self.assertNotEqual(run.returncode, 0)
            self.assertIn("margin", run.stderr)

    def test_evidence_above_the_cap_is_refused(self):
        with tempfile.TemporaryDirectory() as temporary:
            evidence = self.evidence(temporary, CAP)
            run = self.run_cli(self.cgroup(temporary),
                               "--admission-evidence", str(evidence))
            self.assertNotEqual(run.returncode, 0)
            self.assertIn("does not improve", run.stderr)

    def test_missing_cgroup_limits_are_refused(self):
        with tempfile.TemporaryDirectory() as temporary:
            evidence = self.evidence(temporary, 1_004_650_496)
            run = self.run_cli(self.cgroup(temporary, memory=None, cpu=None),
                               "--admission-evidence", str(evidence))
            self.assertNotEqual(run.returncode, 0)
            self.assertIn("cgroup v2 limits not found", run.stderr)


if __name__ == "__main__":
    unittest.main()
