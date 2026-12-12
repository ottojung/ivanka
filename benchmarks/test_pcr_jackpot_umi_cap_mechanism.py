"""Trace-classification and decision tests for the seed-1082 mechanism run."""
import unittest

from benchmarks.expanded import pcr_jackpot_umi_cap_mechanism as mechanism


def record(site="seed", reads=100, molecules=2, coordinates=2, maxcopies=40):
    return {"site": site, "label": "", "reads": reads, "entries": 1,
            "molecules": molecules, "coordinates": coordinates,
            "maxcopies": maxcopies, "groups": ""}


class ClassificationTests(unittest.TestCase):
    def test_primary_class_priority(self):
        self.assertEqual(mechanism.primary_class(
            record(maxcopies=65, molecules=1)), "cap")
        self.assertEqual(mechanism.primary_class(
            record(molecules=1, coordinates=1)), "single")
        self.assertEqual(mechanism.primary_class(
            record(molecules=2, coordinates=1)), "coord")
        self.assertEqual(mechanism.primary_class(record()), "multi")

    def test_classify_separates_solid_seed_records(self):
        rows = [record(reads=100, molecules=1),
                record(reads=15, molecules=2, coordinates=1),
                record(reads=14, molecules=1),
                record(site="ext", reads=2, molecules=1, coordinates=1)]
        result = mechanism.classify(rows)
        self.assertEqual(result["seed_solid"]["total"], 2)
        self.assertEqual(result["seed_solid"]["single"], 1)
        self.assertEqual(result["seed_solid"]["coord"], 1)
        self.assertEqual(result["seed_low"]["total"], 1)
        self.assertEqual(result["ext"]["total"], 1)

    def test_structural_rule_rejects_cap_overflow(self):
        self.assertTrue(mechanism.structural_ok(
            mechanism.classify([record(molecules=1)])))
        self.assertFalse(mechanism.structural_ok(
            mechanism.classify([record(maxcopies=65)])))
        self.assertFalse(mechanism.structural_ok(mechanism.classify([])))

    def test_rotation_offset_finds_a_cyclic_prefix(self):
        reference = "ACGTTGCAAGTCCTAGGATCCGATTAACCGG"
        rotated = reference[17:] + reference[:17]
        self.assertEqual(mechanism.rotation_offset(reference, rotated), 17)
        self.assertIsNone(mechanism.rotation_offset(reference, "TTTT"))

    def test_decide_names_every_failure(self):
        base = {"v1_identity": True, "v2_classification": True,
                "v3_cap_invariance": True, "v4_content_equivalence": True,
                "v5_replication": True}
        self.assertEqual(mechanism.decide(base), (True, []))
        failed = dict(base, v3_cap_invariance=False, v5_replication=False)
        self.assertEqual(mechanism.decide(failed), (
            False, ["v3-k-cap-score-differs",
                    "v5-replication-classification-failed"]))

    def test_declared_seeds_are_fresh_and_disjoint(self):
        self.assertTrue(set(mechanism.FRESH_SEEDS).isdisjoint(
            mechanism.KNOWN_SEEDS))
        self.assertGreaterEqual(min(mechanism.FRESH_SEEDS), 1104)
        self.assertEqual(mechanism.TRACE_CAP, 64)


if __name__ == "__main__":
    unittest.main()
