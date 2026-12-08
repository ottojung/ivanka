"""Stage-policy v2 snapshot extension: promoted support diagnostics.

Locks the additive contract only: the frozen v1 ``SNAPSHOT_KEYS``, collector
code identity and publication proof schema are untouched; molecule k-mer
recall/precision and read-supported continuity appear as opt-in v2 keys whose
absent evidence is None, never zero. Synthetic fixtures only; no patient
reads.
"""
from dataclasses import replace
import random
import unittest
from pathlib import Path

from benchmarks import read_metrics_continuity as continuity
from benchmarks import read_metrics_kmer_support as kmer
from benchmarks import read_metrics_stage_policy as stage
from benchmarks.assembler_bench import metric_catalog_continuity as continuity_catalog
from benchmarks.assembler_bench import metric_catalog_kmer as kmer_catalog
from benchmarks.assembler_bench import read_metrics_sidecar as sidecar
from benchmarks.read_metrics_oracle import Config, evaluate, rc

SITE = Path(__file__).resolve().parents[1] / "site" / "bench"
QUAL = "I"


def molecule(seq, quality="I"):
    """One original pair whose mates both span ``seq`` on opposite strands."""
    return ((seq, quality * len(seq)), (rc(seq), quality * len(seq)))


def molecules(seq, count):
    return [molecule(seq, quality) for quality in ("I", "J", "K", "L", "M")[:count]]


def family_values(values, family):
    keys = set(stage.V2_FAMILY[family][1])
    return {key: value for key, value in values.items()
            if key.split("_", 1)[1] in keys}


def v1_values(values):
    return {key: value for key, value in values.items()
            if key.split("_", 1)[1] in stage.SNAPSHOT_KEYS}


class StageV2WiringTests(unittest.TestCase):
    def setUp(self):
        rng = random.Random(20261208)
        self.genome = "".join(rng.choice("ACGT") for _ in range(80))
        self.cfg = Config(k=7, min_q=15, min_pairs=1, insert_min=16,
                          insert_max=16, max_pairs=200)
        self.pairs = [
            ((self.genome[i:i + 10], QUAL * 10),
             (rc(self.genome[i + 6:i + 16]), QUAL * 10))
            for i in range(len(self.genome) - 15)
        ]
        self.v1 = evaluate([self.genome], self.pairs, self.cfg)
        self.v2 = kmer.evaluate([self.genome], self.pairs, self.cfg)
        kmer.validate(self.v2)
        self.continuity = continuity.evaluate([self.genome], self.pairs, self.cfg)
        continuity.validate(self.continuity)

    def record(self, v1=None, v2="default"):
        if v1 is None:
            v1 = self.v1
        if v2 == "default":
            v2 = self.v2
        record = {"status": "measured", "report": v1}
        if v2 is not None:
            record["v2"] = v2
        return record

    def stages(self, covered=None, uncovered=None):
        return {"covered": covered or self.record(),
                "uncovered": uncovered or self.record()}

    def test_present_v2_value_is_additive_to_v1(self):
        empty = kmer.evaluate([], self.pairs, self.cfg)
        stages = self.stages(covered=self.record(),
                             uncovered=self.record(v2=empty))
        v1_only = stage.snapshot_values(stages)
        # The default mapping stays byte-identical even when v2 evidence is
        # present on the record.
        self.assertEqual(v1_only, stage.snapshot_values(stages))
        for key in stage.V2_SNAPSHOT_KEYS:
            self.assertNotIn(f"covered_{key}", v1_only)
        with_v2 = stage.snapshot_values(stages, include_v2=True)
        self.assertEqual(family_values(with_v2, "kmer"), {
            "covered_molecule_kmer_recall": 1,
            "covered_molecule_kmer_precision": 1,
            "uncovered_molecule_kmer_recall": 0,
            "uncovered_molecule_kmer_precision": None,
        })
        # The k-mer family alone leaves continuity absent, never zero.
        self.assertEqual(family_values(with_v2, "continuity"), {
            f"{name}_{key}": None
            for name in stage.PRODUCTION_STAGES
            for key in stage.V2_FAMILY["continuity"][1]
        })
        # Stage attribution is real, not one shared record reused twice.
        self.assertNotEqual(with_v2["covered_molecule_kmer_recall"],
                            with_v2["uncovered_molecule_kmer_recall"])
        self.assertEqual(
            stage.v2_snapshot_values({"covered": self.v2,
                                      "uncovered": empty}),
            {**family_values(with_v2, "kmer"),
             **family_values(with_v2, "continuity")},
        )

    def test_continuity_is_additive_to_kmer_family(self):
        both = {"kmer": self.v2, "continuity": self.continuity}
        values = stage.snapshot_values(
            self.stages(covered=self.record(v2=both),
                        uncovered=self.record(v2=both)),
            include_v2=True,
        )
        self.assertEqual(family_values(values, "continuity"), {
            f"{name}_{key}": value
            for name in stage.PRODUCTION_STAGES
            for key, value in self.continuity["values"].items()
        })
        self.assertEqual(values["covered_nonredundant_supported_nt"],
                         len(self.genome))
        self.assertEqual(values["covered_longest_supported_segment_nt"],
                         len(self.genome))
        self.assertEqual(values["covered_assembly_supported_fraction"], 1)
        self.assertEqual(values["covered_read_word_covered_fraction"], 1)
        # A single continuity report keeps the historical single-family shape
        # and leaves k-mer keys absent rather than zero.
        only_continuity = stage.v2_snapshot_values(
            {"covered": self.continuity, "uncovered": self.continuity})
        self.assertEqual(family_values(only_continuity, "kmer"), {
            f"{name}_{key}": None
            for name in stage.PRODUCTION_STAGES
            for key in stage.V2_FAMILY["kmer"][1]
        })
        self.assertEqual(only_continuity["uncovered_nonredundant_supported_nt"],
                         len(self.genome))

    def test_absent_v2_artifact_is_missing_not_zero(self):
        missing = self.stages(covered=self.record(v2=None),
                              uncovered=self.record(v2=None))
        values = stage.snapshot_values(missing, include_v2=True)
        for prefix in stage.PRODUCTION_STAGES:
            for key in stage.V2_SNAPSHOT_KEYS:
                self.assertIsNone(values[f"{prefix}_{key}"])
        # An empty but valid assembly is a measured zero, not missing.
        empty = kmer.evaluate([], self.pairs, self.cfg)
        kmer.validate(empty)
        self.assertEqual(empty["values"]["molecule_kmer_recall"], 0)
        self.assertIsNone(empty["values"]["molecule_kmer_precision"])
        empty_continuity = continuity.evaluate([], self.pairs, self.cfg)
        continuity.validate(empty_continuity)
        self.assertEqual(empty_continuity["values"]["nonredundant_supported_nt"], 0)
        self.assertIsNone(empty_continuity["values"]["assembly_supported_fraction"])
        zero = stage.snapshot_values(
            self.stages(covered=self.record(v2=empty),
                        uncovered=self.record(v2=empty_continuity)),
            include_v2=True,
        )
        self.assertEqual(zero["covered_molecule_kmer_recall"], 0)
        self.assertIsNotNone(zero["covered_molecule_kmer_recall"])
        self.assertIsNone(zero["covered_molecule_kmer_precision"])
        self.assertEqual(zero["uncovered_nonredundant_supported_nt"], 0)
        self.assertIsNone(zero["uncovered_assembly_supported_fraction"])
        # No reads is unavailable, never zero, for every family.
        no_reads = kmer.evaluate([self.genome], [], self.cfg)
        no_reads_continuity = continuity.evaluate([self.genome], [], self.cfg)
        v1_no_reads = evaluate([self.genome], [], self.cfg)
        self.assertEqual(no_reads["status"], "no_reads")
        self.assertEqual(no_reads_continuity["status"], "no_reads")
        for key in stage.V2_FAMILY["kmer"][1]:
            self.assertIsNone(no_reads["values"][key])
        for key in stage.V2_FAMILY["continuity"][1]:
            self.assertIsNone(no_reads_continuity["values"][key])
        unavailable = stage.snapshot_values(
            self.stages(covered=self.record(v1=v1_no_reads, v2=no_reads_continuity),
                        uncovered=self.record(v1=v1_no_reads, v2=no_reads_continuity)),
            include_v2=True,
        )
        for key in stage.V2_SNAPSHOT_KEYS:
            self.assertIsNone(unavailable[f"covered_{key}"])
        self.assertIsNone(unavailable["covered_read_kmer_recall"])
        # Low depth is a measured zero for the totals, not missing, while a
        # fraction without a reliable denominator stays unavailable.
        low_cfg = replace(self.cfg, min_pairs=3)
        low = continuity.evaluate([self.genome], self.pairs[:1], low_cfg)
        continuity.validate(low)
        self.assertEqual(low["counts"]["reliable_read_kmers"], 0)
        self.assertEqual(low["values"]["nonredundant_supported_nt"], 0)
        self.assertEqual(low["values"]["assembly_supported_fraction"], 0)
        self.assertIsNone(low["values"]["read_word_covered_fraction"])
        low_values = stage.v2_snapshot_values({"covered": low, "uncovered": low})
        self.assertEqual(low_values["covered_nonredundant_supported_nt"], 0)
        self.assertIsNone(low_values["covered_read_word_covered_fraction"])

    def test_ambiguous_and_empty_inputs(self):
        ambiguous = kmer.evaluate(["N" * 40], self.pairs, self.cfg)
        kmer.validate(ambiguous)
        self.assertGreater(ambiguous["counts"]["assembly_ambiguous_windows"], 0)
        self.assertEqual(ambiguous["values"]["molecule_kmer_recall"], 0)
        # Ambiguous assembly windows contribute no ACGT k-mers, so precision
        # denominator is empty (missing), not a measured zero.
        self.assertIsNone(ambiguous["values"]["molecule_kmer_precision"])
        ambiguous_continuity = continuity.evaluate(["N" * 40], self.pairs,
                                                   self.cfg)
        continuity.validate(ambiguous_continuity)
        self.assertGreater(
            ambiguous_continuity["counts"]["assembly_ambiguous_windows"], 0)
        self.assertEqual(
            ambiguous_continuity["values"]["nonredundant_supported_nt"], 0)
        self.assertIsNone(
            ambiguous_continuity["values"]["assembly_supported_fraction"])
        values = stage.snapshot_values(
            self.stages(covered=self.record(v2=ambiguous),
                        uncovered=self.record(v2=ambiguous_continuity)),
            include_v2=True,
        )
        self.assertEqual(values["covered_molecule_kmer_recall"], 0)
        self.assertIsNone(values["covered_molecule_kmer_precision"])
        self.assertEqual(values["uncovered_nonredundant_supported_nt"], 0)
        self.assertIsNone(values["uncovered_assembly_supported_fraction"])
        # Reads with no usable ACGT window are missing evidence, not absence.
        n_pairs = [(("N" * 10, QUAL * 10), ("N" * 10, QUAL * 10))] * 5
        no_words = kmer.evaluate([self.genome], n_pairs, self.cfg)
        kmer.validate(no_words)
        self.assertIsNone(no_words["values"]["molecule_kmer_recall"])
        self.assertIsNone(no_words["values"]["molecule_kmer_precision"])
        no_usable = continuity.evaluate([self.genome], n_pairs, self.cfg)
        continuity.validate(no_usable)
        self.assertEqual(no_usable["status"], "no_usable_reads")
        self.assertTrue(all(value is None
                            for value in no_usable["values"].values()))
        v1_no_words = evaluate([self.genome], n_pairs, self.cfg)
        values = stage.snapshot_values(
            self.stages(covered=self.record(v1=v1_no_words, v2=no_words),
                        uncovered=self.record(v1=v1_no_words, v2=no_usable)),
            include_v2=True,
        )
        self.assertIsNone(values["covered_molecule_kmer_recall"])
        self.assertIsNone(values["covered_molecule_kmer_precision"])
        self.assertIsNone(values["uncovered_nonredundant_supported_nt"])
        none_vals = stage.v2_snapshot_values({"covered": None, "uncovered": None})
        for key in stage.V2_SNAPSHOT_KEYS:
            self.assertIsNone(none_vals[f"covered_{key}"])

    def test_old_snapshots_remain_backward_compatible(self):
        self.assertEqual(tuple(stage.SNAPSHOT_KEYS), tuple(sidecar.PUBLIC_VALUES))
        self.assertEqual(tuple(stage.V2_SNAPSHOT_KEYS[:2]),
                         ("molecule_kmer_recall", "molecule_kmer_precision"))
        self.assertTrue(set(stage.V2_SNAPSHOT_KEYS) >= {
            "nonredundant_supported_nt", "longest_supported_segment_nt",
            "assembly_supported_fraction", "read_word_covered_fraction"})
        self.assertFalse(set(stage.SNAPSHOT_KEYS) & set(stage.V2_SNAPSHOT_KEYS))
        old = self.stages(covered=self.record(v2=None),
                          uncovered=self.record(v2=None))
        legacy = stage.snapshot_values(old)
        self.assertFalse(any(key.split("_", 1)[1] in stage.V2_SNAPSHOT_KEYS
                             for key in legacy))
        extended = stage.snapshot_values(old, include_v2=True)
        self.assertEqual(v1_values(extended), legacy)
        # A record carrying v2 evidence is still ignored by the default
        # mapping, exactly as the old code ignored unknown collector keys.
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
        self.assertFalse(any(key.split("_", 1)[1] in stage.V2_SNAPSHOT_KEYS
                             for key in proof_values))

    def test_v2_denominator_and_shape_fail_closed(self):
        slim = kmer.evaluate([self.genome], self.pairs[:10], self.cfg)
        with self.assertRaises(ValueError):
            stage.snapshot_values(
                self.stages(covered=self.record(v2=slim),
                            uncovered=self.record(v2=slim)),
                include_v2=True,
            )
        with self.assertRaises(ValueError):
            stage.v2_snapshot_values({"covered": self.v2, "uncovered": slim})
        slim_continuity = continuity.evaluate([self.genome], self.pairs[:10],
                                              self.cfg)
        continuity.validate(slim_continuity)
        with self.assertRaises(ValueError):
            stage.v2_snapshot_values({"covered": self.continuity,
                                      "uncovered": slim_continuity})
        # Families within one stage must share the same pair denominator.
        with self.assertRaises(ValueError):
            stage.v2_snapshot_values({
                "covered": {"kmer": self.v2, "continuity": slim_continuity},
                "uncovered": {"kmer": self.v2,
                              "continuity": self.continuity},
            })
        tampered = {**self.v2,
                    "values": {**self.v2["values"],
                               "molecule_kmer_recall": 0.5}}
        with self.assertRaises(ValueError):
            stage.v2_snapshot_values({"covered": tampered,
                                      "uncovered": tampered})
        tampered_continuity = {
            **self.continuity,
            "values": {**self.continuity["values"],
                       "nonredundant_supported_nt": 0},
        }
        with self.assertRaises(ValueError):
            stage.v2_snapshot_values({"covered": tampered_continuity,
                                      "uncovered": tampered_continuity})
        bad_config = {**self.v2,
                      "config": {**self.v2["config"], "k": 0}}
        with self.assertRaises(ValueError):
            stage.v2_snapshot_values({"covered": bad_config,
                                      "uncovered": bad_config})
        bad_continuity_config = {**self.continuity,
                                 "config": {**self.continuity["config"],
                                            "k": 0}}
        with self.assertRaises(ValueError):
            stage.v2_snapshot_values({"covered": bad_continuity_config,
                                      "uncovered": bad_continuity_config})
        # Schema and policy from different families cannot be guessed.
        ambiguous = {**self.continuity, "schema": kmer.SCHEMA}
        with self.assertRaises(ValueError):
            stage.v2_snapshot_values({"covered": ambiguous,
                                      "uncovered": ambiguous})
        with self.assertRaises(ValueError):
            stage.v2_snapshot_values({
                "covered": {"nonsense": self.continuity},
                "uncovered": {"nonsense": self.continuity},
            })
        with self.assertRaises(ValueError):
            stage.v2_snapshot_values({"covered": {"kmer": "nonsense"},
                                      "uncovered": None})
        with self.assertRaises(ValueError):
            stage.v2_snapshot_values({"covered": {"status": "measured"},
                                      "uncovered": None})
        with self.assertRaises(ValueError):
            stage.v2_snapshot_values({"covered": None})
        legacy_unavailable = stage.snapshot_values(
            {"covered": {"status": "unavailable", "report": None,
                         "v2": self.v2},
             "uncovered": {"status": "unavailable", "report": None}})
        self.assertTrue(all(value is None
                            for value in legacy_unavailable.values()))
        with self.assertRaises(ValueError):
            stage.snapshot_values(
                {"covered": {"status": "unavailable", "report": None,
                             "v2": self.continuity},
                 "uncovered": {"status": "unavailable", "report": None}},
                include_v2=True,
            )

    def test_proof_payload_sampling_and_claims(self):
        kmer_proof = {
            "schema": "ivanka.final-consensus-kmer-support-proof.v1",
            "policy": kmer.POLICY,
            "binding_sha256": "a" * 64,
            "implementation": {"probe": "b" * 64},
            "pairs": self.v2["counts"]["pairs"],
            "status": self.v2["status"],
            "counts": self.v2["counts"],
            "values": self.v2["values"],
        }
        continuity_proof = {
            "schema": "ivanka.final-consensus-continuity-support-proof.v1",
            "policy": continuity.POLICY,
            "binding_sha256": "c" * 64,
            "implementation": {"probe": "d" * 64},
            "pairs": self.continuity["counts"]["pairs"],
            "status": self.continuity["status"],
            "counts": self.continuity["counts"],
            "values": self.continuity["values"],
        }
        values = stage.v2_snapshot_values(
            {"covered": {"kmer": kmer_proof,
                         "continuity": continuity_proof},
             "uncovered": {"kmer": kmer_proof,
                           "continuity": continuity_proof}})
        for name in stage.PRODUCTION_STAGES:
            self.assertEqual(values[f"{name}_molecule_kmer_recall"], 1)
            self.assertEqual(values[f"{name}_nonredundant_supported_nt"],
                             len(self.genome))
        sampled = {**self.v2,
                   "sampling": {"method": "bottom-k",
                                "original_pair_count": 45}}
        stage.v2_snapshot_values({"covered": sampled, "uncovered": sampled})
        sampled_continuity = {**self.continuity,
                              "sampling": {"method": "bottom-k",
                                           "original_pair_count":
                                           self.continuity["counts"]["pairs"]}}
        stage.v2_snapshot_values({"covered": sampled_continuity,
                                  "uncovered": sampled_continuity})
        for bad in (
            {**self.v2, "sampling": {"method": "prefix",
                                     "original_pair_count": 45}},
            {**self.v2, "sampling": "nonsense"},
            {**self.v2, "qualification_claim": True},
            {**self.v2, "policy": "other-policy"},
            {**self.continuity, "sampling": {"method": "prefix",
                                            "original_pair_count": 45}},
            {**self.continuity, "qualification_claim": True},
            {**self.continuity, "policy": "other-policy"},
        ):
            with self.assertRaises(ValueError):
                stage.v2_snapshot_values({"covered": bad, "uncovered": bad})

    def test_policy_schema_matches_v2_catalog_and_site(self):
        policy = stage.describe_v2_snapshot_policy()
        self.assertEqual(policy["schema"], stage.V2_POLICY_SCHEMA)
        self.assertEqual(policy["policy"], stage.V2_POLICY_SCHEMA)
        self.assertEqual(set(policy["families"]), set(stage.V2_FAMILY))
        self.assertEqual(set(policy["metrics"]), set(stage.V2_SNAPSHOT_KEYS))
        catalogs = {"kmer": kmer_catalog, "continuity": continuity_catalog}
        descriptions = (SITE / "metric_descriptions.js").read_text()
        categories = (SITE / "metric_categories.js").read_text()
        for family, module, keys in stage.V2_FAMILIES:
            description = policy["families"][family]
            self.assertEqual(description["schema"], module.SCHEMA)
            self.assertEqual(description["policy"], module.POLICY)
            self.assertTrue(description["model"])
            self.assertTrue(description["evaluator"].endswith(".py"))
            names = catalogs[family].catalog()
            details = catalogs[family].explanations()
            for prefix in stage.PRODUCTION_STAGES:
                for key in keys:
                    metric = policy["metrics"][key]
                    label, unit = names[f"{prefix}_{key}"]
                    self.assertTrue(label)
                    self.assertEqual(metric["family"], family)
                    self.assertEqual(metric["unit"], unit)
                    self.assertEqual(metric["direction"],
                                     details[f"{prefix}_{key}"][3])
                    self.assertTrue(details[f"{prefix}_{key}"][1])
                    for field in ("unit", "direction", "denominator",
                                  "missing"):
                        self.assertTrue(metric[field], f"{key}.{field}")
                    self.assertIn(f'"{prefix}_{key}"', descriptions)
                    self.assertIn(f'"{prefix}_{key}"', categories)

    def test_precision_semantics_through_snapshot_surface(self):
        # Perfect assembly: both recall and precision are 1.
        perfect = stage.v2_snapshot_values(
            {"covered": self.v2, "uncovered": self.v2})
        self.assertEqual(perfect["covered_molecule_kmer_recall"], 1)
        self.assertEqual(perfect["covered_molecule_kmer_precision"], 1)

        # Reverse-complement assembly is the same evidence (canonical k-mers).
        rc_report = kmer.evaluate([rc(self.genome)], self.pairs, self.cfg)
        kmer.validate(rc_report)
        rc_vals = stage.v2_snapshot_values(
            {"covered": rc_report, "uncovered": rc_report})
        self.assertEqual(rc_vals["covered_molecule_kmer_recall"], 1)
        self.assertEqual(rc_vals["covered_molecule_kmer_precision"], 1)

        # A wholly foreign assembly: no shared reliable k-mers, so recall is 0
        # and precision is 0 (denominator exists but nothing is supported).
        foreign = "TTTT" * 20
        foreign_report = kmer.evaluate([foreign], self.pairs, self.cfg)
        kmer.validate(foreign_report)
        foreign_vals = stage.v2_snapshot_values(
            {"covered": foreign_report, "uncovered": foreign_report})
        self.assertEqual(foreign_vals["covered_molecule_kmer_recall"], 0)
        self.assertEqual(foreign_vals["covered_molecule_kmer_precision"], 0)

        # Fragmented correct contigs keep precision 1 but may lower recall only
        # if coverage is lost; here every fragment is an exact substring.
        mid = len(self.genome) // 2
        frags = [self.genome[: mid + 6], self.genome[mid - 6:]]
        frag_report = kmer.evaluate(frags, self.pairs, self.cfg)
        kmer.validate(frag_report)
        frag_vals = stage.v2_snapshot_values(
            {"covered": frag_report, "uncovered": frag_report})
        self.assertEqual(frag_vals["covered_molecule_kmer_precision"], 1)
        self.assertGreaterEqual(frag_vals["covered_molecule_kmer_recall"], 0)
        self.assertLessEqual(frag_vals["covered_molecule_kmer_recall"], 1)

        # Mixed correct + foreign contig: recall stays 1, precision drops.
        mixed = kmer.evaluate([self.genome, foreign], self.pairs, self.cfg)
        kmer.validate(mixed)
        mixed_vals = stage.v2_snapshot_values(
            {"covered": mixed, "uncovered": mixed})
        self.assertEqual(mixed_vals["covered_molecule_kmer_recall"], 1)
        self.assertLess(mixed_vals["covered_molecule_kmer_precision"], 1)
        self.assertGreater(mixed_vals["covered_molecule_kmer_precision"], 0)

        # A false join (chimeric) that keeps one real part but adds junk:
        # precision must not be 1.
        chimera = self.genome + "G" * 20
        chim_report = kmer.evaluate([chimera], self.pairs, self.cfg)
        kmer.validate(chim_report)
        chim_vals = stage.v2_snapshot_values(
            {"covered": chim_report, "uncovered": chim_report})
        self.assertLess(chim_vals["covered_molecule_kmer_precision"], 1)
        self.assertGreater(chim_vals["covered_molecule_kmer_recall"], 0)

    def continuity_values(self, contigs, pairs=None, cfg=None):
        report = continuity.evaluate(contigs,
                                     self.pairs if pairs is None else pairs,
                                     self.cfg if cfg is None else cfg)
        continuity.validate(report)
        return stage.v2_snapshot_values({"covered": report,
                                         "uncovered": report}), report

    def test_continuity_semantics_through_snapshot_surface(self):
        perfect, report = self.continuity_values([self.genome])
        self.assertEqual(perfect["covered_nonredundant_supported_nt"],
                         len(self.genome))
        self.assertEqual(perfect["covered_longest_supported_segment_nt"],
                         len(self.genome))
        self.assertEqual(perfect["covered_assembly_supported_fraction"], 1)
        self.assertEqual(perfect["covered_read_word_covered_fraction"], 1)
        self.assertEqual(report["counts"]["unsupported_joins"], 0)

        # Exact duplicate contigs and the reverse complement are one evidence
        # set: the snapshot cannot be inflated by repeating a contig.
        rc_values, _ = self.continuity_values(
            [self.genome, rc(self.genome), self.genome])
        self.assertEqual(rc_values, perfect)

        # One substitution splits the supported span and lowers coverage.
        variant = list(self.genome)
        variant[40] = "A" if self.genome[40] != "A" else "C"
        variant = "".join(variant)
        sub_values, _ = self.continuity_values([variant])
        self.assertLess(sub_values["covered_longest_supported_segment_nt"],
                        len(self.genome))
        self.assertLess(sub_values["covered_assembly_supported_fraction"], 1)

        # A deletion removes the junction, so the span breaks there too.
        deleted = self.genome[:39] + self.genome[42:]
        del_values, _ = self.continuity_values([deleted])
        self.assertLess(del_values["covered_longest_supported_segment_nt"],
                        len(self.genome))

        # A false join between two supported blocks adds no phantom length:
        # the two runs share k-1 bases and the union is the assembly length.
        cfg = replace(self.cfg, k=3)
        reads = molecules("AACG", 3) + molecules("TACC", 3)
        join_values, join_report = self.continuity_values(
            ["AACC"], pairs=reads, cfg=cfg)
        self.assertEqual(join_report["counts"]["unsupported_joins"], 1)
        self.assertEqual(join_report["counts"]["runs"], 2)
        self.assertEqual(join_values["covered_nonredundant_supported_nt"], 4)
        self.assertEqual(join_values["covered_longest_supported_segment_nt"], 3)

        # Fragments are distinct segments: total length is preserved while the
        # longest segment is shorter than the whole truth.
        mid = len(self.genome) // 2
        frag_values, _ = self.continuity_values(
            [self.genome[:mid], self.genome[mid:]])
        self.assertEqual(frag_values["covered_nonredundant_supported_nt"],
                         len(self.genome))
        self.assertLess(frag_values["covered_longest_supported_segment_nt"],
                        len(self.genome))

        # Two variants credit the shared backbone once and the distinguishing
        # block once; this is a variant, not a duplicate.
        reads = molecules(self.genome, 3) + molecules(variant, 3)
        both_values, both_report = self.continuity_values(
            [self.genome, variant], pairs=reads)
        self.assertEqual(both_report["counts"]["credited_segments"], 2)
        self.assertEqual(both_report["counts"]["variant_segments"], 1)
        self.assertGreater(both_values["covered_nonredundant_supported_nt"],
                           len(self.genome))

        # A repeat breaks the run instead of padding it.
        repeat_cfg = replace(self.cfg, k=5)
        repeat = "ACGTACGTACGT"
        _, repeat_report = self.continuity_values(
            [repeat], pairs=molecules(repeat, 3), cfg=repeat_cfg)
        self.assertGreaterEqual(repeat_report["counts"]["repeat_breaks"], 1)
        self.assertLess(repeat_report["values"]["longest_supported_segment_nt"],
                        len(repeat))

        # Foreign reads support nothing: a measured zero, not missing. Using
        # disjoint homopolymers makes the read and assembly word sets provably
        # disjoint (canonical A..A versus C..C) instead of relying on chance.
        foreign, _ = self.continuity_values(["A" * 40],
                                            pairs=molecules("C" * 40, 3))
        self.assertEqual(foreign["covered_nonredundant_supported_nt"], 0)
        self.assertEqual(foreign["covered_assembly_supported_fraction"], 0)


if __name__ == "__main__":
    unittest.main()
