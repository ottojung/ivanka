"""Hermetic regressions: never run real benchmarks just to populate metrics."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from assembler_bench import px_cohort_scheduler as sched
from assembler_bench import public_case_metrics
from benchmarks.kernel_accounting import Attempt, measured_spawn
from benchmarks.kernel_accounting.profile import ResourceProfile
from benchmarks.kernel_accounting.events import EVENTS
from benchmarks.kernel_accounting.public import values
from benchmarks.kernel_accounting.summary import totals


def record():
    cpus = {0, 16}
    rows = [dict(event=e, cpu=c, count=5 if c == 0 else 0,
                 enabled_ns=10 if c == 0 else 0,
                 running_ns=10 if c == 0 else 0)
            for e in EVENTS for c in cpus]
    return {"schema": "ivanka.kernel-accounting.v1",
            "scope": "podman_container_descendants", "status": "complete",
            "cgroup": {"memory.peak": "1048576", "memory.swap.peak": "0",
                       "cpu.stat": "usage_usec 1000000", "cgroup.events": "populated 0"},
            "pmu": {"raw": rows, "errors": [], "cpus": sorted(cpus),
                    "final_cpus": sorted(cpus), "totals": totals(rows, [], cpus, cpus)}}


class KernelAccountingTests(unittest.TestCase):
    def test_raw_counts_and_missingness(self):
        measured = record()
        self.assertEqual(values(measured)["kernel_instructions_total"], 10)
        self.assertEqual(values(measured)["kernel_peak_memory_mib"], 1)
        self.assertEqual(values(measured)["kernel_peak_swap_mib"], 0)
        self.assertEqual(values(measured)["kernel_cpu_seconds"], 1)
        measured["pmu"]["raw"][0]["running_ns"] = 8
        self.assertNotIn("kernel_instructions_user", values(measured))
        self.assertEqual(values(measured)["kernel_peak_memory_mib"], 1)
        self.assertEqual(values(None), {})
        measured["status"] = "incomplete"
        self.assertEqual(values(measured), {})

    def test_nonmultiplexed_cpu_coverage(self):
        data = record()["pmu"]
        self.assertTrue(all(v is None for v in totals(
            data["raw"], [], {0, 16}, {0}).values()))
        rows = [r for r in data["raw"] if r["cpu"] != 16]
        self.assertTrue(all(v is None for v in totals(rows, [], {0, 16}, {0, 16}).values()))

    def test_live_memory_state_is_exact_or_unavailable(self):
        from benchmarks.kernel_accounting import usage
        with tempfile.TemporaryDirectory() as tmp:
            group = Path(tmp)
            (group / "memory.peak").write_text("583446528\n")
            (group / "memory.current").write_text("162111488\n")
            (group / "memory.events").write_text(
                "low 0\nhigh 0\nmax 0\noom 0\noom_kill 0\noom_group_kill 0\n")
            self.assertEqual(usage.memory(group), {
                "memory_peak_bytes": 583446528,
                "memory_current_bytes": 162111488,
                "max_events": 0, "oom_kill": 0})
            # An unreadable kernel file is never an invented zero.
            (group / "memory.events").unlink()
            with self.assertRaises(OSError):
                usage.memory(group)

    def test_argv_fallback_and_detached_prefix(self):
        argv = ["podman", "run", "--rm", "--name", "fixture", "image"]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch("benchmarks.kernel_accounting.attempt.ROOT", root):
                with patch("benchmarks.kernel_accounting.attempt.os.geteuid", return_value=12345):
                    bad = Attempt(argv)
                self.assertEqual(bad.argv, argv)
                self.assertEqual(bad.finish()["status"], "unavailable")
            (root / "ordinary").mkdir()
            with patch("benchmarks.kernel_accounting.attempt.ROOT", root), \
                 patch("benchmarks.kernel_accounting.attempt.os.geteuid",
                       return_value=root.stat().st_uid or 1), \
                 patch("benchmarks.kernel_accounting.attempt.eligible", return_value={0}), \
                 patch("benchmarks.kernel_accounting.attempt.counters.start",
                       return_value=([], [])):
                if root.stat().st_uid == 0:
                    return  # Root host is deliberately excluded.
                a = Attempt(argv)
                self.assertEqual(a.argv[:3], argv[:3])
                self.assertIn("--cgroups=no-conmon", a.argv)
                self.assertEqual(a.argv[-3:], argv[-3:])
                a.close()
                self.assertFalse(a.group.exists())

    def test_resource_profile_is_explicit_and_identity_neutral(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "cgroup.events").write_text("populated 0\n")
            p = ResourceProfile(10, 5 * 1024**3, background=True)
            x = p.apply(root)
            self.assertEqual(x["controls"]["cpu.idle"], "1")
            self.assertEqual((root / "cpu.max").read_text(), "1000000 100000")
            self.assertEqual((root / "memory.max").read_text(), str(5 * 1024**3))
            p.validate_argv(["podman", "run", "--cpus=10", "image"])
            with self.assertRaises(ValueError):
                p.validate_argv(["podman", "run", "--cpus=2", "image"])
            (root / "cgroup.events").write_text("populated 1\n")
            with self.assertRaises(ValueError):
                p.apply(root)
            with self.assertRaises(ValueError):
                ResourceProfile(True, 123)

    def test_memory_profile_programs_exact_lower_page_ceiling(self):
        import os
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "cgroup.events").write_text("populated 0\n")
            requested = 4_000_000_000
            profile = ResourceProfile(10, requested, background=True)
            result = profile.apply(root)
            page = os.sysconf("SC_PAGE_SIZE")
            effective = int((root / "memory.max").read_text())
            self.assertEqual(effective, requested // page * page)
            self.assertEqual(result["memory_bytes"], requested)
            self.assertEqual(result["controls"]["memory.max"], str(effective))
            self.assertLess(requested - effective, page)

    def test_profile_failure_never_spawns_fallback(self):
        p = ResourceProfile(10, 5 * 1024**3, background=True)
        with patch("benchmarks.kernel_accounting.attempt.ROOT", Path("/nonexistent-ivanka-cgroup")), \
             patch("benchmarks.kernel_accounting.attempt.subprocess.Popen") as spawn:
            with self.assertRaisesRegex(RuntimeError, "profile unavailable"):
                measured_spawn(["podman", "run", "--cpus=10", "image"],
                               resource_profile=p)
            spawn.assert_not_called()

    def test_work_conserving_budget_guarantees_core_slots(self):
        from fail_closed_guard.resource_budget import Budget, Request, GIB
        b = Budget(30, 30 * GIB, 5 * GIB, 2, 10, 5 * GIB)
        def r(key, priority):
            return Request(key, priority, ResourceProfile(
                10, 5 * GIB, priority == 3))
        px = [r(f"opaque-{i}", 3) for i in range(6)]
        active = b.decide([], px)
        self.assertEqual(active, px[:3])
        self.assertEqual(b.background_slots, 3)
        # Even fully occupied PX capacity cannot delay either core slot.
        core = [r("core-p2", 2), r("core-p0", 0), r("core-p1", 1)]
        self.assertEqual(b.decide(active, core + px), [core[1], core[2]])
        self.assertEqual(b.decide(active + [core[1], core[2]], core + px), [])
        self.assertEqual(b.decide(active[1:], px), px[:1])
        with self.assertRaises(ValueError):
            b.decide(active + [active[0]], [])
        with self.assertRaises(ValueError):
            b.decide([], [Request("wrong", 3, ResourceProfile(2, 5 * GIB, True))])

    def test_budget_protects_memory_not_just_cpu(self):
        from fail_closed_guard.resource_budget import Budget, GIB
        self.assertEqual(Budget(30, 20 * GIB, 5 * GIB, 2, 10,
                                5 * GIB).background_slots, 1)
        with self.assertRaises(ValueError):
            Budget(30, 14 * GIB, 5 * GIB, 2, 10, 5 * GIB)

    def test_parallel_claims_preserve_foreground_capacity_and_exclude_legacy(self):
        import fcntl
        from contextlib import ExitStack
        from fail_closed_guard import lease, resource_pool as pool
        from fail_closed_guard.errors import GuardExceeded
        from fail_closed_guard.resource_budget import Budget, Request, GIB
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            budget = Budget(30, 30 * GIB, 5 * GIB, 2, 10, 5 * GIB)
            pool.initialize(root, budget)
            def slot(i, priority):
                q = Request(f"arm-{i}", priority, ResourceProfile(
                    10, 5 * GIB, priority == 3))
                return pool.Slot(root, q, f"lease-{i}", f"owner-{i}",
                    readiness=lambda: {"ready": True, "identity_bound": True})
            with ExitStack() as stack:
                for i in range(3):
                    stack.enter_context(slot(i, 3))
                with self.assertRaisesRegex(GuardExceeded, "capacity"):
                    stack.enter_context(slot(3, 3))
                stack.enter_context(slot(4, 1))
                stack.enter_context(slot(5, 0))
                with self.assertRaisesRegex(GuardExceeded, "capacity"):
                    stack.enter_context(slot(6, 2))
                with (root / ".global-worker.lock").open("a+") as lock:
                    with self.assertRaises(BlockingIOError):
                        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                _, digest = pool.read_budget(root)
                self.assertEqual(len(pool.active_claims(root, digest)), 5)
            self.assertEqual(pool.active_claims(root, digest), [])
            # An unknown journal lease is never allowed as an idle peer.
            lease.acquire(root, "legacy", "pilot", cid="a"*64)
            with self.assertRaisesRegex(GuardExceeded, "unknown_active_lease"):
                with slot(7, 1):
                    self.fail("unknown legacy lease admitted")

    def test_parallel_known_live_lease_and_duplicate_id(self):
        from fail_closed_guard import heartbeat, lease, resource_pool as pool
        from fail_closed_guard.errors import GuardExceeded
        from fail_closed_guard.resource_budget import Budget, Request, GIB
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pool.initialize(root, Budget(30, 30*GIB, 5*GIB, 2, 10, 5*GIB))
            def slot(key, ident, priority):
                q = Request(key, priority, ResourceProfile(10, 5*GIB, priority == 3))
                return pool.Slot(root, q, ident, "owner",
                    readiness=lambda: {"ready": True, "identity_bound": True})
            with slot("px", "exact", 3):
                with self.assertRaisesRegex(GuardExceeded, "duplicate_lease"):
                    with slot("other", "exact", 1):
                        self.fail("duplicate pending lease")
                beat = heartbeat.Emitter(root, "exact")
                beat.before_spawn()
                lease.acquire(root, "exact", "pilot", owner="owner", cid="a"*64)
                beat.bound("a"*64)
                with slot("foreground", "core", 1):
                    _, digest = pool.read_budget(root)
                    self.assertEqual(len(pool.active_claims(root, digest)), 2)
                lease.release(root, "exact", owner="owner", cid="a"*64)

    def test_parallel_claim_survives_unproven_lease_teardown(self):
        from fail_closed_guard import lease, resource_pool as pool
        from fail_closed_guard.resource_budget import Budget, Request, GIB
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pool.initialize(root, Budget(30, 30*GIB, 5*GIB, 2, 10, 5*GIB))
            q = Request("arm", 3, ResourceProfile(10, 5*GIB, True))
            claim = pool.Slot(root, q, "exact", "owner",
                readiness=lambda: {"ready": True, "identity_bound": True})
            with claim:
                lease.acquire(root, "exact", "pilot", owner="owner", cid="a"*64)
            self.assertTrue(claim.target.is_file())

    def test_immutable_px_and_historical_arms(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            output = root / sched.MAX_ARTIFACT
            output.write_text("fixture")
            arm = dict(tool_id="skesa", cohort="physical", alias="PX-R001",
                       source_commit="a"*40, adapter_commit="b"*40,
                       image_sha256="c"*64, input_sha256={"R1": "d"*64, "R2": "e"*64})
            old = dict(arm, alias="PX-R002")
            historical = sched.record_outcome(root, old, output, "success", seconds=1)
            old_path = sched.receipt_path(root, old)
            blob = old_path.read_bytes()
            new = sched.record_outcome(root, arm, output, "success", seconds=1,
                                       runner_attestation={"kernel_accounting": record()})
            self.assertNotIn("kernel_accounting", historical)
            self.assertEqual(new["kernel_accounting"], record())
            self.assertEqual(old_path.read_bytes(), blob)
            with self.assertRaises(ValueError):
                sched.record_outcome(root, old, output, "success", seconds=1,
                                     runner_attestation={"kernel_accounting": record()})
            self.assertEqual(old_path.read_bytes(), blob)

    def test_publication_excludes_failed_counts(self):
        raw = {"kernel_accounting": record()}
        self.assertEqual(public_case_metrics.synthetic(dict(raw, status="failed")), {})
        self.assertEqual(public_case_metrics.physical(dict(raw, exit_code=1)), {})
        self.assertEqual(public_case_metrics.synthetic(dict(raw, status="success"))
                         ["kernel_instructions_total"], 10)
        self.assertEqual(public_case_metrics.physical(dict(raw, exit_code=0))
                         ["kernel_peak_memory_mib"], 1)


if __name__ == "__main__":
    unittest.main()


class HostRootTests(unittest.TestCase):
    """A user-namespace root mapping an ordinary user is not host root."""

    def check(self, euid, text):
        import tempfile
        from unittest import mock
        from benchmarks.kernel_accounting import attempt
        with tempfile.NamedTemporaryFile("w", suffix=".map") as f:
            f.write(text)
            f.flush()
            with mock.patch.object(attempt.os, "geteuid", return_value=euid):
                return attempt._host_root(Path(f.name))

    def test_ordinary_user_is_not_root(self):
        self.assertFalse(self.check(1001, "0 0 4294967295\n"))

    def test_initial_namespace_root_is_root(self):
        self.assertTrue(self.check(0, "         0          0 4294967295\n"))

    def test_podman_unshare_root_is_the_ordinary_user(self):
        self.assertFalse(self.check(0, "0 1001 1\n1 100000 65536\n"))

    def test_unreadable_or_unmapped_is_root(self):
        self.assertTrue(self.check(0, "garbage\n"))
        self.assertTrue(self.check(0, "1 100000 65536\n"))
