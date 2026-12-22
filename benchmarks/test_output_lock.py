import unittest

from benchmarks.output_lock.host import compare
from benchmarks.output_lock.lock import differences, plan


class HostCompareTest(unittest.TestCase):
    def test_identical_manifests_have_no_differences(self):
        lines = ["a\tx\ty\t0\th1", "b\tx\ty\t0\th2"]
        self.assertEqual(compare(lines, list(reversed(lines))), [])

    def test_changed_missing_and_new_cases_are_reported(self):
        problems = compare(["a\tx\ty\t0\th1", "b\tx\ty\t0\th2"],
                           ["a\tx\ty\t0\th9", "c\tx\ty\t0\th3"])
        self.assertEqual([p.split("\n")[0] for p in problems],
                         ["missing from this run: b", "not in the lock: c", "changed: a"])


class LockPlanTest(unittest.TestCase):
    def test_every_case_runs_standard_and_seed0_2000_cases_run_all_variants(self):
        inputs = ["input\tx-s000-p02000\tR1.fastq\th", "input\tx-s000-p02000\tR1.fastq.gz\th",
                  "input\ty-s001-p00250\tR1.fastq.gz\th"]
        runs = plan(inputs)
        self.assertEqual(runs[:2], [("x-s000-p02000", "standard"), ("x-s000-p02000", "plain")])
        self.assertEqual(len([r for r in runs if r[0] == "x-s000-p02000"]), 10)
        self.assertEqual([r for r in runs if r[0] == "y-s001-p00250"],
                         [("y-s001-p00250", "standard")])

    def test_input_changes_are_reported_before_output_changes(self):
        changed, locked, now = differences(["input\ta\tR1\t1", "run\ta\ts\t0\tf=1"],
                                           ["input\ta\tR1\t2", "run\ta\ts\t0\tf=2"])
        self.assertEqual(changed, ["input\ta\tR1\t2"])
        self.assertEqual((locked, now), (["input\ta\tR1\t1", "run\ta\ts\t0\tf=1"],
                                         ["input\ta\tR1\t2", "run\ta\ts\t0\tf=2"]))


if __name__ == "__main__":
    unittest.main()
