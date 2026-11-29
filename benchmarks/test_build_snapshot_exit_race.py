"""Build-only process snapshot exit-race regression tests.

The launcher-tree RSS sampler can observe a short-lived compiler child after
its ``stat`` read but before its ``status`` read. Such a child has a readable
kernel exit state and no VmRSS. The guard may ignore only these proven-exited
records; every live unreadable observation must still fail closed.
"""
import os
import time
import unittest
from unittest.mock import patch

from fail_closed_guard import build, proc, tree
from fail_closed_guard.errors import GuardExceeded


def rec(pid, ppid=1, rss=1000, state="S", pid_ns=1, starttime=10):
    return {"pid": pid, "ppid": ppid, "pgid": 1, "starttime": starttime,
            "pid_ns": pid_ns, "cmdline_sha": "c", "state": state,
            "rss": rss, "cgroup": "0::/", "structural_unavailable": False}


class BuildSnapshotExitRaceTest(unittest.TestCase):
    def test_live_unreadable_still_fails_with_build_exception_enabled(self):
        table = {100: rec(100, rss=1000, state="R"),
                 101: rec(101, ppid=100, rss=None, state="S")}
        with self.assertRaises(GuardExceeded) as caught:
            tree.rss_bytes(table, {100, 101}, allow_exited=True)
        self.assertEqual(caught.exception.reason, "measurement_unavailable")

    def test_unknown_state_still_fails_with_build_exception_enabled(self):
        table = {100: rec(100, rss=1000),
                 101: rec(101, ppid=100, rss=None, state=None)}
        with self.assertRaises(GuardExceeded) as caught:
            tree.rss_bytes(table, {100, 101}, allow_exited=True)
        self.assertEqual(caught.exception.reason, "measurement_unavailable")

    def test_proven_zombie_is_ignored_only_for_build_samples(self):
        table = {100: rec(100, rss=1000),
                 101: rec(101, ppid=100, rss=None, state="Z")}
        self.assertEqual(tree.rss_bytes(table, {100, 101},
                                        allow_exited=True), 1000)
        with self.assertRaises(GuardExceeded) as caught:
            tree.rss_bytes(table, {100, 101})
        self.assertEqual(caught.exception.reason, "measurement_unavailable")

    def test_proven_dead_state_is_ignored_only_for_build_samples(self):
        for state in ("X", "x"):
            table = {100: rec(100, rss=500),
                     101: rec(101, ppid=100, rss=None, state=state)}
            self.assertEqual(tree.rss_bytes(table, {100, 101},
                                            allow_exited=True), 500)

    def test_empty_build_sample_still_fails_closed(self):
        table = {100: rec(100, rss=None, state="Z")}
        with self.assertRaises(GuardExceeded) as caught:
            tree.rss_bytes(table, {100}, allow_exited=True)
        self.assertEqual(caught.exception.reason, "measurement_unavailable")

    def test_build_rss_enables_exception_and_pilot_path_does_not(self):
        table = {100: rec(100, rss=1000),
                 101: rec(101, ppid=100, rss=None, state="Z")}
        with patch.object(build.identity, "locate", return_value=100), \
             patch.object(build.tree, "descendants", return_value={100, 101}), \
             patch.object(build.tree, "rss_bytes", return_value=1000) as sampled:
            self.assertEqual(build.rss(table, {"fingerprint": (10, 1),
                                                "pid": 100}), 1000)
            sampled.assert_called_once_with(table, {100, 101},
                                            allow_exited=True)
        # watch_bound's default call remains unchanged and fail-closed.
        with self.assertRaises(GuardExceeded):
            tree.rss_bytes(table, tree.descendants(table, 100))

    def test_bounded_real_child_churn_only_produces_proven_exit_gaps(self):
        children = []
        observed_gaps = []
        try:
            for _ in range(120):
                pid = os.fork()
                if pid == 0:
                    os._exit(0)
                children.append(pid)
            for _ in range(20):
                table = proc.snapshot()
                for pid in children:
                    record = table.get(pid)
                    if record is not None and record.get("rss") is None:
                        observed_gaps.append(record)
                # Build-style aggregation must stay valid on every sample.
                table[os.getpid()] = rec(os.getpid(), rss=1000)
                self.assertIsInstance(
                    tree.rss_bytes(table, {os.getpid()} | set(children),
                                   allow_exited=True), int)
            for record in observed_gaps:
                self.assertIn(record.get("state"), tree.EXIT_STATES)
        finally:
            for pid in children:
                try:
                    os.waitpid(pid, os.WNOHANG)
                except ChildProcessError:
                    pass
            # Reap any children that were still alive at the first attempt.
            time.sleep(0.01)
            for pid in children:
                try:
                    os.waitpid(pid, os.WNOHANG)
                except ChildProcessError:
                    pass


if __name__ == "__main__":
    unittest.main()
