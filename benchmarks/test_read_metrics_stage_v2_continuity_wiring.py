"""Stage-policy v2 continuity snapshot extension: promoted diagnostics.

Locks the additive contract only: the frozen v1 ``SNAPSHOT_KEYS``, the v2
k-mer mapping and the publication proof schema are untouched; read-supported
continuity values appear as opt-in v2 keys whose absent evidence is None,
never zero. Synthetic fixtures only; no patient reads.
"""
import unittest
from pathlib import Path

from benchmarks import read_metrics_continuity as continuity
from benchmarks import read_metrics_stage_policy as stage
from benchmarks import read_metrics_wiring_fixtures as fixtures
from benchmarks.assembler_bench import metric_catalog_continuity as continuity_catalog
from benchmarks.assembler_bench import read_metrics_sidecar as sidecar
from benchmarks.read_metrics_oracle import Config, evaluate, rc

SITE = Path(__file__).resolve().parents[1] / "site" / "bench"
QUAL = "I"
FOREIGN = "TTTT" * 20


class StageV2ContinuityWiringTests(unittest.TestCase):
    def setUp(self):
        self.genome, self.cfg, self.pairs, self.v1 = fixtures.oracle_case(20261208)
        self.v2 = continuity.evaluate([self.genome], self.pairs, self.cfg)
        continuity.validate(self.v2)

    def record(self, v1=None, v2_continuity="default"):
        if v1 is None:
            v1 = self.v1
        record = {"status": "measured", "report": v1}
        if v2_continuity != "default":
            record["v2_continuity"] = v2_continuity
        elif self.v2 is not None:
            record["v2_continuity"] = self.v2
        return record

    def stages(self, covered=None, uncovered=None):
        return {"covered": covered or self.record(),
                "uncovered": uncovered or self.record()}

    def test_present_continuity_is_additive(self):
        empty = continuity.evaluate([], self.pairs, self.cfg)
        stages = self.stages(covered=self.record(),
                             uncovered=self.record(v2_continuity=empty))
        v1_only = stage.snapshot_values(stages)
        # The default mapping stays byte-identical even when continuity
        # evidence is present on the record.
        self.assertEqual(v1_only, stage.snapshot_values(stages))
        self.assertNotIn("covered_nonredundant_supported_nt", v1_only)
        # The v2 k-mer mapping is untouched by continuity evidence.
        kmer_only = stage.snapshot_values(stages, include_v2=True)
        self.assertNotIn("covered_nonredundant_supported_nt", kmer_only)
        with_continuity = stage.snapshot_values(
            stages, include_v2_continuity=True)
        self.assertEqual(
            with_continuity,
            {**v1_only,
             "covered_nonredundant_supported_nt": 80,
             "covered_longest_supported_segment_nt": 80,
             "covered_assembly_supported_fraction": 1.0,
             "covered_read_word_covered_fraction": 1.0,
             "covered_junction_supported_fraction": 1.0,
             "uncovered_nonredundant_supported_nt": 0,
             "uncovered_longest_supported_segment_nt": 0,
             "uncovered_assembly_supported_fraction": None,
             "uncovered_read_word_covered_fraction": 0.0,
             "uncovered_junction_supported_fraction": None},
        )
        # Stage attribution is real, not one shared record reused twice.
        self.assertNotEqual(
            with_continuity["covered_nonredundant_supported_nt"],
            with_continuity["uncovered_nonredundant_supported_nt"])
        self.assertEqual(
            stage.v2_continuity_snapshot_values(
                {"covered": self.v2, "uncovered": empty}),
            {"covered_nonredundant_supported_nt": 80,
             "covered_longest_supported_segment_nt": 80,
             "covered_assembly_supported_fraction": 1.0,
             "covered_read_word_covered_fraction": 1.0,
             "covered_junction_supported_fraction": 1.0,
             "uncovered_nonredundant_supported_nt": 0,
             "uncovered_longest_supported_segment_nt": 0,
             "uncovered_assembly_supported_fraction": None,
             "uncovered_read_word_covered_fraction": 0.0,
             "uncovered_junction_supported_fraction": None},
        )
        # Both v2 extensions compose on one record.
        both = stage.snapshot_values(
            self.stages(), include_v2=True, include_v2_continuity=True)
        self.assertIn("covered_molecule_kmer_recall", both)
        self.assertIn("covered_nonredundant_supported_nt", both)
        self.assertEqual(both["covered_nonredundant_supported_nt"], 80)

    def test_absent_empty_and_no_reads(self):
        missing = self.stages(covered=self.record(v2_continuity=None),
                              uncovered=self.record(v2_continuity=None))
        values = stage.snapshot_values(missing, include_v2_continuity=True)
        for prefix in stage.PRODUCTION_STAGES:
            for key in stage.V2_CONTINUITY_SNAPSHOT_KEYS:
                self.assertIsNone(values[f"{prefix}_{key}"])
        # An empty assembly is a measured zero for lengths, missing for the
        # empty assembly denominator, never a silent absence.
        empty = continuity.evaluate([], self.pairs, self.cfg)
        continuity.validate(empty)
        self.assertEqual(empty["values"]["nonredundant_supported_nt"], 0)
        self.assertEqual(empty["values"]["longest_supported_segment_nt"], 0)
        self.assertIsNone(empty["values"]["assembly_supported_fraction"])
        self.assertEqual(empty["values"]["read_word_covered_fraction"], 0.0)
        # No reads is unavailable, never zero, for every value.
        no_reads = continuity.evaluate([self.genome], [], self.cfg)
        continuity.validate(no_reads)
        self.assertEqual(no_reads["status"], "no_reads")
        for key in stage.V2_CONTINUITY_SNAPSHOT_KEYS:
            self.assertIsNone(no_reads["values"][key])
        v1_no_reads = evaluate([self.genome], [], self.cfg)
        values = stage.snapshot_values(
            self.stages(covered=self.record(v1=v1_no_reads,
                                            v2_continuity=no_reads),
                        uncovered=self.record(v1=v1_no_reads,
                                              v2_continuity=no_reads)),
            include_v2_continuity=True,
        )
        for prefix in stage.PRODUCTION_STAGES:
            for key in stage.V2_CONTINUITY_SNAPSHOT_KEYS:
                self.assertIsNone(values[f"{prefix}_{key}"])
        none_vals = stage.v2_continuity_snapshot_values(
            {"covered": None, "uncovered": None})
        for prefix in stage.PRODUCTION_STAGES:
            for key in stage.V2_CONTINUITY_SNAPSHOT_KEYS:
                self.assertIsNone(none_vals[f"{prefix}_{key}"])

    def test_ambiguous_and_unusable_inputs(self):
        ambiguous = continuity.evaluate(["N" * 40], self.pairs, self.cfg)
        continuity.validate(ambiguous)
        self.assertGreater(
            ambiguous["counts"]["assembly_ambiguous_windows"], 0)
        self.assertEqual(
            ambiguous["values"]["nonredundant_supported_nt"], 0)
        # Ambiguous assembly windows contribute no ACGT k-mers, so the
        # assembly denominator is missing (None), not a measured zero.
        self.assertIsNone(
            ambiguous["values"]["assembly_supported_fraction"])
        values = stage.snapshot_values(
            self.stages(covered=self.record(v2_continuity=ambiguous),
                        uncovered=self.record(v2_continuity=ambiguous)),
            include_v2_continuity=True,
        )
        self.assertEqual(values["covered_nonredundant_supported_nt"], 0)
        self.assertIsNone(values["covered_assembly_supported_fraction"])
        # Reads with no usable ACGT window are missing evidence, not absence.
        n_pairs = [(("N" * 10, QUAL * 10), ("N" * 10, QUAL * 10))] * 5
        no_words = continuity.evaluate([self.genome], n_pairs, self.cfg)
        continuity.validate(no_words)
        self.assertEqual(no_words["status"], "no_usable_reads")
        for key in stage.V2_CONTINUITY_SNAPSHOT_KEYS:
            self.assertIsNone(no_words["values"][key])

    def test_substitution_deletion_and_false_join(self):
        base = self.v2["values"]["nonredundant_supported_nt"]
        sub = self.genome[:40] + ("A" if self.genome[40] != "A" else "C")
        sub += self.genome[41:]
        sub_report = continuity.evaluate([sub], self.pairs, self.cfg)
        continuity.validate(sub_report)
        sub_vals = stage.v2_continuity_snapshot_values(
            {"covered": sub_report, "uncovered": sub_report})
        # One substitution breaks the run: longest drops, total drops.
        self.assertLess(sub_vals["covered_nonredundant_supported_nt"], base)
        self.assertLess(sub_vals["covered_longest_supported_segment_nt"], base)
        self.assertLess(sub_vals["covered_assembly_supported_fraction"], 1.0)
        self.assertLess(sub_vals["covered_read_word_covered_fraction"], 1.0)
        dele = self.genome[:40] + self.genome[41:]
        del_report = continuity.evaluate([dele], self.pairs, self.cfg)
        continuity.validate(del_report)
        del_vals = stage.v2_continuity_snapshot_values(
            {"covered": del_report, "uncovered": del_report})
        self.assertLess(del_vals["covered_nonredundant_supported_nt"], base)
        self.assertLess(del_vals["covered_longest_supported_segment_nt"], base)
        # A false join adds no phantom length: the chimeric total equals the
        # perfect total while the assembly fraction exposes the junk.
        chimera = self.genome + "G" * 20
        chim_report = continuity.evaluate([chimera], self.pairs, self.cfg)
        continuity.validate(chim_report)
        self.assertEqual(chim_report["counts"]["unsupported_joins"], 0)
        chim_vals = stage.v2_continuity_snapshot_values(
            {"covered": chim_report, "uncovered": chim_report})
        self.assertEqual(
            chim_vals["covered_nonredundant_supported_nt"], base)
        self.assertLess(
            chim_vals["covered_assembly_supported_fraction"], 1.0)

    def test_fragments_repeats_and_duplicates(self):
        base = self.v2["values"]["nonredundant_supported_nt"]
        # Fragmented correct contigs: fractions stay 1 but no single long
        # segment survives; the total is read with the longest, never alone.
        mid = len(self.genome) // 2
        frags = [self.genome[: mid + 6], self.genome[mid - 6:]]
        frag_report = continuity.evaluate(frags, self.pairs, self.cfg)
        continuity.validate(frag_report)
        frag_vals = stage.v2_continuity_snapshot_values(
            {"covered": frag_report, "uncovered": frag_report})
        self.assertLess(
            frag_vals["covered_longest_supported_segment_nt"], base)
        self.assertEqual(
            frag_vals["covered_assembly_supported_fraction"], 1.0)
        self.assertEqual(
            frag_vals["covered_read_word_covered_fraction"], 1.0)
        # A tandem repeat copy earns no double credit.
        repeat = continuity.evaluate(
            [self.genome[:20] + self.genome[:20]], self.pairs, self.cfg)
        continuity.validate(repeat)
        repeat_vals = stage.v2_continuity_snapshot_values(
            {"covered": repeat, "uncovered": repeat})
        self.assertEqual(
            repeat_vals["covered_nonredundant_supported_nt"], 20)
        self.assertEqual(
            repeat_vals["covered_longest_supported_segment_nt"], 20)
        # An exact-duplicate contig is one segment, not double evidence.
        dup = continuity.evaluate(
            [self.genome, self.genome], self.pairs, self.cfg)
        continuity.validate(dup)
        self.assertEqual(dup["counts"]["credited_segments"], 1)
        dup_vals = stage.v2_continuity_snapshot_values(
            {"covered": dup, "uncovered": dup})
        self.assertEqual(dup_vals["covered_nonredundant_supported_nt"], base)
        # Exact-duplicate read pairs are one molecule: triplicating the
        # sample changes neither the molecule count basis nor the total.
        triplicates = self.pairs + self.pairs + self.pairs
        redup = continuity.evaluate([self.genome], triplicates, self.cfg)
        continuity.validate(redup)
        self.assertEqual(redup["counts"]["distinct_molecules"],
                         len(self.pairs))
        self.assertEqual(
            redup["values"]["nonredundant_supported_nt"], base)

    def test_two_variants_and_phasing_limitation(self):
        var2 = (self.genome[:40]
                + ("A" if self.genome[40] != "A" else "C")
                + self.genome[41:])
        # Reads from one haplotype only: the unsupported variant adds
        # nothing, and nothing claims its phase.
        single = continuity.evaluate([self.genome, var2],
                                     self.pairs, self.cfg)
        continuity.validate(single)
        self.assertEqual(single["counts"]["variant_segments"], 0)
        self.assertEqual(
            single["values"]["nonredundant_supported_nt"],
            self.v2["values"]["nonredundant_supported_nt"])
        # Reads from both haplotypes: the reconstruction missing the second
        # haplotype shows it as uncovered read words, not as unsupported
        # assembly sequence.
        both_pairs = self.pairs + [
            ((var2[i:i + 10], QUAL * 10),
             (rc(var2[i + 6:i + 16]), QUAL * 10))
            for i in range(len(var2) - 15)
        ]
        genome_only = continuity.evaluate([self.genome], both_pairs,
                                          self.cfg)
        continuity.validate(genome_only)
        self.assertLess(
            genome_only["values"]["read_word_covered_fraction"], 1.0)
        self.assertEqual(
            genome_only["values"]["assembly_supported_fraction"], 1.0)
        both = continuity.evaluate([self.genome, var2], both_pairs,
                                   self.cfg)
        continuity.validate(both)
        self.assertEqual(both["counts"]["variant_segments"], 1)
        self.assertEqual(
            both["values"]["read_word_covered_fraction"], 1.0)
        self.assertGreater(
            both["values"]["nonredundant_supported_nt"],
            genome_only["values"]["nonredundant_supported_nt"])

    def test_strand_low_depth_and_unmapped(self):
        # Reverse-complement assembly is the same evidence (canonical k-mers).
        rc_report = continuity.evaluate([rc(self.genome)], self.pairs,
                                        self.cfg)
        continuity.validate(rc_report)
        rc_vals = stage.v2_continuity_snapshot_values(
            {"covered": rc_report, "uncovered": rc_report})
        self.assertEqual(
            rc_vals["covered_nonredundant_supported_nt"],
            self.v2["values"]["nonredundant_supported_nt"])
        # Sparse sample below the reliability threshold: lengths are zero
        # but read-word coverage is missing (no reliable word), not absence.
        sparse_cfg = Config(k=7, min_q=15, min_pairs=3, insert_min=16,
                            insert_max=16, max_pairs=200)
        sparse_pairs = self.pairs[::10]
        sparse = continuity.evaluate([self.genome], sparse_pairs,
                                     sparse_cfg)
        continuity.validate(sparse)
        self.assertEqual(sparse["counts"]["reliable_read_kmers"], 0)
        self.assertEqual(sparse["values"]["nonredundant_supported_nt"], 0)
        self.assertEqual(
            sparse["values"]["longest_supported_segment_nt"], 0)
        self.assertEqual(
            sparse["values"]["assembly_supported_fraction"], 0.0)
        self.assertIsNone(sparse["values"]["read_word_covered_fraction"])
        # A wholly foreign assembly: no shared k-mers, so lengths are 0 and
        # the fractions distinguish an empty denominator from no support.
        foreign_report = continuity.evaluate([FOREIGN], self.pairs,
                                             self.cfg)
        continuity.validate(foreign_report)
        foreign_vals = stage.v2_continuity_snapshot_values(
            {"covered": foreign_report, "uncovered": foreign_report})
        self.assertEqual(
            foreign_vals["covered_nonredundant_supported_nt"], 0)
        self.assertEqual(
            foreign_vals["covered_longest_supported_segment_nt"], 0)
        self.assertEqual(
            foreign_vals["covered_assembly_supported_fraction"], 0.0)
        self.assertEqual(
            foreign_vals["covered_read_word_covered_fraction"], 0.0)

    def test_old_mappings_remain_backward_compatible(self):
        self.assertEqual(
            tuple(stage.V2_CONTINUITY_SNAPSHOT_KEYS),
            tuple(continuity.VALUES))
        self.assertFalse(set(stage.SNAPSHOT_KEYS)
                         & set(stage.V2_CONTINUITY_SNAPSHOT_KEYS))
        self.assertFalse(set(stage.V2_SNAPSHOT_KEYS)
                         & set(stage.V2_CONTINUITY_SNAPSHOT_KEYS))
        old = self.stages(covered=self.record(v2_continuity=None),
                          uncovered=self.record(v2_continuity=None))
        legacy = stage.snapshot_values(old)
        # Continuity keys never leak into the default or the k-mer mapping.
        self.assertFalse(any(key.endswith("_nonredundant_supported_nt")
                             or key.endswith("_longest_supported_segment_nt")
                             or key.endswith("_assembly_supported_fraction")
                             or key.endswith("_read_word_covered_fraction")
                             for key in legacy))
        extended = stage.snapshot_values(old, include_v2=True)
        self.assertEqual(
            {k: v for k, v in extended.items()
             if k.endswith("_nonredundant_supported_nt")},
            {})
        self.assertEqual(
            {k: v for k, v in stage.snapshot_values(
                old, include_v2_continuity=True).items()
             if k.endswith("_molecule_kmer_recall")},
            {})
        # A record carrying continuity evidence is still ignored by the
        # default mapping, exactly like unknown collector keys.
        carried = self.stages()
        self.assertEqual(stage.snapshot_values(carried), legacy)
        # The retained v1 proof path is unchanged and stays v1-only.
        proof_stages = {
            name: {"status": "measured",
                   "counts": {"pairs": self.v1["counts"]["pairs"]},
                   "values": {key: self.v1["values"][key]
                              for key in sidecar.PUBLIC_VALUES}}
            for name in stage.PRODUCTION_STAGES
        }
        proof_values = stage.proof_snapshot_values(proof_stages)
        self.assertFalse(any(key.endswith("_nonredundant_supported_nt")
                             for key in proof_values))

    def test_continuity_denominator_and_shape_fail_closed(self):
        slim = continuity.evaluate([self.genome], self.pairs[:10],
                                   self.cfg)
        with self.assertRaises(ValueError):
            stage.snapshot_values(
                self.stages(covered=self.record(v2_continuity=slim),
                            uncovered=self.record(v2_continuity=slim)),
                include_v2_continuity=True,
            )
        with self.assertRaises(ValueError):
            stage.v2_continuity_snapshot_values(
                {"covered": self.v2, "uncovered": slim})
        tampered = {**self.v2,
                    "values": {**self.v2["values"],
                               "nonredundant_supported_nt": 1}}
        with self.assertRaises(ValueError):
            stage.v2_continuity_snapshot_values(
                {"covered": tampered, "uncovered": tampered})
        bad_config = {**self.v2,
                      "config": {**self.v2["config"], "k": 0}}
        with self.assertRaises(ValueError):
            stage.v2_continuity_snapshot_values(
                {"covered": bad_config, "uncovered": bad_config})
        with self.assertRaises(ValueError):
            stage.v2_continuity_snapshot_values(
                {"covered": {"status": "measured"},
                 "uncovered": None})
        with self.assertRaises(ValueError):
            stage.v2_continuity_snapshot_values({"covered": None})
        with self.assertRaises(ValueError):
            stage.v2_continuity_snapshot_values(
                {"covered": None, "uncovered": None, "native": None})
        legacy_unavailable = stage.snapshot_values(
            {"covered": {"status": "unavailable", "report": None,
                         "v2_continuity": self.v2},
             "uncovered": {"status": "unavailable", "report": None}})
        self.assertTrue(all(value is None
                            for value in legacy_unavailable.values()))
        with self.assertRaises(ValueError):
            stage.snapshot_values(
                {"covered": {"status": "unavailable", "report": None,
                             "v2_continuity": self.v2},
                 "uncovered": {"status": "unavailable", "report": None}},
                include_v2_continuity=True,
            )

    def test_proof_payload_sampling_and_claims(self):
        from benchmarks.assembler_bench import continuity_support as publication
        assert publication.SCHEMA
        proof = {
            "schema": "ivanka.final-consensus-continuity-support-proof.v1",
            "policy": continuity.POLICY,
            "binding_sha256": "a" * 64,
            "implementation": {"probe": "b" * 64},
            "pairs": self.v2["counts"]["pairs"],
            "status": self.v2["status"],
            "counts": self.v2["counts"],
            "values": self.v2["values"],
        }
        self.assertEqual(
            stage.v2_continuity_snapshot_values(
                {"covered": proof, "uncovered": proof}),
            {"covered_nonredundant_supported_nt": 80,
             "covered_longest_supported_segment_nt": 80,
             "covered_assembly_supported_fraction": 1.0,
             "covered_read_word_covered_fraction": 1.0,
             "covered_junction_supported_fraction": 1.0,
             "uncovered_nonredundant_supported_nt": 80,
             "uncovered_longest_supported_segment_nt": 80,
             "uncovered_assembly_supported_fraction": 1.0,
             "uncovered_read_word_covered_fraction": 1.0,
             "uncovered_junction_supported_fraction": 1.0},
        )
        sampled = {**self.v2,
                   "sampling": {"method": "bottom-k",
                                "original_pair_count": 65}}
        stage.v2_continuity_snapshot_values(
            {"covered": sampled, "uncovered": sampled})
        for bad in (
            {**self.v2, "sampling": {"method": "prefix",
                                     "original_pair_count": 65}},
            {**self.v2, "sampling": "nonsense"},
            {**self.v2, "qualification_claim": True},
            {**self.v2, "policy": "other-policy"},
        ):
            with self.assertRaises(ValueError):
                stage.v2_continuity_snapshot_values(
                    {"covered": bad, "uncovered": bad})

    def test_retained_v2_evidence_maps_junction_to_missing(self):
        v2 = {
            "schema": continuity.V2_SCHEMA, "policy": continuity.V2_POLICY,
            "qualification_claim": False, "config": self.v2["config"],
            "status": self.v2["status"],
            "counts": {key: self.v2["counts"][key]
                       for key in continuity.V2_COUNTS},
            "values": {key: self.v2["values"][key]
                       for key in continuity.V2_VALUES},
        }
        values = stage.v2_continuity_snapshot_values(
            {"covered": v2, "uncovered": v2})
        # A retained report predates the junction value: unavailable, never
        # a measured zero, and every retained value is unchanged.
        self.assertIsNone(values["covered_junction_supported_fraction"])
        self.assertEqual(values["covered_nonredundant_supported_nt"], 80)
        self.assertEqual(values["covered_assembly_supported_fraction"], 1.0)
        current = stage.v2_continuity_snapshot_values(
            {"covered": self.v2, "uncovered": self.v2})
        self.assertEqual(current["covered_junction_supported_fraction"], 1.0)
        # The native diagnostic path maps retained v2 evidence the same way.
        native = stage.native_diagnostic_values(
            {"status": "measured", "report": self.v1, "v2_continuity": v2},
            include_v2_continuity=True)
        self.assertIsNone(native["native_junction_supported_fraction"])
        self.assertEqual(native["native_nonredundant_supported_nt"], 80)
        # Relabelling the retained payload as current is a hybrid.
        with self.assertRaises(ValueError):
            stage.v2_continuity_snapshot_values(
                {"covered": {**v2, "policy": continuity.POLICY},
                 "uncovered": v2})

    def test_policy_schema_matches_catalog_and_site(self):
        policy = stage.describe_v2_continuity_policy()
        self.assertEqual(policy["schema"], continuity.SCHEMA)
        self.assertEqual(policy["policy"], continuity.POLICY)
        self.assertEqual(set(policy["metrics"]),
                         set(stage.V2_CONTINUITY_SNAPSHOT_KEYS))
        self.assertTrue(set(stage.V2_CONTINUITY_SNAPSHOT_KEYS)
                        <= set(continuity.VALUES))
        names = continuity_catalog.catalog()
        details = continuity_catalog.explanations()
        descriptions = (SITE / "metric_descriptions.js").read_text()
        categories = (SITE / "metric_categories.js").read_text()
        for prefix in stage.PRODUCTION_STAGES:
            for key in stage.V2_CONTINUITY_SNAPSHOT_KEYS:
                metric = policy["metrics"][key]
                label, unit = names[f"{prefix}_{key}"]
                self.assertTrue(label)
                self.assertEqual(metric["unit"], unit)
                self.assertEqual(metric["direction"],
                                 details[f"{prefix}_{key}"][3])
                self.assertTrue(details[f"{prefix}_{key}"][1])
                for field in ("unit", "direction", "denominator", "missing",
                              "model", "limitation"):
                    self.assertTrue(metric[field], f"{key}.{field}")
                self.assertIn(f'"{prefix}_{key}"', descriptions)
                self.assertIn(f'"{prefix}_{key}"', categories)


if __name__ == "__main__":
    unittest.main()
