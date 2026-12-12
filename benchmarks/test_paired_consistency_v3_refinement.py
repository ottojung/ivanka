"""Deterministic contract for the shared v2/v3 paired-consistency refinement.

Version 3 only collapses mirrored strand representations of one physical
placement.  The stage-policy snapshot readback and the publication projection
must therefore accept and reject exactly the same evidence pairs: identical
sampled pairs, molecule identity, ambiguity classification, joint classes,
mate concordance, unplaced reason classes and joint/mate fractions, with
unique placements only rising and ambiguous placements only falling.

Test-only: no evaluator, schema, threshold, gate, ranking, default, composite,
MiCall artifact or qualification policy changes.
"""
from copy import deepcopy
import unittest

from benchmarks import read_metrics_paired_consistency as v2
from benchmarks import read_metrics_paired_consistency_v3 as v3
from benchmarks import read_metrics_paired_refinement as refinement
from benchmarks import read_metrics_stage_policy as stage
from benchmarks.assembler_bench import paired_consistency as publication
from benchmarks.read_metrics_oracle import Config

QUAL = "I"
PAIR = (("ACGTACGTACGTACGTACGTACGTACGTACGT", QUAL * 32),
        ("ACGTACGTACGTACGTACGTACGTACGTACGT", QUAL * 32))
CONTIG = "ACGT" * 200


def _reports(contigs, v2_pairs, v3_pairs, cfg=Config()):
    old = v2.evaluate(contigs, v2_pairs, cfg)
    new = v3.evaluate(contigs, v3_pairs, cfg)
    v2.validate(old)
    v3.validate(new)
    return old, new


def _stage(old, new):
    stage._require_paired_v3_refines_v2("covered", old, new)


def _publication(old, new):
    publication._require_v3_refines_v2("covered", old, new)


def _both():
    """Return both checkers for one evidence pair, with readable labels."""
    return (("stage", _stage), ("publication", _publication))


class PairedRefinementContractTests(unittest.TestCase):
    def test_shared_counts_are_everything_but_the_documented_exception(self):
        self.assertEqual(
            set(refinement.SHARED_COUNTS),
            set(v2.COUNT_FIELDS) - {
                "unique_pairs", "ambiguous_pairs", "placements_1",
                "placements_2", "placements_3_4", "placements_5_8",
                "placements_9_plus"})
        self.assertEqual(set(refinement.SHARED_VALUES),
                         {"joint_placement_fraction",
                          "mate_concordant_fraction"})

    def test_mirrored_representation_collapse_is_accepted(self):
        # TTACGTGG with ACGT/ACGT and an exact 4 nt insert is one physical
        # locus represented twice in v2. Version 3 makes it unique; every
        # shared count and the joint/mate fractions stay identical.
        cfg = Config(insert_min=4, insert_max=4, adapter_trim_min=0)
        contigs = ["TTACGTGG"]
        pairs = [[("ACGT", QUAL * 4), ("ACGT", QUAL * 4)]]
        old, new = _reports(contigs, pairs, pairs, cfg)
        self.assertEqual(old["counts"]["ambiguous_pairs"], 1)
        self.assertEqual(new["counts"]["ambiguous_pairs"], 0)
        self.assertEqual(new["counts"]["unique_pairs"], 1)
        # Two strand representations were enumerated for one physical locus,
        # so the representation count exceeds the v3 bucket total by one.
        self.assertEqual(
            new["counts"]["placement_representations"]
            - sum(new["counts"][key] for key in v3.PLACEMENT_BUCKETS), 1)
        for name, check in _both():
            with self.subTest(layer=name):
                check(old, new)

    def test_different_raw_pair_sample_is_refused(self):
        # A duplicate pair leaves the distinct-molecule denominator and every
        # joint class unchanged, but it is a different sampled-pair set.
        old, new = _reports([CONTIG], [PAIR, PAIR], [PAIR])
        self.assertEqual(old["counts"]["distinct_molecules"],
                         new["counts"]["distinct_molecules"])
        self.assertNotEqual(old["counts"]["pairs"], new["counts"]["pairs"])
        for name, check in _both():
            with self.subTest(layer=name):
                with self.assertRaisesRegex(ValueError, "pairs"):
                    check(old, new)

    def test_different_unplaced_reason_class_is_refused(self):
        # One ambiguous-base pair and one pair with no mate occurrences have
        # the same denominator and the same (zero) placed, mate, unique and
        # ambiguous counts, but they are not the same evidence.
        ambiguous = ((("NACGT"), QUAL * 5), ("ACGT", QUAL * 4))
        no_mate = (("TTTTTTTT", QUAL * 8), ("CCCCCCCC", QUAL * 8))
        old, new = _reports([CONTIG], [ambiguous], [no_mate])
        self.assertEqual(old["counts"]["pairs"], new["counts"]["pairs"])
        self.assertEqual(old["counts"]["distinct_molecules"],
                         new["counts"]["distinct_molecules"])
        self.assertEqual(old["counts"]["placed_pairs"],
                         new["counts"]["placed_pairs"])
        self.assertEqual(old["counts"]["ambiguous_pair_bases"], 1)
        self.assertEqual(new["counts"]["ambiguous_pair_bases"], 0)
        self.assertEqual(old["counts"]["no_mate_pairs"], 0)
        self.assertEqual(new["counts"]["no_mate_pairs"], 1)
        for name, check in _both():
            with self.subTest(layer=name):
                with self.assertRaisesRegex(ValueError, "ambiguous_pair_bases"):
                    check(old, new)

    def test_every_shared_count_mutation_is_refused_by_both_layers(self):
        cfg = Config(insert_min=4, insert_max=4, adapter_trim_min=0)
        contigs = ["TTACGTGG"]
        pairs = [[("ACGT", QUAL * 4), ("ACGT", QUAL * 4)]]
        old, new = _reports(contigs, pairs, pairs, cfg)
        for key in refinement.SHARED_COUNTS:
            broken = deepcopy(new)
            broken["counts"][key] += 1
            for name, check in _both():
                with self.subTest(key=key, layer=name):
                    with self.assertRaises(ValueError):
                        check(old, broken)

    def test_version_specific_counts_alone_are_accepted(self):
        cfg = Config(insert_min=4, insert_max=4, adapter_trim_min=0)
        contigs = ["TTACGTGG"]
        pairs = [[("ACGT", QUAL * 4), ("ACGT", QUAL * 4)]]
        old, new = _reports(contigs, pairs, pairs, cfg)
        # The buckets and representation count are exactly what version 3
        # is allowed to move; unique/ambiguous may only move in that direction.
        changed = deepcopy(new)
        changed["counts"]["placement_representations"] += 7
        for name, check in _both():
            with self.subTest(layer=name):
                check(old, changed)

    def test_unique_can_only_rise_and_ambiguous_only_fall(self):
        cfg = Config(insert_min=4, insert_max=4, adapter_trim_min=0)
        contigs = ["TTACGTGG"]
        pairs = [[("ACGT", QUAL * 4), ("ACGT", QUAL * 4)]]
        old, new = _reports(contigs, pairs, pairs, cfg)
        lost = deepcopy(new)
        lost["counts"]["unique_pairs"] = old["counts"]["unique_pairs"] - 1
        gained = deepcopy(new)
        gained["counts"]["ambiguous_pairs"] = old["counts"]["ambiguous_pairs"] + 1
        for name, check in _both():
            with self.subTest(layer=name):
                with self.assertRaises(ValueError):
                    check(old, lost)
                with self.assertRaises(ValueError):
                    check(old, gained)

    def test_shared_value_change_is_refused_by_both_layers(self):
        cfg = Config(insert_min=4, insert_max=4, adapter_trim_min=0)
        contigs = ["TTACGTGG"]
        pairs = [[("ACGT", QUAL * 4), ("ACGT", QUAL * 4)]]
        old, new = _reports(contigs, pairs, pairs, cfg)
        for key in refinement.SHARED_VALUES:
            broken = deepcopy(new)
            broken["values"][key] = 0.25
            for name, check in _both():
                with self.subTest(key=key, layer=name):
                    with self.assertRaisesRegex(ValueError, key):
                        check(old, broken)


if __name__ == "__main__":
    unittest.main()
