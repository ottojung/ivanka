"""Version 3 proof family is additive; the version 2 family stays immutable.

The version 2 schemas, science pins and proof bytes remain exactly as
retained evidence expects. Version 3 gets its own namespaced schemas and
science map, including the exact indexed arithmetic, so a version 2 proof can
never be relabelled as version 3 (or the reverse) and an indexed proof can
never claim the scalar implementation.
"""
import hashlib
from pathlib import Path
import random
import unittest

from benchmarks import read_metrics_paired_consistency as v2
from benchmarks import read_metrics_paired_consistency_v3 as v3
from benchmarks import read_metrics_paired_index_v3 as index_v3
from benchmarks.assembler_bench import paired_consistency as e
from benchmarks.read_metrics_oracle import Config, rc
from benchmarks.test_paired_consistency_publication import base, proof

SEQ = "".join(random.Random(20261211).choices("ACGT", k=300))
PAIRS = [
    ((SEQ[:20], "I" * 20), (rc(SEQ[120:140]), "I" * 20)),
    ((SEQ[40:60], "I" * 20), (rc(SEQ[160:180]), "I" * 20)),
]
RESULT = v3.evaluate([SEQ], PAIRS, Config())
INDEXED_RESULT = index_v3.evaluate([SEQ], PAIRS, Config())


def sha(module):
    return hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest()


class VersionThreeProofFamilyTests(unittest.TestCase):
    def setUp(self):
        self.b = base()

    def test_science_pins_match_current_modules_and_keep_v2(self):
        self.assertEqual(
            e.V3_SCIENCE["benchmarks.read_metrics_paired_consistency"],
            e.SCIENCE["benchmarks.read_metrics_paired_consistency"])
        self.assertEqual(
            e.V3_SCIENCE["benchmarks.read_metrics_paired_consistency_v3"],
            sha(v3))
        self.assertEqual(
            e.V3_INDEX_SCIENCE["benchmarks.read_metrics_paired_index"],
            e.INDEX_SCIENCE["benchmarks.read_metrics_paired_index"])
        self.assertEqual(
            e.V3_INDEX_SCIENCE["benchmarks.read_metrics_paired_index_v3"],
            sha(index_v3))
        self.assertEqual(
            e.V3_INDEX_SCIENCE["benchmarks.read_metrics_paired_consistency_v3"],
            sha(v3))
        e.verify_v3_implementation()
        # The retained version 2 family still verifies unchanged.
        e.verify_implementation()

    def test_scalar_proof_round_trip(self):
        item = e.make_v3_proof(self.b, "covered", RESULT)
        self.assertEqual(item["schema"], e.V3_SCHEMA)
        self.assertEqual(item["implementation"], e.V3_SCIENCE)
        self.assertEqual(item["policy"], v3.POLICY)
        self.assertEqual(e.validate_v3(item, self.b, "covered"),
                         RESULT["values"])

    def test_indexed_proof_round_trip(self):
        item = e.make_v3_proof(self.b, "covered", INDEXED_RESULT,
                              indexed_calculation=True)
        self.assertEqual(item["schema"], e.V3_INDEX_SCHEMA)
        self.assertEqual(item["implementation"], e.V3_INDEX_SCIENCE)
        self.assertEqual(item["counts"], RESULT["counts"])
        self.assertEqual(e.validate_v3(item, self.b, "covered"),
                         RESULT["values"])

    def test_v2_family_is_unchanged(self):
        item = proof(self.b)
        e.validate(item, self.b, "covered")
        self.assertEqual(e.SCHEMA,
                         "ivanka.final-consensus-paired-consistency-proof.v1")
        self.assertEqual(
            e.INDEX_SCHEMA,
            "ivanka.final-consensus-paired-consistency-indexed-proof.v1")
        e.verify_implementation()

    def test_proof_versions_are_not_interchangeable(self):
        old = proof(self.b)
        new = e.make_v3_proof(self.b, "covered", RESULT)
        indexed = e.make_v3_proof(self.b, "covered", INDEXED_RESULT,
                                 indexed_calculation=True)
        for bad in (new, indexed):
            with self.assertRaises(ValueError):
                e.validate(bad, self.b, "covered")
        with self.assertRaises(ValueError):
            e.validate_v3(old, self.b, "covered")
        with self.assertRaises(ValueError):
            e.validate_v3({**new, "schema": e.SCHEMA}, self.b, "covered")
        with self.assertRaises(ValueError):
            e.validate_v3({**new, "implementation": e.V3_INDEX_SCIENCE},
                          self.b, "covered")
        with self.assertRaises(ValueError):
            e.validate_v3({**indexed, "implementation": e.V3_SCIENCE},
                          self.b, "covered")

    def test_v3_binding_is_stage_specific(self):
        item = e.make_v3_proof(self.b, "covered", RESULT)
        with self.assertRaises(ValueError):
            e.validate_v3(item, self.b, "uncovered")

    def test_tampered_v3_payloads_fail_closed(self):
        item = e.make_v3_proof(self.b, "covered", RESULT)
        for bad in (
            {"pairs": True},
            {"pairs": 1},
            {"status": "no_reads"},
            {"counts": {**item["counts"], "placed_pairs": 1}},
            {"counts": {**item["counts"], "placement_representations": 0}},
            {"values": {**item["values"], "joint_placement_fraction": 0.0}},
            {"policy": v2.POLICY},
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                e.validate_v3({**item, **bad}, self.b, "covered")


if __name__ == "__main__":
    unittest.main()
