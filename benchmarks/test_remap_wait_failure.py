"""Podman's silent Wait exit 127 must not become a scientific remap failure."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from assembler_bench import remap_guarded_exec as gexec

TIMING_ORIGIN = "micall_in_container_monotonic_v1"
DONE = (
    "2026-12-14 03:03:01,531[INFO]micall.drivers.sample_group."
    "process_resistance(): Finished resistance of Sample R1.fastq.gz.\n"
    "2026-12-14 03:03:01,581[INFO]micall.process_run(): Done.\n"
)


class LauncherVerdictTest(unittest.TestCase):
    def setUp(self):
        self.scratch = tempfile.TemporaryDirectory()
        self.addCleanup(self.scratch.cleanup)
        self.root = Path(self.scratch.name)
        self.stderr = self.root / "launcher.stderr.log"
        self.stderr.write_text(DONE)

    def timing(self, **overrides):
        record = {"timing_origin": TIMING_ORIGIN, "seconds": 12.5,
                  "exit_code": 0}
        record.update(overrides)
        (self.root / "timing.json").write_text(json.dumps(record))

    def verdict(self, returncode=127, wall_limit=2400):
        return gexec.launcher_verdict(
            returncode, attempt_dir=self.root, stderr_path=self.stderr,
            wall_limit=wall_limit)

    def test_silent_podman_wait_failure_keeps_the_measured_case(self):
        # Podman's ContainerRun discards the ctr.Wait error and
        # ContainerWaitForExitCode substitutes 127, so a successful container
        # can exit the CLI with 127 and no stderr diagnostic. The in-container
        # timer record and MiCall's own Done line independently prove success.
        self.timing()
        self.assertEqual(self.verdict(), {
            "status": "finished", "seconds": 12.5, "podman_exit_code": 127,
            "postrun_wait_failure": "podman_wait_exit_code_unavailable"})

    def test_missing_timing_is_a_plain_failure(self):
        self.assertEqual(self.verdict(),
                         {"status": "failed", "failure_reason": "exit_127"})

    def test_nonzero_in_container_exit_is_a_plain_failure(self):
        self.timing(exit_code=1)
        self.assertEqual(self.verdict(),
                         {"status": "failed", "failure_reason": "exit_127"})

    def test_wrong_timing_origin_is_a_plain_failure(self):
        self.timing(timing_origin="host_monotonic_v1")
        self.assertEqual(self.verdict(),
                         {"status": "failed", "failure_reason": "exit_127"})

    def test_seconds_beyond_the_guard_are_a_plain_failure(self):
        self.timing(seconds=2401)
        self.assertEqual(self.verdict(wall_limit=2400),
                         {"status": "failed", "failure_reason": "exit_127"})

    def test_missing_done_line_is_a_plain_failure(self):
        self.timing()
        self.stderr.write_text("2026-12-14 03:03:01,581[INFO]starting\n")
        self.assertEqual(self.verdict(),
                         {"status": "failed", "failure_reason": "exit_127"})

    def test_zero_returncode_stays_finished(self):
        self.assertEqual(self.verdict(returncode=0), {"status": "finished"})

    def test_other_returncodes_are_unchanged(self):
        self.assertEqual(self.verdict(returncode=137),
                         {"status": "failed", "failure_reason": "exit_137"})


class GuardedCaseWaitFailureTest(unittest.TestCase):
    def setUp(self):
        self.scratch = tempfile.TemporaryDirectory()
        self.addCleanup(self.scratch.cleanup)
        self.root = Path(self.scratch.name)
        self.guard = self.root / "guard"
        self.guard.mkdir()
        (self.guard / "storage.conf").write_text("[storage]\n")
        self.attempt = self.root / "attempt"
        self.attempt.mkdir()
        (self.attempt / "timing.json").write_text(json.dumps(
            {"timing_origin": TIMING_ORIGIN, "seconds": 12.5, "exit_code": 0}))
        (self.attempt / "launcher.stdout.log").write_text("")
        (self.attempt / "launcher.stderr.log").write_text(DONE)
        self.cid = "a" * 64

    def plan(self):
        reads = {"R1": "d" * 64, "R2": "e" * 64}
        return {
            "alias": "R166", "cohort": "real", "attempt_id": "attempt-1",
            "argv": [], "inputs": {"read_sha256": reads},
            "guard": {
                "rss_limit_bytes": 4000000000, "wall_seconds": 2400,
                "cpu_allocation": 2, "cid_bind_timeout_seconds": 30,
                "max_retry_attempts": 1,
                "minimum_free_bytes": 34359738368},
        }

    def test_completed_container_with_podman_127_is_measured(self):
        class Proc:
            def poll(self):
                return 127

            def wait(self, timeout=None):
                return 127

        def spawn(plan, cidfile, env, stdout, stderr, guard_root,
                  *, resource_profile=None):
            return Proc()

        cid, cidfile = self.cid, self.root / "cid"

        class Harness:
            def run_prospective(self, **kwargs):
                kwargs["spawn"](cidfile, {}, resource_profile=None)
                return {"status": "completed", "result": {
                    "cid": cid, "teardown": {"cid": cid},
                    "peak_rss": 1024, "method": "m", "version": "v",
                    "rss_sample_scope": "s"}}

        harness = Harness()
        plan = self.plan()
        manifest = {
            "schema": gexec.BINDING_SCHEMA, "manifest_sha256": "a" * 64,
            "physical_manifest_sha256": "b" * 64,
            "synthetic_cohort_sha256": "c" * 64,
            "cases": [{"alias": "R166", "cohort": "real",
                       "read_sha256": plan["inputs"]["read_sha256"],
                       "source_verified": True}]}
        with patch.object(gexec, "_unmount_proof",
                          return_value={"fresh_absence_check": True,
                                        "unmount_verified": True}):
            state = gexec.run_guarded_case(
                plan, manifest, output_dir=self.root,
                attempt_dir=self.attempt, owner="agent-test",
                stop_path=self.root / "STOP", guard_root=self.guard,
                parallel_request={}, harness=harness, spawn=spawn,
                watchdog_ready=lambda: True)
        self.assertEqual(state["status"], "finished")
        self.assertEqual(state["returncode"], 0)
        self.assertEqual(state["podman_exit_code"], 127)
        self.assertEqual(state["log_observation"]["launcher_exit_code"], 127)
        self.assertEqual(state["log_observation"]["postrun_wait_failure"],
                         gexec.WAIT_FAILURE)


if __name__ == "__main__":
    unittest.main()
