import unittest

from benchmarks.output_lock_host import compare


class CompareTest(unittest.TestCase):
    def test_identical_manifests_have_no_differences(self):
        lines = ["a\tx\ty\t0\th1", "b\tx\ty\t0\th2"]
        self.assertEqual(compare(lines, list(reversed(lines))), [])

    def test_changed_missing_and_new_cases_are_reported(self):
        problems = compare(["a\tx\ty\t0\th1", "b\tx\ty\t0\th2"],
                           ["a\tx\ty\t0\th9", "c\tx\ty\t0\th3"])
        self.assertEqual([p.split("\n")[0] for p in problems],
                         ["missing from this run: b", "not in the lock: c", "changed: a"])


if __name__ == "__main__":
    unittest.main()
