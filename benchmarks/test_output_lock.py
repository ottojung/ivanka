import tempfile
import unittest
from pathlib import Path

from benchmarks.output_lock.host import compare
from benchmarks.output_lock import targeted
from benchmarks.output_lock.lock import differences, plan, run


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


class TargetedCaseTest(unittest.TestCase):
    def test_cases_are_byte_identical_on_every_build(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            for out in (a, b):
                targeted.CASES["seeds6x"](Path(out) / "c")
            for name in ("R1.fastq.gz", "R2.fastq.gz", "args.txt", "seeds.fasta"):
                self.assertEqual((Path(a) / "c" / name).read_bytes(),
                                 (Path(b) / "c" / name).read_bytes())

    def test_a_case_runs_with_its_own_options(self):
        with tempfile.TemporaryDirectory() as work:
            corpus, out = Path(work) / "corpus", Path(work) / "out"
            out.mkdir()
            targeted.CASES["seeds6x"](corpus / "targeted-seeds6x")
            fake = Path(work) / "ivanka"
            fake.write_text("#!/bin/sh\nfor a; do last=$a; done\n"
                            "while [ $# -gt 0 ]; do [ \"$1\" = --output ] && o=$2; shift; done\n"
                            "echo \"$last\" > \"$o\"\n")
            fake.chmod(0o755)
            line = run(str(fake), corpus, "targeted-seeds6x", "standard", out)
            self.assertTrue(line.startswith("run\ttargeted-seeds6x\tstandard\t0\t"))
            written = (out / "targeted-seeds6x.standard.fasta").read_text().strip()
            self.assertEqual(written, str(corpus / "targeted-seeds6x" / "seeds.fasta"))

    def test_locked_case_names_are_unique_across_rounds(self):
        from benchmarks.output_lock import targeted_b, targeted_c, targeted_d, targeted_e, targeted_f, targeted_g
        names = list(targeted.CASES)
        for module in (targeted_b, targeted_c, targeted_d, targeted_e, targeted_f, targeted_g):
            self.assertTrue(set(module.LOCKED) <= set(module.CASES))
            names += module.LOCKED
        self.assertEqual(len(names), len(set(names)))

    def test_fifth_round_case_is_byte_identical_on_every_build(self):
        from benchmarks.output_lock import targeted_e
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            for out in (a, b):
                targeted_e.CASES["maxc0"](Path(out) / "c")
            for name in ("R1.fastq.gz", "R2.fastq.gz", "args.txt"):
                self.assertEqual((Path(a) / "c" / name).read_bytes(),
                                 (Path(b) / "c" / name).read_bytes())
            self.assertEqual((Path(a) / "c" / "args.txt").read_text().split(),
                             ["--max-contigs", "0"])


if __name__ == "__main__":
    unittest.main()
