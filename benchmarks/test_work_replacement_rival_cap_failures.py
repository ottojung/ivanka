import copy
import unittest

from benchmarks import work_replacement_rival_cap_failures as cap

FP = "a" * 64
EV = "e" * 64
IDENT = "b" * 64


def arm(**change):
    doc = {"status": "failed", "argv": ["podman", "run", "--memory=4000000000"],
           "guard_error": None, "guard_result": {"peak_rss": 3_900_000_000,
                                                 "rss_sample_scope": "whole_container_process_tree"},
           "kernel_accounting": {"cgroup": {"memory.peak": "3999997952",
                                            "memory.events": "low 0\nhigh 0\nmax 4198\noom 1\noom_kill 1"}}}
    doc.update(change)
    return doc


def guard_arm():
    return arm(guard_error="observed_rss_limit",
               guard_result={"peak_rss": 4_040_126_464,
                             "rss_sample_scope": "whole_container_process_tree"},
               kernel_accounting={"cgroup": {"memory.peak": "3999997952",
                                             "memory.events": "oom 0\noom_kill 0"}})


class CapFailureTest(unittest.TestCase):
    def setUp(self):
        self.case = {"canonical_alias": "H022-" + FP[:16], "cohort": "synthetic",
                     "input_sha256": FP, "input_variant": FP, "evidence_sha256": EV,
                     "outcome": "failure"}
        self.evidence = {"image_versions": [{"tool": "abyss", "identity": IDENT,
                                             "cases": [self.case], "other_attempts": []}]}
        self.row = {"sample": "H022", "tool": "abyss", "identity": IDENT, "input_sha256": FP,
                    "evidence_sha256": EV, "arm_root": "/runs/abyss/case",
                    "class": "kernel_oom_at_cap"}
        self.report = {"schema": cap.SCHEMA, "decision": dict(cap.DECISION),
                       "cap_bytes": cap.CAP_BYTES, "rows": [self.row]}
        self.arm = arm()

    def records(self, report=None, arms=None):
        arms = [(EV, self.arm)] if arms is None else arms
        return cap.records(self.evidence, report or self.report, "/r.json",
                           replayer=lambda root: arms)

    def test_kernel_and_guard_caps_resolve_the_execution(self):
        self.assertEqual(self.records(), [{"kind": "resolution", "sample": "H022", "tool": "abyss",
                                           "metric": "execution",
                                           "reason": "irreducible_assembler_failure",
                                           "evidence": "/r.json"}])
        self.arm = guard_arm()
        self.row["class"] = "guard_observed_rss_above_cap"
        self.assertEqual(len(self.records()), 1)

    def test_harness_failures_are_not_caps(self):
        for doc in (arm(kernel_accounting={"cgroup": {"memory.peak": "650260480",
                                                      "memory.events": "oom_kill 0"}},
                        guard_error="watchdog_failed"),
                    arm(argv=["podman", "run", "--memory=8000000000"]),
                    arm(status="success"),
                    arm(kernel_accounting={"cgroup": {"memory.peak": "3999997952",
                                                      "memory.events": "oom_kill 0"}})):
            with self.subTest(doc=doc):
                self.assertIsNone(cap.cap_class(doc))
                self.arm = doc
                with self.assertRaisesRegex(ValueError, "class differs"):
                    self.records()

    def test_binds_the_counted_published_failure(self):
        with self.assertRaisesRegex(ValueError, "does not replay"):
            self.records(arms=[("f" * 64, self.arm)])
        for change in ({"outcome": "success"}, {"evidence_sha256": "f" * 64},
                       {"input_variant": "c" * 64}):
            with self.subTest(change=change):
                saved = copy.deepcopy(self.case)
                self.case.update(change)
                with self.assertRaisesRegex(ValueError, "counted published failure"):
                    self.records()
                self.case.clear()
                self.case.update(saved)
        self.row["identity"] = "c" * 64
        with self.assertRaisesRegex(ValueError, "version differs"):
            self.records()

    def test_report_shape(self):
        for change in ({"decision": {"words": "Rerun them"}}, {"cap_bytes": 8_000_000_000},
                       {"rows": []}, {"schema": "other"}):
            with self.subTest(change=change):
                with self.assertRaisesRegex(ValueError, "unexpected"):
                    self.records(dict(self.report, **change))
        with self.assertRaisesRegex(ValueError, "invalid"):
            self.records(dict(self.report, rows=[self.row, dict(self.row)]))
        with self.assertRaisesRegex(ValueError, "invalid"):
            self.records(dict(self.report, rows=[dict(self.row, tool="ivanka")]))


if __name__ == "__main__":
    unittest.main()
