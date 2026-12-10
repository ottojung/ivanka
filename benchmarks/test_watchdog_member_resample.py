"""The independent observer also needs a complete replacement RSS sample."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fail_closed_guard import watchdog
from fail_closed_guard.errors import GuardExceeded
from test_guard_pilot_resnapshot import record, CID


class WatchdogMemberResampleTests(unittest.TestCase):
    def setUp(self):
        self.bound = {"state": "bound", "cid": CID, "pid": 100,
                      "fingerprint": [110, 55], "stable": True}
        self.bad = {100: record(100), 101: record(101, rss=None)}
        self.fresh = {100: record(100), 101: record(101, rss=250)}

    def observe(self, samples, *, inspections=None, expired=lambda: False,
                bad=None):
        with patch.object(watchdog.binding, "inspect_pid_if_live",
                          side_effect=inspections or [100] * 20):
            return watchdog.verify_bound(
                self.bound, {}, self.bad if bad is None else bad,
                first_pid=100, controller_live=True,
                resample=lambda: next(samples), expired=expired)

    def test_complete_replacement_measures_all_members(self):
        got = self.observe(iter([self.fresh]))
        self.assertEqual(got["rss"], 350)
        self.assertEqual(got["members"], 2)
        self.assertTrue(got["sample_diagnostic"]["complete_resnapshot"]["resolved"])

    def test_disappeared_member_not_assumed_zero(self):
        got = self.observe(iter([{100: record(100), 102: record(102, rss=500)}]))
        self.assertEqual(got["rss"], 600)
        self.assertEqual(got["sample_diagnostic"]["complete_resnapshot"]["absent_in_fresh"], 1)

    def test_persistent_gap_remains_failure(self):
        with self.assertRaises(GuardExceeded) as raised:
            self.observe(iter([self.bad] * 3))
        exc = raised.exception
        self.assertEqual(exc.reason, "measurement_unavailable")
        self.assertEqual(exc.sample_diagnostic["complete_resnapshot"]["attempts"], 3)

    def test_cid_identity_rechecked_before_and_after(self):
        for inspections, reason in (([100, 999], "identity_lost"),
                                    ([100, 100, 999], "identity_lost"),
                                    ([100, 100, None], "binding_unavailable")):
            with self.subTest(inspections=inspections), self.assertRaises(GuardExceeded) as raised:
                self.observe(iter([self.fresh]), inspections=inspections)
            self.assertEqual(raised.exception.reason, reason)

    def test_pid_reuse_is_not_recovery(self):
        changed = {100: record(100), 101: record(101, starttime=999)}
        with self.assertRaises(GuardExceeded) as raised:
            self.observe(iter([changed]))
        self.assertEqual(raised.exception.reason, "identity_lost")

    def test_permission_and_anchor_gaps_not_retried(self):
        for bad in ({100: record(100), 101: record(101, rss=None, status_error="PermissionError")},
                    {100: record(100, rss=None), 101: record(101)}):
            with self.subTest(bad=bad), self.assertRaises(GuardExceeded) as raised:
                self.observe(iter([]), bad=bad)
            self.assertEqual(raised.exception.reason, "measurement_unavailable")
            self.assertNotIn("complete_resnapshot", raised.exception.sample_diagnostic)

    def test_deadline_checked_on_replacement(self):
        times = iter([False, True])
        with self.assertRaises(GuardExceeded) as raised:
            self.observe(iter([self.fresh]), expired=lambda: next(times))
        self.assertEqual(raised.exception.reason, "wall_limit")

    def test_clean_replacement_advertises_but_limit_and_stale_heartbeat_do_not(self):
        controller = record(200, pid_ns=77, ppid=1, pgid=200)
        beat = {"pid": 200, "fingerprint": (210, 77), "cid": CID,
                "age_seconds": 0}
        proof = {"cid": CID, "container_removed": True, "fresh_absence_check": True,
                 "method": "exact_cid_inspect", "absence_proof": {"observed_absent": True}}

        def teardown(root, worker, cid, env, *, stop=None, before_teardown=None):
            before_teardown()
            return {"action": "teardown", "cid": CID, "teardown": proof}

        for limit, second_beat, expected in (
                (1000, beat, None), (300, beat, "observed_rss_limit"),
                (1000, GuardExceeded("heartbeat_stale"), "heartbeat_stale")):
            with self.subTest(expected=expected), tempfile.TemporaryDirectory() as tmp:
                rosters = iter([{**self.bad, 200: controller},
                                {**self.fresh, 200: controller}])
                with patch.object(watchdog, "pin_env", return_value={}), \
                     patch.object(watchdog, "verify_namespace", return_value=True), \
                     patch.object(watchdog, "bound_from_lease",
                                  return_value={**self.bound, "durable_start": 0}), \
                     patch.object(watchdog, "read_heartbeat", side_effect=[beat, second_beat]), \
                     patch.object(watchdog.binding, "inspect_pid_if_live", return_value=100), \
                     patch.object(watchdog, "teardown_if_owned", side_effect=teardown), \
                     patch.object(watchdog.heartbeat, "advertise") as advertise, \
                     patch.object(watchdog.heartbeat, "withdraw") as withdraw:
                    args = dict(storage_conf="fixture", graphroot="fixture",
                                wall_clock=lambda: 1, snapshot=lambda rosters=rosters: next(rosters),
                                rss_limit=limit)
                    if expected is None:
                        result = watchdog.check_once(Path(tmp), "worker", **args)
                        self.assertEqual(result["result"], "observing")
                        advertise.assert_called_once()
                        withdraw.assert_not_called()
                    else:
                        with self.assertRaises(GuardExceeded) as raised:
                            watchdog.check_once(Path(tmp), "worker", **args)
                        self.assertEqual(raised.exception.reason, expected)
                        advertise.assert_not_called()
                        if expected == "observed_rss_limit":
                            withdraw.assert_not_called()
                        else:
                            withdraw.assert_called_once()
