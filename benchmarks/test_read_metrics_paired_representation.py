"""Construction bounds for the paired version 3 representation count.

The version 3 evaluator is science-pinned, so the publication projection and
the stage-policy snapshot share one validation of its informational
``placement_representations`` count: at least one representation per counted
placement, at most two per placement (one per strand), and never beyond the
documented bucket cap.  These fixtures pin genuine reports at the bounds and
forged reports on both sides of them, at both boundaries.
"""
from dataclasses import replace
import unittest

from benchmarks import read_metrics_paired_consistency as v2
from benchmarks import read_metrics_paired_consistency_v3 as v3
from benchmarks import read_metrics_paired_representation as representation
from benchmarks import read_metrics_stage_policy as stage
from benchmarks.assembler_bench import paired_consistency as publication
from benchmarks.read_metrics_oracle import Config
from benchmarks.test_paired_consistency_publication import base
from benchmarks.test_read_metrics_paired_consistency import (
    TRUTH, inward, pair,
)

PLACING_CONFIG = replace(Config(), insert_min=10, insert_max=100,
                         adapter_trim_min=0)
CAP_CONFIG = replace(Config(), insert_min=4, insert_max=4, adapter_trim_min=0)
TWO_LOCUS_CONFIG = replace(Config(), insert_min=9, insert_max=9,
                          adapter_trim_min=0)
TWO_LOCUS = "AAATTTTGGACGTACAAATTTTGG"


class RepresentationBoundTests(unittest.TestCase):
    def report(self, contigs, reads, cfg=Config()):
        report = v3.evaluate(contigs, reads, cfg)
        v3.validate(report)
        return report

    def test_genuine_reports_satisfy_the_bounds(self):
        empty = self.report([], [inward()])
        foreign = self.report([TRUTH], [pair("TTTTTT", "AAAAAA")])
        single = self.report([TRUTH], [inward()], PLACING_CONFIG)
        capped = self.report(["ACGT" * 50], [pair("ACGT", "ACGT")],
                             CAP_CONFIG)
        two = self.report([TWO_LOCUS], [pair("AAA", "CC")],
                          TWO_LOCUS_CONFIG)
        self.assertEqual(empty["counts"]["placed_pairs"], 0)
        self.assertEqual(foreign["counts"]["placed_pairs"], 0)
        self.assertEqual(single["counts"]["placed_pairs"], 1)
        self.assertEqual(capped["counts"]["placements_9_plus"], 1)
        self.assertEqual(two["counts"]["placements_2"], 1)
        for report in (empty, foreign, single, capped, two):
            with self.subTest(placed=report["counts"]["placed_pairs"]):
                self.assertEqual(
                    representation.representation_violations(
                        report["counts"]), ())

    def test_no_placement_cannot_carry_representations(self):
        counts = dict(self.report(
            [TRUTH], [pair("TTTTTT", "AAAAAA")])["counts"])
        counts["placement_representations"] = 5
        self.assertTrue(representation.representation_violations(counts))

    def test_top_bucket_is_bounded_by_the_cap(self):
        counts = dict(self.report(
            ["ACGT" * 50], [pair("ACGT", "ACGT")], CAP_CONFIG)["counts"])
        counts["placement_representations"] = 19
        self.assertIn("above the construction maximum",
                      representation.representation_violations(counts)[0])
        counts["placement_representations"] = 18
        self.assertEqual(
            representation.representation_violations(counts), ())

    def test_each_bucket_has_a_lower_bound(self):
        counts = dict(self.report(
            [TWO_LOCUS], [pair("AAA", "CC")],
            TWO_LOCUS_CONFIG)["counts"])
        counts["placement_representations"] = 1
        self.assertIn("below the construction minimum",
                      representation.representation_violations(counts)[0])

    def test_version_two_reports_are_ignored(self):
        old = v2.evaluate([TRUTH], [inward()], Config())
        v2.validate(old)
        self.assertNotIn("placement_representations", old["counts"])
        self.assertEqual(
            representation.representation_violations(old["counts"]), ())

    def test_snapshot_boundary_rejects_a_forged_count(self):
        report = self.report(["ACGT" * 50], [pair("ACGT", "ACGT")],
                             CAP_CONFIG)
        stage._v3_paired_consistency_report(report)
        report["counts"]["placement_representations"] = 19
        with self.assertRaisesRegex(ValueError, "construction maximum"):
            stage._v3_paired_consistency_report(report)

    def test_publication_boundary_rejects_a_forged_count(self):
        b = base()
        pairs = [inward(), inward(fragment_start=40, fragment_end=60)]
        item = publication.make_v3_proof(
            b, "covered", v3.evaluate([TRUTH], pairs, Config()))
        publication.validate_v3(item, b, "covered")
        item["counts"]["placement_representations"] = 10 ** 9
        with self.assertRaisesRegex(ValueError, "construction maximum"):
            publication.validate_v3(item, b, "covered")


if __name__ == "__main__":
    unittest.main()
