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
        self.assertNotIn("PerformanceTag", report["nodes"]["Beta Release"]["ancestors"])

    def test_same_source_shortcut_requires_exact_live_image(self):
        current = make_panel()
        baseline = TaggedVersion("v1", "source", current, "image-a")
        for identity in (None, "image-b"):
            report = check_performance_tag(current, "source", baseline, identity=identity)
            self.assertFalse(report["done"])
            self.assertFalse(report["tag_requested"])
            self.assertEqual(report["reason"], "same_source_image_binding_unresolved")
            self.assertEqual(report["baseline_identity"], "image-a")
            self.assertEqual(report["identity"], identity)
        report = check_performance_tag(current, "source", baseline, identity="image-a")
        self.assertTrue(report["done"])
        self.assertEqual(report["reason"], "source_already_tagged")
        unknown_baseline = TaggedVersion("v1", "source", current)
        self.assertFalse(check_performance_tag(current, "source", unknown_baseline,
                                               identity="image-a")["done"])
        self.assertTrue(check_performance_tag(current, "source", unknown_baseline)["done"])

    def test_graph_passes_exact_selected_image_into_tag_check(self):
        current = make_panel()
        baseline = TaggedVersion("v1", "source", current, "image-a")
        for identity, done in (("image-a", True), ("image-b", False)):
            context = Context(current, source="source", tag_baseline=baseline,
                              candidate_selection={"selected": {"identity": identity},
                                                   "target_provisional": False})
            state = GRAPH.query(context)
            self.assertEqual(state["nodes"]["PerformanceTag"]["check"]["done"], done)
            self.assertEqual("PerformanceTag" in state["completed"], done)
            self.assertFalse(state["nodes"]["PerformanceTag"]["check"]["tag_requested"])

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

    def test_noise_does_not_block_real_gain_or_trigger_spurious_tag(self):
        before = make_panel()
        baseline = TaggedVersion("v1", "old-source", before)
        real = make_panel(synthetic=good_arms(hybrid_alignment=1110, peak_ram=901))
        report = check_performance_tag(real, "new-source", baseline)
        self.assertTrue(report["tag_requested"])
        self.assertEqual(report["axes"]["ram"]["sign"], 0)
        jitter = make_panel(synthetic=good_arms(peak_ram=899))
        self.assertFalse(check_performance_tag(jitter, "new-source", baseline)["tag_requested"])

    def test_verified_repeat_span_expands_tag_deadband(self):
        before = make_panel(physical=good_arms(peak_ram=900000),
                            synthetic=good_arms(peak_ram=900000))
        after = make_panel(physical=good_arms(peak_ram=880000),
                           synthetic=good_arms(peak_ram=880000))
        baseline = TaggedVersion("v1", "old-source", before)
        self.assertTrue(check_performance_tag(after, "new", baseline)["tag_requested"])
        report = check_performance_tag(after, "new", baseline,
                                       repeat_noise={"ram": {"p": 30000, "s": 30000}})
        self.assertFalse(report["tag_requested"])
        self.assertEqual(report["axes"]["ram"]["calibration"], "repeat_span_and_practical_floor")

    def test_large_sample_spike_cannot_hide_in_aggregate(self):
        before = make_panel(physical=good_arms(peak_ram=1000000),
                            synthetic=good_arms(peak_ram=1000000))
        after = make_panel(physical=good_arms(peak_ram=1100000),
                           synthetic=good_arms(hybrid_alignment=1200, peak_ram=900000))
        report = check_performance_tag(after, "new", TaggedVersion("v1", "old", before))
        self.assertEqual(report["axes"]["ram"]["sign"], 0)
        self.assertFalse(report["tag_requested"])
        self.assertEqual(report["resource_spikes"][0]["sample"], "p")

    def test_ram_gain_is_enough_without_waiting_for_full_qualification(self):
        before = make_panel(synthetic=good_arms(hybrid_alignment=900, peak_ram=900000))
        after = make_panel(synthetic=good_arms(hybrid_alignment=900, peak_ram=800000))
        report = check_performance_tag(after, "new-source",
                                       TaggedVersion("v1", "old-source", before))
        self.assertTrue(report["tag_requested"])
        self.assertEqual(report["gains"], ["ram"])


if __name__ == "__main__":
    unittest.main()
