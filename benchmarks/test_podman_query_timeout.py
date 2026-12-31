"""Podman queries tolerate a slow store's lock without aborting a healthy arm."""
import inspect
import unittest

from benchmarks.fail_closed_guard import binding, watchdog
from benchmarks.expanded import p1_bounded_pilot_runner as runner


class PodmanQueryTimeoutTests(unittest.TestCase):
    def test_query_waits_as_long_as_the_bind_grace(self):
        self.assertGreaterEqual(binding.PODMAN_QUERY_TIMEOUT, 60)
        self.assertLessEqual(binding.PODMAN_QUERY_TIMEOUT,
                             watchdog.DEFAULT_STARTUP_BIND_GRACE)
        default = inspect.signature(binding.command).parameters["timeout"].default
        self.assertEqual(default, binding.PODMAN_QUERY_TIMEOUT)

    def test_cidfile_wait_covers_a_slow_create(self):
        default = inspect.signature(runner.CaseExecution.spawn).parameters["timeout"].default
        self.assertGreaterEqual(default, 120)


if __name__ == "__main__":
    unittest.main()
