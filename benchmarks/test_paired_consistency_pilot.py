"""Deterministic fixtures for the paired-consistency v2/v3 pilot comparison."""
from copy import deepcopy
import json
import random
import tempfile
import unittest

from benchmarks import read_metrics_paired_consistency as v2
from benchmarks import read_metrics_paired_consistency_v3 as v3
from benchmarks.assembler_bench import paired_consistency as e
from benchmarks.assembler_bench import paired_consistency_pilot as pilot
from benchmarks.read_metrics_oracle import Config, rc
from benchmarks.test_paired_consistency_publication import base, report


def sha_pair(left, right):
    return ((left, "I" * len(left)), (right, "I" * len(right)))


def base_with_pairs(count, tool="ivanka"):
    """A signed base proof whose common sample has exactly ``count`` pairs."""
    item = deepcopy(base(tool=tool))
    item["sampling"]["sampled_pairs"] = count
    item["sampling"]["original_pair_count"] = count
    for stage in ("covered", "uncovered"):
        if item["stages"][stage]["status"] == "measured":
            item["stages"][stage]["counts"]["pairs"] = count
    return item


def mirror_case():
    """One fragment whose two strand representations are one physical locus.

    The assembly is 200 nt; the middle 100 nt are self-reverse-complementary,
    so the interval [50, 150) is its own mirror and a 100 nt inward fragment
    inside it is seen once from each strand view. Version 2 counts two
    placements, version 3 counts one physical placement with two
    representations.
    """
    rng = random.Random(20261213)
    half = "".join(rng.choice("ACGT") for _ in range(50))
    core = half + rc(half)
    flank_left = "".join(rng.choice("ACGT") for _ in range(50))
    flank_right = "".join(rng.choice("ACGT") for _ in range(50))
    assembly = flank_left + core + flank_right
    pair = sha_pair(core[:4], rc(core[-4:]))
    return assembly, [pair]


def ordinary_case():
    rng = random.Random(20261214)
    assembly = "".join(rng.choice("ACGT") for _ in range(400))
    pairs = [sha_pair(assembly[10:40], rc(assembly[120:150])),
             sha_pair(assembly[200:230], rc(assembly[330:360]))]
    return assembly, pairs


class PairComparisonTests(unittest.TestCase):
    def test_mirrored_representation_moves_ambiguous_to_unique(self):
        assembly, pairs = mirror_case()
        old = v2.evaluate([assembly], pairs, Config())
        new = v3.evaluate([assembly], pairs, Config())
        self.assertEqual(old["counts"]["placements_2"], 1)
        self.assertEqual(new["counts"]["placements_1"], 1)
        item = pilot.compare_stage("covered", old, new)
        self.assertEqual(item["values"]["unique_placement_fraction"],
                         {"v2": 0.0, "v3": 1.0})
        self.assertEqual(item["values"]["ambiguous_placement_fraction"],
                         {"v2": 1.0, "v3": 0.0})
        for key in ("joint_placement_fraction", "mate_concordant_fraction"):
            self.assertEqual(item["values"][key]["v2"], item["values"][key]["v3"])
        self.assertIn("placements_2", item["moved_counts"])
        self.assertIn("placements_1", item["moved_counts"])
        self.assertEqual(item["v3_only_counts"], {"placement_representations": 2})
        self.assertEqual(item["v2_only_counts"], [])
        self.assertEqual(item["pairs"], 1)

    def test_ordinary_case_keeps_every_shared_count(self):
        assembly, pairs = ordinary_case()
        old = v2.evaluate([assembly], pairs, Config())
        new = v3.evaluate([assembly], pairs, Config())
        item = pilot.compare_stage("covered", old, new)
        self.assertEqual(item["moved_counts"], [])
        self.assertEqual(item["v2_only_counts"], [])
        self.assertEqual(set(item["v3_only_counts"]), {"placement_representations"})
        for key, values in item["values"].items():
            self.assertEqual(values["v2"], values["v3"], key)

    def test_non_refinement_is_refused(self):
        assembly, pairs = mirror_case()
        old = v2.evaluate([assembly], pairs, Config())
        new = deepcopy(v3.evaluate([assembly], pairs, Config()))
        new["counts"]["ambiguous_pairs"] = old["counts"]["ambiguous_pairs"] + 1
        with self.assertRaises(ValueError):
            pilot.compare_stage("covered", old, new)
        new = deepcopy(v3.evaluate([assembly], pairs, Config()))
        new["values"]["joint_placement_fraction"] = 0.5
        with self.assertRaises(ValueError):
            pilot.compare_stage("covered", old, new)


class CacheComparisonTests(unittest.TestCase):
    def setUp(self):
        self.b = base_with_pairs(2)
        self.assembly, self.pairs = ordinary_case()
        self.result_v2 = v2.evaluate([self.assembly], self.pairs, Config())
        self.result_v3 = v3.evaluate([self.assembly], self.pairs, Config())
        self.tmp = tempfile.TemporaryDirectory(prefix="paired-pilot-test-")
        self.addCleanup(self.tmp.cleanup)

    def cache(self, name, revision):
        from pathlib import Path
        return e.Cache(Path(self.tmp.name) / name, revision=revision)

    def test_round_trip_and_missing_are_distinct(self):
        old_store = self.cache("old", "v2")
        new_store = self.cache("new", "v3")
        old_store.put(self.b, "covered", e.make_proof(self.b, "covered", self.result_v2))
        summary = pilot.compare_base(e.Cache(old_store.root, readonly=True, revision="v2"),
                                     e.Cache(new_store.root, readonly=True, revision="v3"),
                                     self.b)
        self.assertFalse(summary["complete"])
        self.assertFalse(summary["stages"]["covered"]["complete"])
        self.assertTrue(summary["stages"]["covered"]["v2_present"])
        self.assertFalse(summary["stages"]["covered"]["v3_present"])
        self.assertNotIn("values", summary["stages"]["covered"])
        # The uncovered stage is measured by the base proof too, both absent.
        self.assertFalse(summary["stages"]["uncovered"]["v2_present"])
        self.assertFalse(summary["stages"]["uncovered"]["v3_present"])

        new_store.put(self.b, "covered", e.make_v3_proof(self.b, "covered", self.result_v3))
        summary = pilot.compare_base(e.Cache(old_store.root, readonly=True, revision="v2"),
                                     e.Cache(new_store.root, readonly=True, revision="v3"),
                                     self.b)
        stage = summary["stages"]["covered"]
        self.assertTrue(stage["complete"])
        self.assertEqual(stage["moved_counts"], [])
        self.assertEqual(set(stage["v3_only_counts"]), {"placement_representations"})
        self.assertEqual(summary["sampling"]["sampled_pairs"], 2)
        self.assertEqual((summary["cohort"], summary["alias"], summary["tool"]),
                         ("real", "R001", "ivanka"))

    def test_wrong_revision_or_writable_cache_is_refused(self):
        store = self.cache("one", "v2")
        with self.assertRaises(ValueError):
            pilot.compare_base(store, store, self.b)
        with self.assertRaises(ValueError):
            pilot.compare_base(e.Cache(store.root, readonly=True, revision="v2"),
                               e.Cache(store.root, readonly=True, revision="v2"), self.b)

    def test_arm_selection_filters_and_rejects_duplicates(self):
        signed = report(self.b)
        bases = pilot.arm_bases(signed, cohort="real", aliases=("R001",),
                                tools=("ivanka",))
        self.assertEqual(len(bases), 1)
        self.assertEqual(pilot.arm_bases(signed, cohort="synthetic"), [])
        self.assertEqual(pilot.arm_bases(signed, aliases=("R002",)), [])
        doubled = deepcopy(signed)
        doubled["runs"].append(deepcopy(doubled["runs"][0]))
        with self.assertRaises(ValueError):
            pilot.arm_bases(doubled)

    def test_output_carries_no_sequence_or_path(self):
        old_store = self.cache("old", "v2")
        new_store = self.cache("new", "v3")
        old_store.put(self.b, "covered", e.make_proof(self.b, "covered", self.result_v2))
        new_store.put(self.b, "covered", e.make_v3_proof(self.b, "covered", self.result_v3))
        document = pilot.run(report(self.b), "0" * 40,
                             e.Cache(old_store.root, readonly=True, revision="v2"),
                             e.Cache(new_store.root, readonly=True, revision="v3"),
                             cohort="real", aliases=("R001",), tools=("ivanka",))
        text = json.dumps(document)
        self.assertNotIn(self.assembly, text)
        for mate in {m for pair in self.pairs for m, _ in pair}:
            self.assertNotIn(mate, text)
        self.assertNotIn(self.tmp.name, text)


if __name__ == "__main__":
    unittest.main()
