"""Attribution of Podman's own container deadline (exit 255) in run_arm."""
import unittest

from benchmarks.podman_full_micall import (
    PODMAN_TIMEOUT_EXIT_CODE,
    PODMAN_TIMEOUT_WALL_SLACK_SECONDS,
    podman_deadline_kill,
)


class PodmanDeadlineKillTests(unittest.TestCase):
    def test_timeout_exit_at_deadline_without_timing_is_deadline(self):
        self.assertTrue(podman_deadline_kill(
            PODMAN_TIMEOUT_EXIT_CODE, 1798.2, 1800, timing_exists=False))

    def test_retry_deadline_is_recognized_at_any_timeout(self):
        self.assertTrue(podman_deadline_kill(255, 2997.9, 3000, timing_exists=False))

    def test_timeout_exit_early_is_not_a_deadline(self):
        self.assertFalse(podman_deadline_kill(255, 120.0, 1800, timing_exists=False))

    def test_timeout_exit_with_timing_file_is_a_micall_result(self):
        self.assertFalse(podman_deadline_kill(255, 1799.0, 1800, timing_exists=True))

    def test_sigkill_is_not_relabelled_as_deadline(self):
        self.assertFalse(podman_deadline_kill(247, 1771.3, 1800, timing_exists=False))

    def test_already_normalized_timeout_is_not_reclassified(self):
        self.assertFalse(podman_deadline_kill(124, 1799.0, 1800, timing_exists=False))

    def test_slack_boundary(self):
        boundary = 1800 - PODMAN_TIMEOUT_WALL_SLACK_SECONDS
        self.assertTrue(podman_deadline_kill(255, boundary, 1800, timing_exists=False))
        self.assertFalse(podman_deadline_kill(
            255, boundary - 0.01, 1800, timing_exists=False))


if __name__ == "__main__":
    unittest.main()
