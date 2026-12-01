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

    def test_profile_failure_never_spawns_fallback(self):
        p = ResourceProfile(10, 5 * 1024**3, background=True)
        with patch("benchmarks.kernel_accounting.attempt.ROOT", Path("/nonexistent-ivanka-cgroup")), \
             patch("benchmarks.kernel_accounting.attempt.subprocess.Popen") as spawn:
            with self.assertRaisesRegex(RuntimeError, "profile unavailable"):
                measured_spawn(["podman", "run", "--cpus=10", "image"],
                               resource_profile=p)
            spawn.assert_not_called()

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
