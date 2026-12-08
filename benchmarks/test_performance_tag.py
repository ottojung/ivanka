"""Performance tags are new measured checkpoints, never a legacy gate."""
import unittest

from benchmarks.performance_tag import TaggedVersion, check_performance_tag
from benchmarks.test_qualification_dsl import panel, row
from benchmarks.test_workplan import good_arms
from benchmarks.workplan import Context, GRAPH


def make_panel(physical=None, synthetic=None):
    return panel(physical=("p",), synthetic=("s",),
                 rows=(row("p", physical if physical is not None else good_arms()),
                       row("s", synthetic if synthetic is not None else good_arms())))


class PerformanceTags(unittest.TestCase):
    def test_improved_source_requests_tag_then_disappears(self):
        before = make_panel()
        after = make_panel(synthetic=good_arms(hybrid_alignment=1200))
        baseline = TaggedVersion("v1", "old-source", before)
        context = Context(after, source="new-source", tag_baseline=baseline)
        report = GRAPH.query(context)
        self.assertIn("PerformanceTag", report["ready"])
        check = report["nodes"]["PerformanceTag"]["check"]
        self.assertTrue(check["tag_requested"])
        self.assertEqual(check["gains"], ["synthetic_alignment"])
        tagged = Context(after, source="new-source",
                         tag_baseline=TaggedVersion("v2", "new-source", after))
        self.assertIn("PerformanceTag", GRAPH.query(tagged)["completed"])
        self.assertNotIn("Tag", report["nodes"])
        self.assertNotIn("PerformanceTag", report["nodes"]["Release"]["ancestors"])

    def test_equal_and_regressed_versions_do_not_request_tag(self):
        baseline = TaggedVersion("v1", "old-source", make_panel())
        equal = check_performance_tag(make_panel(), "new-source", baseline)
        self.assertTrue(equal["done"])
        self.assertFalse(equal["tag_requested"])
        regression = make_panel(physical=good_arms(covered_alignment=1099),
                                synthetic=good_arms(hybrid_alignment=1200))
        report = check_performance_tag(regression, "new-source", baseline)
        self.assertEqual(report["reason"], "performance_regression")
        self.assertFalse(report["tag_requested"])

    def test_missing_and_failed_candidate_never_request_tag(self):
        baseline = TaggedVersion("v1", "old-source", make_panel())
        for arm in ({}, {"ivanka": {"status": "failed"}}):
            incomplete = good_arms()
            del incomplete["ivanka"]
            incomplete.update(arm)
            current = make_panel(physical=incomplete,
                                 synthetic=good_arms(hybrid_alignment=1500))
            report = check_performance_tag(current, "new-source", baseline)
            self.assertFalse(report["done"])
            self.assertFalse(report["tag_requested"])
            self.assertEqual(report["reason"], "candidate_evidence_obligations")

    def test_changed_rival_data_requests_reconciliation_not_tag(self):
        baseline = TaggedVersion("v1", "old-source", make_panel())
        arms = good_arms(hybrid_alignment=1200)
        del arms["velvet"]
        report = check_performance_tag(make_panel(synthetic=arms), "new-source", baseline)
        self.assertFalse(report["done"])
        self.assertFalse(report["tag_requested"])
        self.assertEqual(report["reason"], "matched_rival_evidence_required")

    def test_unknown_baseline_requests_investigation(self):
        report = check_performance_tag(make_panel(), "new-source", None)
        self.assertFalse(report["done"])
        self.assertFalse(report["tag_requested"])

    def test_newly_measured_counters_alone_do_not_trigger_tag(self):
        old = good_arms()
        del old["ivanka"]["metrics"]["retired_instructions"]
        baseline = TaggedVersion("v1", "old-source", make_panel(physical=old, synthetic=old))
        report = check_performance_tag(make_panel(), "new-source", baseline)
        self.assertFalse(report["tag_requested"])
        self.assertEqual(report["reason"], "no_demonstrated_improvement")

    def test_ram_gain_is_enough_without_waiting_for_full_qualification(self):
        before = make_panel(synthetic=good_arms(hybrid_alignment=900))
        after = make_panel(synthetic=good_arms(hybrid_alignment=900, peak_ram=800))
        report = check_performance_tag(after, "new-source",
                                       TaggedVersion("v1", "old-source", before))
        self.assertTrue(report["tag_requested"])
        self.assertEqual(report["gains"], ["ram"])


if __name__ == "__main__":
    unittest.main()
