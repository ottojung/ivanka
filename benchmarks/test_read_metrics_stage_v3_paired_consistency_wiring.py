"""Stage-policy v3 paired-consistency readback: opt-in, diagnostic only.

Locks the additive contract: the frozen v1 ``SNAPSHOT_KEYS`` and every v2
mapping stay byte-identical; v3 values appear only behind their own flag as
``v3_``-namespaced keys whose absent evidence is None, never zero. When both
versions are requested they must describe the same assembly. Synthetic
fixtures only; no patient reads.
"""
import unittest

from benchmarks import read_metrics_paired_consistency as paired
from benchmarks import read_metrics_paired_consistency_v3 as paired_v3
from benchmarks import read_metrics_stage_policy as stage
from benchmarks import read_metrics_wiring_fixtures as fixtures
from benchmarks.read_metrics_oracle import Config, evaluate

QUAL = "I"


class StageV3PairedConsistencyWiringTests(unittest.TestCase):
    def setUp(self):
        self.genome, self.cfg, self.pairs, self.v1 = fixtures.oracle_case(20261209)
        self.v2 = paired.evaluate([self.genome], self.pairs, self.cfg)
        paired.validate(self.v2)
        self.v3 = paired_v3.evaluate([self.genome], self.pairs, self.cfg)
        paired_v3.validate(self.v3)

    def record(self, v1=None, v2_paired="default", v3_paired="default"):
        if v1 is None:
            v1 = self.v1
        record = {"status": "measured", "report": v1}
        if v2_paired != "default":
            record["v2_paired_consistency"] = v2_paired
        elif self.v2 is not None:
            record["v2_paired_consistency"] = self.v2
        if v3_paired != "default":
            record["v3_paired_consistency"] = v3_paired
        elif self.v3 is not None:
            record["v3_paired_consistency"] = self.v3
        return record

    def stages(self, covered=None, uncovered=None):
        return {"covered": covered or self.record(),
                "uncovered": uncovered or self.record()}

    def test_present_v3_is_additive_and_namespaced(self):
        empty = paired_v3.evaluate([], self.pairs, self.cfg)
        stages = self.stages(covered=self.record(),
                             uncovered=self.record(v3_paired=empty))
        v1_only = stage.snapshot_values(stages)
        self.assertEqual(v1_only, stage.snapshot_values(stages))
        self.assertFalse(any("v3_" in key for key in v1_only))
        v2_only = stage.snapshot_values(
            stages, include_v2_paired_consistency=True)
        self.assertFalse(any("v3_" in key for key in v2_only))
        with_v3 = stage.snapshot_values(
            stages, include_v3_paired_consistency=True)
        self.assertEqual(
            with_v3,
            {**v1_only,
             "covered_v3_joint_placement_fraction": 1.0,
             "covered_v3_unique_placement_fraction": 1.0,
             "covered_v3_ambiguous_placement_fraction": 0.0,
             "covered_v3_mate_concordant_fraction": 1.0,
             "covered_v3_placement_representations": self.v3["counts"][
                 "placement_representations"],
             "uncovered_v3_joint_placement_fraction": 0.0,
             "uncovered_v3_unique_placement_fraction": 0.0,
             "uncovered_v3_ambiguous_placement_fraction": 0.0,
             "uncovered_v3_mate_concordant_fraction": 0.0,
             "uncovered_v3_placement_representations": 0},
        )
        both = stage.snapshot_values(
            self.stages(), include_v2=True,
            include_v2_paired_consistency=True,
            include_v3_paired_consistency=True)
        self.assertIn("covered_molecule_kmer_recall", both)
        self.assertIn("covered_joint_placement_fraction", both)
        self.assertIn("covered_v3_joint_placement_fraction", both)
        self.assertEqual(
            stage.v3_paired_consistency_snapshot_values(
                {"covered": self.v3, "uncovered": empty}),
            {key: with_v3[key] for key in with_v3 if "v3_" in key},
        )

    def test_absent_empty_and_no_reads(self):
        missing = self.stages(covered=self.record(v3_paired=None),
                              uncovered=self.record(v3_paired=None))
        values = stage.snapshot_values(
            missing, include_v3_paired_consistency=True)
        for prefix in stage.PRODUCTION_STAGES:
            for key in stage.V3_PAIRED_CONSISTENCY_SNAPSHOT_KEYS:
                self.assertIsNone(values[f"{prefix}_{key}"])
        # Empty assembly is a measured zero, not missing.
        empty = paired_v3.evaluate([], self.pairs, self.cfg)
        paired_v3.validate(empty)
        self.assertEqual(empty["status"], "measured")
        self.assertEqual(empty["values"]["joint_placement_fraction"], 0.0)
        # No reads is unavailable, never zero; the representation count is
        # a measured zero because no representation was enumerated.
        no_reads = paired_v3.evaluate([self.genome], [], self.cfg)
        paired_v3.validate(no_reads)
        self.assertEqual(no_reads["status"], "no_reads")
        for key in paired_v3.VALUES:
            self.assertIsNone(no_reads["values"][key])
        self.assertEqual(no_reads["counts"]["placement_representations"], 0)
        v1_no_reads = evaluate([self.genome], [], self.cfg)
        values = stage.snapshot_values(
            self.stages(covered=self.record(v1=v1_no_reads, v3_paired=no_reads),
                        uncovered=self.record(v1=v1_no_reads, v3_paired=no_reads)),
            include_v3_paired_consistency=True,
        )
        for prefix in stage.PRODUCTION_STAGES:
            self.assertIsNone(
                values[f"{prefix}_v3_joint_placement_fraction"])
            self.assertEqual(
                values[f"{prefix}_v3_placement_representations"], 0)

    def test_v3_refines_v2_on_the_multiplicity_fixture(self):
        # Recorded defect: one self-mirroring locus on TTACGTGG with mates
        # ACGT/ACGT and an exact 4 nt insert is two v2 representations of one
        # physical placement. v3 keeps the locus unique; joint and mate
        # concordance are unchanged.
        cfg = Config(insert_min=4, insert_max=4, adapter_trim_min=0)
        contigs = ["TTACGTGG"]
        pairs = [[("ACGT", QUAL * 4), ("ACGT", QUAL * 4)]]
        v1 = evaluate(contigs, pairs, cfg)
        v2 = paired.evaluate(contigs, pairs, cfg)
        v3 = paired_v3.evaluate(contigs, pairs, cfg)
        paired.validate(v2)
        paired_v3.validate(v3)
        self.assertEqual(v2["counts"]["ambiguous_pairs"], 1)
        self.assertEqual(v3["counts"]["ambiguous_pairs"], 0)
        self.assertEqual(v3["counts"]["unique_pairs"], 1)
        self.assertGreaterEqual(
            v3["counts"]["placement_representations"],
            sum(v3["counts"][key] for key in paired_v3.PLACEMENT_BUCKETS))
        record = {"status": "measured", "report": v1,
                  "v2_paired_consistency": v2,
                  "v3_paired_consistency": v3}
        values = stage.snapshot_values(
            {"covered": record, "uncovered": record},
            include_v2_paired_consistency=True,
            include_v3_paired_consistency=True)
        self.assertEqual(values["covered_joint_placement_fraction"], 1.0)
        self.assertEqual(values["covered_v3_joint_placement_fraction"], 1.0)
        self.assertEqual(
            values["covered_mate_concordant_fraction"],
            values["covered_v3_mate_concordant_fraction"])
        self.assertEqual(values["covered_unique_placement_fraction"], 0.0)
        self.assertEqual(values["covered_v3_unique_placement_fraction"], 1.0)
        self.assertEqual(values["covered_ambiguous_placement_fraction"], 1.0)
        self.assertEqual(values["covered_v3_ambiguous_placement_fraction"], 0.0)

    def test_cross_version_disagreement_fails_closed(self):
        # Both reports are individually valid, but they describe different
        # assemblies; combining them would silently mix evidence.
        empty = paired_v3.evaluate([], self.pairs, self.cfg)
        with self.assertRaises(ValueError):
            stage.snapshot_values(
                self.stages(covered=self.record(v2_paired=self.v2,
                                                v3_paired=empty),
                            uncovered=self.record(v2_paired=self.v2,
                                                  v3_paired=empty)),
                include_v2_paired_consistency=True,
                include_v3_paired_consistency=True)
        # Different denominators are refused as well.
        slim_v3 = paired_v3.evaluate([self.genome], self.pairs[:10], self.cfg)
        with self.assertRaises(ValueError):
            stage.snapshot_values(
                self.stages(covered=self.record(v2_paired=self.v2,
                                                v3_paired=slim_v3),
                            uncovered=self.record(v2_paired=self.v2,
                                                  v3_paired=slim_v3)),
                include_v2_paired_consistency=True,
                include_v3_paired_consistency=True)

    def test_old_mappings_remain_backward_compatible(self):
        self.assertEqual(
            set(stage.V3_PAIRED_CONSISTENCY_SNAPSHOT_KEYS),
            {f"v3_{key}" for key in paired_v3.VALUES}
            | {"v3_placement_representations"})
        self.assertFalse(set(stage.SNAPSHOT_KEYS)
                         & set(stage.V3_PAIRED_CONSISTENCY_SNAPSHOT_KEYS))
        self.assertFalse(set(stage.V2_PAIRED_CONSISTENCY_SNAPSHOT_KEYS)
                         & set(stage.V3_PAIRED_CONSISTENCY_SNAPSHOT_KEYS))
        old = self.stages(covered=self.record(v3_paired=None),
                          uncovered=self.record(v3_paired=None))
        legacy = stage.snapshot_values(old)
        self.assertFalse(any("v3_" in key for key in legacy))
        self.assertEqual(stage.snapshot_values(self.stages()), legacy)
        self.assertEqual(
            stage.snapshot_values(old, include_v2_paired_consistency=True),
            stage.snapshot_values(old, include_v2_paired_consistency=True),
        )

    def test_denominator_and_shape_fail_closed(self):
        slim = paired_v3.evaluate([self.genome], self.pairs[:10], self.cfg)
        with self.assertRaises(ValueError):
            stage.snapshot_values(
                self.stages(covered=self.record(v3_paired=slim),
                            uncovered=self.record(v3_paired=slim)),
                include_v3_paired_consistency=True,
            )
        with self.assertRaises(ValueError):
            stage.v3_paired_consistency_snapshot_values(
                {"covered": self.v3, "uncovered": slim})
        tampered = {**self.v3,
                    "values": {**self.v3["values"],
                               "joint_placement_fraction": 0.5}}
        with self.assertRaises(ValueError):
            stage.v3_paired_consistency_snapshot_values(
                {"covered": tampered, "uncovered": tampered})
        bad_config = {**self.v3,
                      "config": {**self.v3["config"], "k": 0}}
        with self.assertRaises(ValueError):
            stage.v3_paired_consistency_snapshot_values(
                {"covered": bad_config, "uncovered": bad_config})
        with self.assertRaises(ValueError):
            stage.v3_paired_consistency_snapshot_values(
                {"covered": {"status": "measured"}, "uncovered": None})
        with self.assertRaises(ValueError):
            stage.v3_paired_consistency_snapshot_values({"covered": None})
        with self.assertRaises(ValueError):
            stage.v3_paired_consistency_snapshot_values(
                {"covered": None, "uncovered": None, "native": None})
        legacy_unavailable = stage.snapshot_values(
            {"covered": {"status": "unavailable", "report": None,
                         "v3_paired_consistency": self.v3},
             "uncovered": {"status": "unavailable", "report": None}})
        self.assertTrue(all(value is None for value in legacy_unavailable.values()))
        with self.assertRaises(ValueError):
            stage.snapshot_values(
                {"covered": {"status": "unavailable", "report": None,
                             "v3_paired_consistency": self.v3},
                 "uncovered": {"status": "unavailable", "report": None}},
                include_v3_paired_consistency=True,
            )

    def test_relabelled_versions_are_rejected(self):
        fake_v3 = {**self.v2,
                   "schema": paired_v3.SCHEMA,
                   "policy": paired_v3.POLICY}
        with self.assertRaises(ValueError):
            stage.v3_paired_consistency_snapshot_values(
                {"covered": fake_v3, "uncovered": fake_v3})
        fake_v2 = {**self.v3,
                   "schema": paired.SCHEMA,
                   "policy": paired.POLICY}
        with self.assertRaises(ValueError):
            stage.v2_paired_consistency_snapshot_values(
                {"covered": fake_v2, "uncovered": fake_v2})

    def test_proof_payload_sampling_and_claims(self):
        proof = {
            "schema": "ivanka.final-consensus-paired-consistency-proof.v1",
            "policy": paired_v3.POLICY,
            "binding_sha256": "a" * 64,
            "implementation": {"probe": "b" * 64},
            "pairs": self.v3["counts"]["pairs"],
            "status": self.v3["status"],
            "counts": self.v3["counts"],
            "values": self.v3["values"],
        }
        mapped = stage.v3_paired_consistency_snapshot_values(
            {"covered": proof, "uncovered": proof})
        self.assertEqual(mapped["covered_v3_joint_placement_fraction"], 1.0)
        sampled = {**self.v3,
                   "sampling": {"method": "bottom-k",
                                "original_pair_count": 65}}
        stage.v3_paired_consistency_snapshot_values(
            {"covered": sampled, "uncovered": sampled})
        for bad in (
            {**self.v3,
             "sampling": {"method": "prefix", "original_pair_count": 65}},
            {**self.v3, "sampling": "nonsense"},
            {**self.v3, "qualification_claim": True},
            {**self.v3, "policy": "other-policy"},
            {**self.v3, "pairs": self.v3["counts"]["pairs"] + 1},
            {**self.v3, "config": {**self.v3["config"], "min_pairs": True}},
            {**self.v3, "config": {**self.v3["config"], "k": 7.0}},
        ):
            with self.assertRaises(ValueError):
                stage.v3_paired_consistency_snapshot_values(
                    {"covered": bad, "uncovered": bad})

    def test_v3_proof_family_payloads_are_read_back(self):
        from benchmarks.assembler_bench import paired_consistency as family
        from benchmarks.test_paired_consistency_publication import base
        from benchmarks.test_paired_consistency_v3_proof import (
            INDEXED_RESULT, RESULT, SEQ, PAIRS,
        )
        b = base()
        scalar_proof = family.make_v3_proof(b, "covered", RESULT)
        indexed_proof = family.make_v3_proof(
            b, "covered", INDEXED_RESULT, indexed_calculation=True)
        self.assertEqual(scalar_proof["schema"], family.V3_SCHEMA)
        self.assertEqual(indexed_proof["schema"], family.V3_INDEX_SCHEMA)
        expected = {}
        for prefix in stage.PRODUCTION_STAGES:
            for key in paired_v3.VALUES:
                expected[f"{prefix}_v3_{key}"] = RESULT["values"][key]
            expected[f"{prefix}_v3_placement_representations"] = (
                RESULT["counts"]["placement_representations"])
        mapped = []
        for item in (scalar_proof, indexed_proof):
            values = stage.v3_paired_consistency_snapshot_values(
                {"covered": item, "uncovered": item})
            self.assertEqual(values, expected)
            mapped.append(values)
        self.assertEqual(mapped[0], mapped[1])
        # The retained v2 proof of the same assembly cross-checks as the
        # documented refinement: same denominator and joint classes, unique
        # can only rise, ambiguous can only fall.
        v1_report = evaluate([SEQ], PAIRS, Config())
        v2_report = paired.evaluate([SEQ], PAIRS, Config())
        v2_proof = family.make_proof(b, "covered", v2_report)
        record = {"status": "measured", "report": v1_report,
                  "v2_paired_consistency": v2_proof,
                  "v3_paired_consistency": scalar_proof}
        values = stage.snapshot_values(
            {"covered": record, "uncovered": record},
            include_v2_paired_consistency=True,
            include_v3_paired_consistency=True)
        self.assertEqual(values["covered_v3_joint_placement_fraction"],
                         values["covered_joint_placement_fraction"])
        self.assertGreaterEqual(values["covered_v3_unique_placement_fraction"],
                                values["covered_unique_placement_fraction"])
        broken = {**scalar_proof,
                  "counts": {**scalar_proof["counts"], "unique_pairs": 0,
                             "ambiguous_pairs": 2, "placements_1": 0,
                             "placements_2": 2}}
        with self.assertRaises(ValueError):
            stage.snapshot_values(
                {"covered": {**record, "v3_paired_consistency": broken},
                 "uncovered": {**record, "v3_paired_consistency": broken}},
                include_v2_paired_consistency=True,
                include_v3_paired_consistency=True)

    def test_v3_indexed_report_maps_exactly_like_the_scalar_report(self):
        from benchmarks import read_metrics_paired_index_v3 as indexed_v3
        from benchmarks.test_paired_consistency_v3_proof import (
            INDEXED_RESULT, RESULT,
        )
        scalar_values = stage.v3_paired_consistency_snapshot_values(
            {"covered": RESULT, "uncovered": RESULT})
        indexed_values = stage.v3_paired_consistency_snapshot_values(
            {"covered": INDEXED_RESULT, "uncovered": INDEXED_RESULT})
        self.assertEqual(scalar_values, indexed_values)
        no_reads = paired_v3.evaluate([self.genome], [], self.cfg)
        indexed_no_reads = indexed_v3.evaluate([self.genome], [], self.cfg)
        self.assertEqual(no_reads, indexed_no_reads)
        values = stage.v3_paired_consistency_snapshot_values(
            {"covered": indexed_no_reads, "uncovered": indexed_no_reads})
        self.assertTrue(all(values[f"covered_v3_{key}"] is None
                            for key in paired_v3.VALUES))
        self.assertEqual(values["covered_v3_placement_representations"], 0)

    def test_native_readback(self):
        record = {"status": "measured", "report": self.v1,
                  "v2_paired_consistency": self.v2,
                  "v3_paired_consistency": self.v3}
        legacy = stage.native_diagnostic_values(record)
        self.assertFalse(any("v3_" in key for key in legacy))
        values = stage.native_diagnostic_values(
            record, reference_pairs=self.v1["counts"]["pairs"],
            include_v2_paired_consistency=True,
            include_v3_paired_consistency=True)
        self.assertEqual(values["native_v3_joint_placement_fraction"], 1.0)
        self.assertEqual(
            values["native_v3_placement_representations"],
            self.v3["counts"]["placement_representations"])
        absent = stage.native_diagnostic_values(
            {"status": "measured", "report": self.v1},
            include_v3_paired_consistency=True)
        for key in stage.V3_PAIRED_CONSISTENCY_SNAPSHOT_KEYS:
            self.assertIsNone(absent[f"native_{key}"])
        unavailable = stage.native_diagnostic_values(
            {"status": "unavailable", "report": None},
            include_v3_paired_consistency=True)
        for key in stage.V3_PAIRED_CONSISTENCY_SNAPSHOT_KEYS:
            self.assertIsNone(unavailable[f"native_{key}"])
        with self.assertRaises(ValueError):
            stage.native_diagnostic_values(
                {"status": "unavailable", "report": None,
                 "v3_paired_consistency": self.v3},
                include_v3_paired_consistency=True)
        with self.assertRaises(ValueError):
            stage.native_diagnostic_values(
                record, reference_pairs=self.v1["counts"]["pairs"] + 1,
                include_v3_paired_consistency=True)
        empty = paired_v3.evaluate([], self.pairs, self.cfg)
        with self.assertRaises(ValueError):
            stage.native_diagnostic_values(
                {**record, "v3_paired_consistency": empty},
                include_v2_paired_consistency=True,
                include_v3_paired_consistency=True)


if __name__ == "__main__":
    unittest.main()
