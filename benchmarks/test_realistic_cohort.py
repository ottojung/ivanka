import gzip
import json
import tempfile
import unittest

from benchmarks.realistic import cohort, model, truth
from benchmarks.realistic.generate import Spec, generate


class RealisticCohortTest(unittest.TestCase):
    def test_pinned_references_and_templates(self):
        truth.verify()
        lengths = {d: len(truth.template(d)) for d in cohort.DESIGNS}
        self.assertEqual(lengths["hiv_v3"], 340)
        self.assertEqual(lengths["hla_b"], 1568)
        self.assertTrue(all(lengths[d] == truth.NS5B_AMPLICON for d in cohort.DESIGNS
                            if d.startswith("hcv_")))

    def test_cases_are_reproducible_and_reads_have_the_requested_length(self):
        spec = Spec("hcv_1b", 30, 301, haplotypes=3, within=0.01, seed=1)
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            first, second = generate(a, spec), generate(b, spec)
            digests = [json.loads((c / "hidden-truth/manifest.json").read_text())["sha256"]
                       for c in (first, second)]
            self.assertEqual(digests[0], digests[1])
            with gzip.open(first / "reads/R1.fastq.gz", "rt") as handle:
                lines = handle.read().split("\n")
            self.assertEqual({len(lines[i]) for i in range(1, len(lines) - 1, 4)}, {301})
            haps = (first / "hidden-truth/haplotypes.fasta").read_text().count(">")
            self.assertEqual(haps, 3)

    def test_qualities_extend_past_the_observed_251_cycles(self):
        rows = model.cycle_quantiles(1, 301)
        self.assertEqual(len(rows), 301)
        self.assertLessEqual(max(rows[-1]), max(rows[250]))

    def test_cohort_covers_every_design_depth_and_read_length(self):
        specs = cohort.specs()
        self.assertEqual(len(specs), 286)
        self.assertEqual({(s.design, s.depth, s.read_length) for s in specs if s.seed < 2},
                         {(d, x, r) for d in cohort.DESIGNS for x in cohort.DEPTHS
                          for r in cohort.READ_LENGTHS}
                         | {(d, x, 251) for d in cohort.DESIGNS for x in cohort.MICALL_DEPTHS})
        self.assertEqual(len({s.name() for s in specs}), 286)


    def test_micall_runs_pick_cases_by_read_length_and_depth(self):
        from benchmarks.realistic import run_micall
        cases = [{"id": n, "spec": {"read_length": r, "depth": d}}
                 for n, r, d in (("a", 251, 300), ("b", 251, 1000), ("c", 301, 3000))]
        self.assertEqual([c["id"] for c in run_micall.chosen(cases, 251, 1000)], ["b"])
        self.assertEqual(len(run_micall.chosen(cases)), 3)


if __name__ == "__main__":
    unittest.main()
