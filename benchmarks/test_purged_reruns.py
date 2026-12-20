"""A pinned rerun of a purged success counts in place of it, and nothing else does."""
import unittest

from benchmarks import purged_reruns as pr
from benchmarks import work_candidate_synthetic_diagnostics as diag


class PurgedRerunCountingTests(unittest.TestCase):
    def setUp(self):
        self.fp = "f"*64
        self.alias = "H023-" + self.fp[:16]
        self.primary = {"cohort": "synthetic", "canonical_alias": self.alias,
                        "input_sha256": self.fp, "input_variant": self.fp,
                        "evidence_sha256": "1"*64, "outcome": "success"}
        self.rerun = dict(self.primary, evidence_sha256="2"*64)
        self.other = {"cohort": "synthetic", "canonical_alias": "H001",
                      "input_sha256": "a"*64, "evidence_sha256": "3"*64,
                      "outcome": "success"}
        self.version = {"identity": "b"*64, "cases": [self.other, self.primary],
                        "other_attempts": [self.rerun]}
        self.decisions = {("b"*64, "synthetic", self.alias): {
            "replaced_evidence_sha256": "1"*64, "counted_evidence_sha256": "2"*64,
            "counted_outcome": "success", "input_sha256": self.fp}}

    def test_no_decision_keeps_primaries(self):
        self.assertEqual(pr.counted_cases(self.version, {}), self.version["cases"])
        self.assertEqual(pr.counted_cases(self.version), self.version["cases"])

    def test_pinned_rerun_replaces_the_primary(self):
        cases = pr.counted_cases(self.version, self.decisions)
        self.assertEqual(cases, [self.other, self.rerun])
        self.assertEqual(self.version["cases"], [self.other, self.primary])

    def test_other_versions_are_untouched(self):
        version = dict(self.version, identity="c"*64)
        self.assertEqual(pr.counted_cases(version, self.decisions), version["cases"])

    def test_failed_rerun_counts_when_pinned(self):
        self.version["other_attempts"] = [dict(self.rerun, outcome="failure")]
        pins = self.decisions[("b"*64, "synthetic", self.alias)]
        with self.assertRaisesRegex(ValueError, "not the pinned attempt"):
            pr.counted_cases(self.version, self.decisions)
        pins["counted_outcome"] = "failure"
        self.assertEqual(pr.counted_cases(self.version, self.decisions)[1]["outcome"],
                         "failure")

    def test_rerun_of_a_published_failure_needs_its_pin(self):
        failed = dict(self.primary, outcome="failure")
        version = dict(self.version, cases=[self.other, failed])
        with self.assertRaisesRegex(ValueError, "published case changed"):
            pr.counted_cases(version, self.decisions)
        self.decisions[("b"*64, "synthetic", self.alias)]["replaced_outcome"] = "failure"
        self.assertEqual(pr.counted_cases(version, self.decisions), [self.other, self.rerun])
        with self.assertRaisesRegex(ValueError, "published case changed"):
            pr.counted_cases(self.version, self.decisions)

    def test_pin_older_than_the_snapshot_keeps_the_primary(self):
        # The replaced case is published but the rerun is not: keep the primary.
        self.assertEqual(pr.counted_cases(dict(self.version, other_attempts=[]),
                                          self.decisions), self.version["cases"])
        # Neither side of the pin is published yet: keep the unrelated case.
        self.assertEqual(pr.counted_cases(dict(self.version, cases=[self.other],
                                              other_attempts=[]),
                                          self.decisions), [self.other])

    def test_present_pin_evidence_without_its_case_fails_closed(self):
        # The counted rerun is present as an attempt under another alias.
        with self.assertRaisesRegex(ValueError, "published case missing"):
            pr.counted_cases(dict(self.version, cases=[self.other],
                                  other_attempts=[dict(self.rerun, canonical_alias="H024")]),
                             self.decisions)
        # The replaced evidence is present although its case is gone.
        with self.assertRaisesRegex(ValueError, "published case missing"):
            pr.counted_cases(dict(self.version, cases=[self.other],
                                  other_attempts=[self.primary]),
                             self.decisions)

    def test_duplicate_published_case_fails_closed(self):
        version = dict(self.version, cases=[self.other, self.primary, dict(self.primary)])
        with self.assertRaisesRegex(ValueError, "published case missing"):
            pr.counted_cases(version, self.decisions)

    def test_already_counted_primary_is_kept(self):
        version = dict(self.version, cases=[self.other, self.rerun], other_attempts=[])
        self.assertEqual(pr.counted_cases(version, self.decisions),
                         [self.other, self.rerun])

    def test_drift_fails_closed(self):
        for change, message in (
                ({"evidence_sha256": "9"*64}, "published case changed"),
                ({"outcome": "failure"}, "published case changed"),
                ({"input_variant": None}, "published case changed")):
            with self.subTest(change=change):
                version = dict(self.version, cases=[self.other, dict(self.primary, **change)])
                with self.assertRaisesRegex(ValueError, message):
                    pr.counted_cases(version, self.decisions)
        for change in ({"input_sha256": "9"*64}, {"canonical_alias": "H024"},
                       {"cohort": "real"}):
            with self.subTest(change=change):
                version = dict(self.version, other_attempts=[dict(self.rerun, **change)])
                with self.assertRaisesRegex(ValueError, "not the pinned attempt"):
                    pr.counted_cases(version, self.decisions)

    def test_diagnostics_read_the_counted_arm(self):
        original = dict(pr.COUNTED_PURGED_RERUNS)
        self.addCleanup(lambda: (pr.COUNTED_PURGED_RERUNS.clear(),
                                 pr.COUNTED_PURGED_RERUNS.update(original)))
        self.assertEqual(diag.published_case(self.version, "H023", variant=self.fp),
                         self.primary)
        pr.COUNTED_PURGED_RERUNS.update(self.decisions)
        self.assertEqual(diag.published_case(self.version, "H023", variant=self.fp),
                         self.rerun)
        self.version["other_attempts"] = [dict(self.rerun, outcome="failure")]
        self.decisions[("b"*64, "synthetic", self.alias)]["counted_outcome"] = "failure"
        pr.COUNTED_PURGED_RERUNS.update(self.decisions)
        with self.assertRaisesRegex(ValueError, "no unique successful"):
            diag.published_case(self.version, "H023", variant=self.fp)


if __name__ == "__main__":
    unittest.main()
