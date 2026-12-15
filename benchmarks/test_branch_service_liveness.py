"""Unattended publisher wake-up does not bypass verification or retry backoff."""
import os
import subprocess
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import neutral_bench_publish_branch_service as service


class BranchServiceLivenessTests(unittest.TestCase):
    def test_cache_change_wakes_after_minimum_gap(self):
        with tempfile.TemporaryDirectory() as root:
            root=Path(root)
            for kind in ("archive","archive-upgrades","px"):
                (root/kind).mkdir()
            before=service.cache_revision(root)
            (root/"px"/"proof.json").write_text("{}")
            # Directory timestamps may have coarser resolution than this test.
            os.utime(root/"px",ns=(before[2][2],before[2][2]+1_000_000_000))
            self.assertNotEqual(before,service.cache_revision(root))
            with patch.object(service.time,"monotonic",side_effect=[0,0,10,20,30]), \
                    patch.object(service.time,"sleep") as sleep, patch("builtins.print"):
                service.wait_after_cycle(root,before,0)
            self.assertEqual([c.args[0] for c in sleep.call_args_list],[10,10,10])

    def test_failure_and_unconfigured_preserve_retry_interval(self):
        with patch.object(service.time,"sleep") as sleep:
            service.wait_after_cycle(Path("/unused"),("old",),1)
            service.wait_after_cycle(None,None,0)
            self.assertEqual([c.args[0] for c in sleep.call_args_list],[300,300])

    def test_unchanged_cache_keeps_regular_publication_poll(self):
        with patch.object(service.time,"monotonic",side_effect=[0,0,290,300]), \
                patch.object(service.time,"sleep") as sleep, \
                patch.object(service,"cache_revision",return_value=("old",)):
            service.wait_after_cycle(Path("/unused"),("old",),0)
        self.assertEqual([c.args[0] for c in sleep.call_args_list],[10,10])

    def test_atomic_receipt_replacement_wakes_without_metric_cache(self):
        with tempfile.TemporaryDirectory() as directory:
            index=Path(directory)/"index.json"
            index.write_text('{"entries":{}}')
            before=service.receipt_revision(index)
            replacement=index.with_suffix(".next")
            replacement.write_text('{"entries":{"arm":"receipt"}}')
            replacement.replace(index)
            self.assertNotEqual(before,service.receipt_revision(index))
            with patch.object(service.time,"monotonic",side_effect=[0,0,10,20,30]), \
                    patch.object(service.time,"sleep") as sleep, patch("builtins.print") as log:
                service.wait_after_cycle(None,None,0,receipt_index=index,receipt_before=before)
            self.assertEqual([c.args[0] for c in sleep.call_args_list],[10,10,10])
            log.assert_called_once_with("NEUTRAL_PUBLICATION_RECEIPT_WAKE",flush=True)

    def test_failed_cycle_never_wakes_early_on_receipts(self):
        with patch.object(service.time,"sleep") as sleep, \
                patch.object(service,"receipt_revision") as revision:
            service.wait_after_cycle(None,None,1,receipt_index=Path("/unused"),
                                     receipt_before=("old",))
        revision.assert_not_called()
        sleep.assert_called_once_with(300)

    def test_receipt_revision_refuses_symlink_and_missing_file(self):
        with tempfile.TemporaryDirectory() as directory:
            index=Path(directory)/"index.json"
            self.assertIsNone(service.receipt_revision(index))
            target=Path(directory)/"target"
            target.write_text("{}")
            index.symlink_to(target)
            self.assertIsNone(service.receipt_revision(index))


class BranchServiceTransportTests(unittest.TestCase):
    def test_killed_child_leaves_no_temporary_payload(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            parent = root / "stage"
            parent.mkdir()
            script = root / "child.sh"
            script.write_text(
                '# IVANKA_DATA_BRANCH_STAGE_PROTOCOL=v1\n'
                'test "$TMPDIR" = "$IVANKA_BRANCH_STAGE_ROOT/tmp" || exit 3\n'
                'mkdir "$TMPDIR/abandoned" || exit 4\n'
                'echo generated > "$TMPDIR/abandoned/data"\n'
                'exit 137\n')
            self.assertEqual(service.cycle(script, parent), 137)
            self.assertEqual(list(parent.iterdir()), [])

    def test_service_default_and_explicit_transport_configuration(self):
        script = Path(service.__file__).with_name("neutral_bench_publish_service.sh")
        for setting, expected in ((None, "0"), ("0", "0"), ("1", "1")):
            with self.subTest(setting=setting):
                env = {} if setting is None else {"IVANKA_SNAPSHOT_TRANSPORT_STAGE": setting}
                # The absent owned staging root stops the shell before any
                # filesystem access or publisher invocation; xtrace observes
                # the actual service's parsed setting.
                result = subprocess.run(["sh", "-x", str(script)], env=env,
                                        capture_output=True, text=True, timeout=10)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("SNAPSHOT_TRANSPORT_STAGE=" + expected, result.stderr)
                self.assertIn("missing owned per-cycle staging directory", result.stderr)
                self.assertNotIn("Unsupported benchmark snapshot transport stage", result.stderr)

    def test_service_refuses_unsupported_transport_before_staging(self):
        script = Path(service.__file__).with_name("neutral_bench_publish_service.sh")
        for setting in ("2", "-1", "01", "v2", "1 0"):
            with self.subTest(setting=setting):
                result = subprocess.run(["sh", str(script)],
                    env={"IVANKA_SNAPSHOT_TRANSPORT_STAGE": setting},
                    capture_output=True, text=True, timeout=10)
                self.assertEqual(result.returncode, 3)
                self.assertIn("Unsupported benchmark snapshot transport stage", result.stderr)
                self.assertNotIn("missing owned per-cycle staging directory", result.stderr)


class BranchServiceAttributionTests(unittest.TestCase):
    def _cgroup(self, root, *, oom_kill, current=1234, limit="max"):
        directory = Path(root)
        (directory / "memory.events").write_text(
            "low 0\nhigh 0\nmax 7\noom 9\noom_kill %d\noom_group_kill 0\n" % oom_kill)
        (directory / "memory.current").write_text(str(current))
        (directory / "memory.max").write_text(limit)
        return directory

    def test_memory_observation_reads_v2_fields_and_unlimited_max(self):
        with tempfile.TemporaryDirectory() as root:
            cgroup = self._cgroup(root, oom_kill=4, limit="max")
            observed = service.memory_observation(cgroup)
            self.assertEqual(observed["cgroup"], str(cgroup))
            self.assertEqual(observed["current_bytes"], 1234)
            self.assertIsNone(observed["limit_bytes"])
            self.assertEqual(observed["events"]["oom_kill"], 4)
            (cgroup / "memory.max").write_text("2048")
            self.assertEqual(service.memory_observation(cgroup)["limit_bytes"], 2048)

    def test_memory_observation_is_unavailable_without_events(self):
        with tempfile.TemporaryDirectory() as root:
            self.assertIsNone(service.memory_observation(Path(root) / "absent"))
            self.assertIsNone(service.memory_observation(Path(root)))

    def test_oom_kill_delta_requires_same_cgroup_and_monotone_counter(self):
        before = {"cgroup": "/a", "device": 1, "inode": 2, "events": {"oom_kill": 4}}
        self.assertEqual(service.oom_kill_delta(before, {"cgroup": "/a", "device": 1, "inode": 2, "events": {"oom_kill": 5}}), 1)
        self.assertIsNone(service.oom_kill_delta(before, {"cgroup": "/a", "device": 1, "inode": 2, "events": {"oom_kill": 3}}))
        self.assertIsNone(service.oom_kill_delta(before, {"cgroup": "/b", "device": 1, "inode": 2, "events": {"oom_kill": 5}}))
        self.assertIsNone(service.oom_kill_delta(before, {"cgroup": "/a", "device": 1, "inode": 2, "events": {}}))
        self.assertIsNone(service.oom_kill_delta(None, before))
        self.assertIsNone(service.oom_kill_delta(before, {"cgroup": "/a",
            "device": 1, "inode": 3, "events": {"oom_kill": 5}}))
        self.assertIsNone(service.oom_kill_delta(before, {"cgroup": "/a",
            "events": {"oom_kill": 5}}))

    def test_signal_identity_distinguishes_kill_from_ordinary_failure(self):
        self.assertEqual(service.signal_identity(137), (9, "SIGKILL"))
        self.assertEqual(service.signal_identity(143), (15, "SIGTERM"))
        self.assertEqual(service.signal_identity(1), (None, None))
        self.assertEqual(service.signal_identity(0), (None, None))

    def test_cycle_record_attributes_sigkill_to_kernel_oom_delta(self):
        before = {"cgroup": "/a", "device": 1, "inode": 2, "events": {"oom_kill": 4}}
        after = {"cgroup": "/a", "device": 1, "inode": 2, "events": {"oom_kill": 5}}
        killed = service.cycle_record(137, 12.34, before, after, "STAGE_MARKER")
        self.assertEqual(killed["outcome"], "killed")
        self.assertEqual(killed["signal_name"], "SIGKILL")
        self.assertEqual(killed["oom_kill_delta"], 1)
        self.assertEqual(killed["last_log_marker"], "STAGE_MARKER")
        failed = service.cycle_record(1, 1.0, before, after, None)
        # The cgroup delta is reported beside any outcome; it never claims
        # that this process was the killed one.
        self.assertEqual((failed["outcome"], failed["signal"], failed["oom_kill_delta"]), ("failure", None, 1))
        passed = service.cycle_record(0, 1.0, before, before, None)
        self.assertEqual(passed["outcome"], "success")

    def test_log_marker_is_last_nonempty_line_bounded(self):
        with tempfile.TemporaryDirectory() as root:
            log = Path(root) / "publisher.log"
            log.write_text("first\n\n" + "x" * 500 + "\n")
            marker = service.log_marker(log)
            self.assertTrue(marker.startswith("xxx"))
            self.assertEqual(len(marker), service.LOG_MARKER_CHARS)
            self.assertIsNone(service.log_marker(Path(root) / "absent"))

    def test_status_keeps_bounded_history_and_survives_corruption(self):
        with tempfile.TemporaryDirectory() as root:
            status = Path(root) / "status.json"
            status.write_text("{not json")
            for index in range(service.STATUS_HISTORY + 5):
                service.write_status(status, {"finished_at_utc": "t%d" % index,
                                              "returncode": index})
            document = __import__("json").loads(status.read_text())
            self.assertEqual(document["schema"], service.STATUS_SCHEMA)
            self.assertEqual(len(document["cycles"]), service.STATUS_HISTORY)
            self.assertEqual(document["cycles"][-1]["returncode"], service.STATUS_HISTORY + 4)
            self.assertEqual([p.name for p in Path(root).iterdir()], ["status.json"])

    def test_status_write_failure_is_reported_not_fatal(self):
        with tempfile.TemporaryDirectory() as root, \
                patch.object(service.os, "replace", side_effect=OSError("full")), \
                patch("builtins.print") as log:
            service.write_status(Path(root) / "status.json", {"finished_at_utc": "t"})
            log.assert_called_once_with("NEUTRAL_PUBLICATION_STATUS_FAILED", "OSError", flush=True)
            self.assertEqual([p.name for p in Path(root).iterdir()], [])

    def test_once_cycle_records_kill_and_exits_with_its_status(self):
        with tempfile.TemporaryDirectory() as root:
            cgroup = self._cgroup(root, oom_kill=4)
            status = Path(root) / "status.json"
            argv = ["prog", "--script", str(Path(root) / "unused-script"),
                    "--stage-parent", str(Path(root) / "unused-parent"), "--once",
                    "--memory-cgroup", str(cgroup), "--status", str(status)]
            with patch.object(service, "cycle", return_value=137), \
                    patch.object(service, "memory_observation",
                                 side_effect=[{"cgroup": str(cgroup), "device": 1, "inode": 2, "events": {"oom_kill": 4}},
                                              {"cgroup": str(cgroup), "device": 1, "inode": 2, "events": {"oom_kill": 5}}]), \
                    patch("sys.argv", argv), patch("builtins.print"):
                with self.assertRaises(SystemExit) as raised:
                    service.main()
            self.assertEqual(raised.exception.code, 137)
            record = __import__("json").loads(status.read_text())["cycles"][-1]
            self.assertEqual((record["returncode"], record["signal_name"],
                              record["oom_kill_delta"]), (137, "SIGKILL", 1))
