"""A fast COPY helper's natural exit is not an unknown live RSS sample."""
import unittest
import subprocess
from unittest.mock import Mock, patch
from fail_closed_guard import copy_overlay, watchdog
from fail_closed_guard.errors import GuardExceeded

BOUND = {"pid": 100, "pgid": 100, "fingerprint": [10, 20], "stable": True}


class CopyOverlayCompletionTests(unittest.TestCase):
    def test_child_already_finished(self):
        h=Mock()
        h.poll.return_value=0
        take=Mock()
        self.assertIsNone(copy_overlay.sample_running_group(h,BOUND,take))
        take.assert_not_called()

    def test_running_sample_is_unchanged(self):
        h=Mock()
        h.poll.return_value=None
        with patch.object(watchdog,"verify_group_bound",return_value={"rss":123}):
            self.assertEqual(copy_overlay.sample_running_group(h,BOUND,lambda:{}),
                             {"rss":123})

    def test_exit_during_sample_requires_fresh_exact_absence(self):
        h=Mock()
        h.poll.side_effect=[None,0]
        take=Mock(side_effect=[{100:{"state":"Z"}},{}])
        with patch.object(watchdog,"verify_group_bound",
                          side_effect=GuardExceeded("measurement_unavailable")):
            self.assertIsNone(copy_overlay.sample_running_group(h,BOUND,take))
        self.assertEqual(take.call_count,2)

    def test_live_or_ambiguous_group_still_fails_closed(self):
        for table in ({101:{"pgid":100}}, {101:{"structural_unavailable":True}},
                      {101:{"starttime":10,"pid_ns":20}}):
            h=Mock()
            h.poll.side_effect=[None,0]
            with patch.object(watchdog,"verify_group_bound",
                              side_effect=GuardExceeded("measurement_unavailable")):
                with self.assertRaises(GuardExceeded):
                    copy_overlay.sample_running_group(h,BOUND,
                                                       Mock(side_effect=[{},table]))

    def test_failed_live_sample_never_becomes_completion(self):
        h=Mock()
        h.poll.return_value=None
        with patch.object(watchdog,"verify_group_bound",
                          side_effect=GuardExceeded("measurement_unavailable")):
            with self.assertRaises(GuardExceeded):
                copy_overlay.sample_running_group(h,BOUND,lambda:{})

    def test_unrelated_guard_failure_never_suppressed(self):
        h=Mock()
        h.poll.return_value=None
        with patch.object(watchdog,"verify_group_bound",
                          side_effect=GuardExceeded("observed_rss_limit")):
            with self.assertRaises(GuardExceeded):
                copy_overlay.sample_running_group(h,BOUND,lambda:{})

    def test_failure_detail_preserves_inspection_error(self):
        exc = subprocess.CalledProcessError(125, ["podman", "image", "inspect"],
                                            stderr=b"image lookup unavailable")
        detail = copy_overlay.failure_detail("verify_image_receipt", exc)
        self.assertEqual(detail["stage"], "verify_image_receipt")
        self.assertEqual(detail["type"], "CalledProcessError")
        self.assertEqual(detail["stderr"], "image lookup unavailable")
        self.assertIn("125", detail["message"])
        limit = copy_overlay.failure_detail("sample_running_group", GuardExceeded("wall_limit"))
        self.assertEqual(limit, {"stage": "sample_running_group", "type": "GuardExceeded",
                                 "message": "wall_limit"})
