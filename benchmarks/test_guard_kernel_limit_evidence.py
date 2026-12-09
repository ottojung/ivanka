"""Exact cgroup evidence, not the host-tree sum, decides RSS admission."""
import unittest

from fail_closed_guard import startup, watch
from fail_closed_guard.errors import GuardExceeded


CID = "a" * 64
ANCHOR = {"pid": 100, "ppid": 1, "starttime": 1, "pid_ns": 10,
          "cmdline_sha": "b" * 64, "rss": 100, "state": "S"}
PROOF = {"cid": CID, "container_removed": True, "fresh_absence_check": True}


def evidence(peak, max_events=0, oom_kill=0):
    return {"source": "cgroup_v2", "memory_peak_bytes": peak,
            "memory_current_bytes": 0, "max_events": max_events,
            "oom_kill": oom_kill, "reached": bool(max_events or oom_kill)}


class KernelLimitEvidenceTests(unittest.TestCase):
    def run_watch(self, table, limit_evidence, turns=3):
        bound = startup.bind(CID, 100, ANCHOR)
        remaining = iter(range(turns))
        return watch.watch_bound(
            bound, limit=1000, wall_seconds=10,
            running=lambda: next(remaining, None) is not None,
            snapshot=lambda: table, measure=lambda: None,
            stop=lambda _: PROOF, strict_proof=True,
            sleep=lambda _: None, limit_evidence=limit_evidence)

    def test_exact_cgroup_limit_fails_below_host_tree_estimate(self):
        with self.assertRaises(GuardExceeded) as caught:
            self.run_watch({100: ANCHOR},
                           lambda: evidence(4_000_000_000, max_events=2))
        exc = caught.exception
        self.assertEqual(exc.reason, "observed_rss_limit")
        self.assertEqual(exc.guard_result["kernel_limit_evidence"]["max_events"], 2)
        self.assertEqual(exc.guard_result["teardown"], PROOF)

    def test_host_tree_overcount_cannot_stop_a_cgroup_below_ceiling(self):
        # 100 processes each reporting the same shared 100 KiB page would
        # sum far above the limit while the cgroup charges it once.
        table = {100: dict(ANCHOR, rss=100_000)}
        result = self.run_watch(table, lambda: evidence(500_000))
        self.assertEqual(result["peak_rss"], 100_000)
        self.assertEqual(result["kernel_limit_evidence"]["memory_peak_bytes"],
                         500_000)
        self.assertEqual(result["teardown"], PROOF)

    def test_no_exact_source_keeps_legacy_process_tree_limit(self):
        table = {100: dict(ANCHOR, rss=100_000)}
        with self.assertRaises(GuardExceeded) as caught:
            self.run_watch(table, lambda: None)
        self.assertEqual(caught.exception.reason, "observed_rss_limit")

    def test_unreadable_exact_source_fails_closed(self):
        def broken():
            raise OSError("cgroup disappeared")
        with self.assertRaises(GuardExceeded) as caught:
            self.run_watch({100: ANCHOR}, broken)
        self.assertEqual(caught.exception.reason, "measurement_unavailable")
        self.assertEqual(caught.exception.guard_result["teardown"], PROOF)

    def test_malformed_exact_source_fails_closed(self):
        with self.assertRaises(GuardExceeded) as caught:
            self.run_watch({100: ANCHOR}, lambda: {"reached": "yes"})
        self.assertEqual(caught.exception.reason, "measurement_unavailable")


if __name__ == "__main__":
    unittest.main()
