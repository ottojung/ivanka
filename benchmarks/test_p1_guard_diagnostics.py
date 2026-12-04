import unittest

from benchmarks.expanded.p1_bounded_pilot_runner import retained_guard_diagnostics


class GuardDiagnosticTests(unittest.TestCase):
    def test_preserves_gap_and_reread_counts_without_other_fields(self):
        gap = {"trigger": "identity_lost", "phase": "membership"}
        counts = {"complete_tree_samples": 25}
        result = {"status": "fail_closed", "result": {"sample_gap": gap,
                  "rss_reread_observations": counts, "peak_rss": 123}}
        self.assertEqual(retained_guard_diagnostics(result),
                         {"sample_gap": gap, "rss_reread_observations": counts})

    def test_legacy_and_empty_results_remain_compatible(self):
        for result in (None, {}, {"result": None}, {"result": {"sample_gap": None}}):
            self.assertEqual(retained_guard_diagnostics(result), {})
