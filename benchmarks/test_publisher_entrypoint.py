"""The publisher entrypoint wires signal, cgroup delta and stage into status."""
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import unittest


REPO = Path(__file__).resolve().parent.parent
ENTRYPOINT = REPO / "scripts" / "neutral_bench_publish_entrypoint.sh"


class PublisherEntrypointTests(unittest.TestCase):
    def _environment(self, root, **overrides):
        environment = dict(os.environ)
        environment.pop("AUTOMATIC_READ_METRICS_CACHE", None)
        environment.pop("PX_RECEIPT_INDEX", None)
        environment.update({
            "IVANKA_PUBLISHER_PYTHON": sys.executable,
            "IVANKA_PUBLISHER_BRANCH_SERVICE":
                str(REPO / "scripts" / "neutral_bench_publish_branch_service.py"),
            "IVANKA_PUBLISHER_STAGE": str(root / "stage"),
            "IVANKA_PUBLISHER_SCRIPT": str(root / "cycle.sh"),
            "IVANKA_PUBLISHER_STATUS": str(root / "observed state" / "status.json"),
            "IVANKA_PUBLISHER_MEMORY_CGROUP": str(root / "memory cgroup"),
            "IVANKA_PUBLISHER_LOG": str(root / "observed state" / "publisher.log"),
        })
        environment.update(overrides)
        return environment

    def _prepare(self, root):
        (root / "stage").mkdir()
        (root / "memory cgroup").mkdir()
        (root / "observed state").mkdir()
        (root / "memory cgroup" / "memory.events").write_text(
            "low 0\nhigh 0\nmax 7\noom 9\noom_kill 4\noom_group_kill 0\n")
        (root / "memory cgroup" / "memory.current").write_text("1234")
        (root / "memory cgroup" / "memory.max").write_text("max")
        log = root / "observed state" / "publisher.log"
        events = root / "memory cgroup" / "memory.events"
        (root / "cycle.sh").write_text(
            "# IVANKA_DATA_BRANCH_STAGE_PROTOCOL=v1\n"
            "set -eu\n"
            "printf '%s\\n' 'PX_COHORT_INGEST killed' >> " + shlex.quote(str(log)) + "\n"
            "cat > " + shlex.quote(str(events)) + " <<'EOF'\n"
            "low 0\nhigh 0\nmax 7\noom 9\noom_kill 5\noom_group_kill 0\n"
            "EOF\n"
            "exit 137\n")

    def test_rc137_cycle_records_signal_cgroup_delta_and_stage(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self._prepare(root)
            result = subprocess.run(
                [str(ENTRYPOINT), "--once"],
                env=self._environment(root), capture_output=True, text=True,
                timeout=60)
            self.assertEqual(result.returncode, 137, result.stderr)
            record = json.loads(
                (root / "observed state" / "status.json").read_text())["cycles"][-1]
            self.assertEqual(
                (record["returncode"], record["signal"], record["signal_name"]),
                (137, 9, "SIGKILL"))
            self.assertEqual(record["oom_kill_delta"], 1)
            self.assertEqual(record["last_log_marker"], "PX_COHORT_INGEST killed")
            self.assertEqual(record["memory_before"]["cgroup"],
                             str(root / "memory cgroup"))
            self.assertEqual(record["memory_before"]["events"]["oom_kill"], 4)
            self.assertEqual(record["memory_after"]["events"]["oom_kill"], 5)

    def test_direct_signal_is_recorded_and_once_exit_is_shell_compatible(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self._prepare(root)
            (root / "cycle.sh").write_text(
                "# IVANKA_DATA_BRANCH_STAGE_PROTOCOL=v1\nkill -KILL $$\n")
            result = subprocess.run([str(ENTRYPOINT), "--once"],
                                    env=self._environment(root), capture_output=True,
                                    text=True, timeout=60)
            self.assertEqual(result.returncode, 137, result.stderr)
            record = json.loads((root / "observed state" / "status.json").read_text())["cycles"][-1]
            self.assertEqual((record["returncode"], record["signal"],
                              record["signal_name"], record["outcome"]),
                             (-9, 9, "SIGKILL", "killed"))

    def test_malformed_prior_status_cannot_break_successful_cycle(self):
        for prior in ([], {"schema": "foreign", "cycles": ["foreign history"]}):
            with self.subTest(prior=prior), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                self._prepare(root)
                (root / "cycle.sh").write_text(
                    "# IVANKA_DATA_BRANCH_STAGE_PROTOCOL=v1\nexit 0\n")
                status = root / "observed state" / "status.json"
                status.write_text(json.dumps(prior))
                result = subprocess.run([str(ENTRYPOINT), "--once"],
                                        env=self._environment(root), capture_output=True,
                                        text=True, timeout=60)
                self.assertEqual(result.returncode, 0, result.stderr)
                doc = json.loads(status.read_text())
                self.assertEqual(len(doc["cycles"]), 1)
                self.assertEqual(doc["cycles"][0]["outcome"], "success")

    def test_same_path_recreated_cgroup_is_not_comparable(self):
        from scripts import neutral_bench_publish_branch_service as publisher
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self._prepare(root)
            group = root / "memory cgroup"
            before = publisher.memory_observation(group)
            (group / "memory.events").write_text("oom_kill 5\n")
            after = publisher.memory_observation(group)
            self.assertEqual(publisher.oom_kill_delta(before, after), 1)
            group.rename(root / "old group")
            group.mkdir()
            (group / "memory.events").write_text("oom_kill 6\n")
            recreated = publisher.memory_observation(group)
            self.assertEqual(before["cgroup"], recreated["cgroup"])
            self.assertNotEqual(before["inode"], recreated["inode"])
            self.assertIsNone(publisher.oom_kill_delta(before, recreated))

    def test_unreadable_cgroup_stays_unavailable_without_losing_the_signal(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "stage").mkdir()
            (root / "observed state").mkdir()
            log = root / "observed state" / "publisher.log"
            (root / "cycle.sh").write_text(
                "# IVANKA_DATA_BRANCH_STAGE_PROTOCOL=v1\n"
                "printf '%s\\n' 'BRANCH_DATA_PUBLISH killed' >> " + shlex.quote(str(log)) + "\n"
                "exit 137\n")
            result = subprocess.run(
                [str(ENTRYPOINT), "--once"],
                env=self._environment(
                    root, IVANKA_PUBLISHER_MEMORY_CGROUP=str(root / "absent")),
                capture_output=True, text=True, timeout=60)
            self.assertEqual(result.returncode, 137, result.stderr)
            record = json.loads(
                (root / "observed state" / "status.json").read_text())["cycles"][-1]
            self.assertEqual(record["signal_name"], "SIGKILL")
            self.assertIsNone(record["oom_kill_delta"])
            self.assertEqual(record["last_log_marker"], "BRANCH_DATA_PUBLISH killed")

    def test_missing_observation_setting_fails_before_a_cycle_runs(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self._prepare(root)
            marker = root / "cycle-ran"
            (root / "cycle.sh").write_text(
                "# IVANKA_DATA_BRANCH_STAGE_PROTOCOL=v1\n"
                "touch " + shlex.quote(str(marker)) + "\n")
            environment = self._environment(root)
            del environment["IVANKA_PUBLISHER_STATUS"]
            result = subprocess.run(
                [str(ENTRYPOINT), "--once"], env=environment,
                capture_output=True, text=True, timeout=60)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("IVANKA_PUBLISHER_STATUS", result.stderr)
            self.assertFalse(marker.exists())


if __name__ == "__main__":
    unittest.main()
