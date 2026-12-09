"""Stage-policy v2 snapshot extension: promoted k-mer diagnostics.

Locks the additive contract only: the frozen v1 ``SNAPSHOT_KEYS``, collector
code identity and publication proof schema are untouched; molecule k-mer
recall, precision, the assembly observed fraction and the read reliable
fraction appear as opt-in v2 keys whose absent evidence is None, never
zero. Synthetic fixtures only; no patient reads.
"""
import random
import unittest
from pathlib import Path

from benchmarks import read_metrics_kmer_support as kmer
from benchmarks import read_metrics_stage_policy as stage
from benchmarks.assembler_bench import metric_catalog_kmer as kmer_catalog
from benchmarks.assembler_bench import read_metrics_sidecar as sidecar
from benchmarks.read_metrics_oracle import Config, evaluate, rc

SITE = Path(__file__).resolve().parents[1] / "site" / "bench"
QUAL = "I"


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
        self.assertNotIn("covered_molecule_kmer_recall", v1_only)
        self.assertNotIn("covered_molecule_kmer_precision", v1_only)
        self.assertNotIn("covered_assembly_kmer_observed_fraction", v1_only)
        self.assertNotIn("covered_read_kmer_reliable_fraction", v1_only)
        with_v2 = stage.snapshot_values(stages, include_v2=True)
        self.assertEqual(
            with_v2,
            {**v1_only,
             "covered_molecule_kmer_recall": 1,
             "covered_molecule_kmer_precision": 1,
             "covered_assembly_kmer_observed_fraction": 1,
             "covered_read_kmer_reliable_fraction": 1,
             "uncovered_molecule_kmer_recall": 0,
             "uncovered_molecule_kmer_precision": None,
             "uncovered_assembly_kmer_observed_fraction": None,
             "uncovered_read_kmer_reliable_fraction": 1},
        )
        # Stage attribution is real, not one shared record reused twice.
        self.assertNotEqual(with_v2["covered_molecule_kmer_recall"],
                            with_v2["uncovered_molecule_kmer_recall"])
        self.assertEqual(
            stage.v2_snapshot_values({"covered": self.v2,
                                      "uncovered": empty}),
            {"covered_molecule_kmer_recall": 1,
             "covered_molecule_kmer_precision": 1,
             "covered_assembly_kmer_observed_fraction": 1,
             "covered_read_kmer_reliable_fraction": 1,
             "uncovered_molecule_kmer_recall": 0,
             "uncovered_molecule_kmer_precision": None,
             "uncovered_assembly_kmer_observed_fraction": None,
             "uncovered_read_kmer_reliable_fraction": 1},
        )

    def test_absent_v2_artifact_is_missing_not_zero(self):
        missing = self.stages(covered=self.record(v2=None),
                              uncovered=self.record(v2=None))
        values = stage.snapshot_values(missing, include_v2=True)
        for prefix in stage.PRODUCTION_STAGES:
            self.assertIsNone(values[f"{prefix}_molecule_kmer_recall"])
            self.assertIsNone(values[f"{prefix}_molecule_kmer_precision"])
            self.assertIsNone(
                values[f"{prefix}_assembly_kmer_observed_fraction"])
            self.assertIsNone(
                values[f"{prefix}_read_kmer_reliable_fraction"])
        # An empty but valid assembly is a measured zero, not missing.
        empty = kmer.evaluate([], self.pairs, self.cfg)
        kmer.validate(empty)
        self.assertEqual(empty["values"]["molecule_kmer_recall"], 0)
        self.assertIsNone(empty["values"]["molecule_kmer_precision"])
        self.assertIsNone(empty["values"]["assembly_kmer_observed_fraction"])
        # The reliable fraction describes reads only, so an empty assembly
        # leaves it defined.
        self.assertEqual(empty["values"]["read_kmer_reliable_fraction"], 1)
        zero = stage.snapshot_values(
            self.stages(covered=self.record(v2=empty),
                        uncovered=self.record(v2=empty)),
            include_v2=True,
        )
        self.assertEqual(zero["covered_molecule_kmer_recall"], 0)
        self.assertIsNotNone(zero["covered_molecule_kmer_recall"])
        self.assertIsNone(zero["covered_molecule_kmer_precision"])
        self.assertIsNone(zero["covered_assembly_kmer_observed_fraction"])
        self.assertEqual(zero["covered_read_kmer_reliable_fraction"], 1)
        # No reads is unavailable, never zero, for both families.
        no_reads = kmer.evaluate([self.genome], [], self.cfg)
        v1_no_reads = evaluate([self.genome], [], self.cfg)
        self.assertEqual(no_reads["status"], "no_reads")
        self.assertIsNone(no_reads["values"]["molecule_kmer_recall"])
        self.assertIsNone(no_reads["values"]["molecule_kmer_precision"])
        self.assertIsNone(no_reads["values"]["assembly_kmer_observed_fraction"])
        self.assertIsNone(no_reads["values"]["read_kmer_reliable_fraction"])
        unavailable = stage.snapshot_values(
            self.stages(covered=self.record(v1=v1_no_reads, v2=no_reads),
                        uncovered=self.record(v1=v1_no_reads, v2=no_reads)),
            include_v2=True,
        )
        self.assertIsNone(unavailable["covered_molecule_kmer_recall"])
        self.assertIsNone(unavailable["covered_molecule_kmer_precision"])
        self.assertIsNone(unavailable["covered_assembly_kmer_observed_fraction"])
        self.assertIsNone(unavailable["covered_read_kmer_reliable_fraction"])
        self.assertIsNone(unavailable["covered_read_kmer_recall"])

    def test_ambiguous_and_empty_inputs(self):
        ambiguous = kmer.evaluate(["N" * 40], self.pairs, self.cfg)
        kmer.validate(ambiguous)
        self.assertGreater(ambiguous["counts"]["assembly_ambiguous_windows"], 0)
        self.assertEqual(ambiguous["values"]["molecule_kmer_recall"], 0)
        # Ambiguous assembly windows contribute no ACGT k-mers, so precision
        # denominator is empty (missing), not a measured zero.
        self.assertIsNone(ambiguous["values"]["molecule_kmer_precision"])
        self.assertIsNone(ambiguous["values"]["assembly_kmer_observed_fraction"])
        # Ambiguous assembly windows do not change the read-side fraction.
        self.assertEqual(ambiguous["values"]["read_kmer_reliable_fraction"], 1)
        values = stage.snapshot_values(
            self.stages(covered=self.record(v2=ambiguous),
                        uncovered=self.record(v2=ambiguous)),
            include_v2=True,
        )
        self.assertEqual(values["covered_molecule_kmer_recall"], 0)
        self.assertIsNone(values["covered_molecule_kmer_precision"])
        self.assertIsNone(values["covered_assembly_kmer_observed_fraction"])
        self.assertEqual(values["covered_read_kmer_reliable_fraction"], 1)
        # Reads with no usable ACGT window are missing evidence, not absence.
        n_pairs = [(("N" * 10, QUAL * 10), ("N" * 10, QUAL * 10))] * 5
        no_words = kmer.evaluate([self.genome], n_pairs, self.cfg)
        kmer.validate(no_words)
        self.assertIsNone(no_words["values"]["molecule_kmer_recall"])
        self.assertIsNone(no_words["values"]["molecule_kmer_precision"])
        self.assertIsNone(no_words["values"]["assembly_kmer_observed_fraction"])
        self.assertIsNone(no_words["values"]["read_kmer_reliable_fraction"])
        v1_no_words = evaluate([self.genome], n_pairs, self.cfg)
        values = stage.snapshot_values(
            self.stages(covered=self.record(v1=v1_no_words, v2=no_words),
                        uncovered=self.record(v1=v1_no_words, v2=no_words)),
            include_v2=True,
        )
        self.assertIsNone(values["covered_molecule_kmer_recall"])
        self.assertIsNone(values["covered_molecule_kmer_precision"])
        self.assertIsNone(values["covered_assembly_kmer_observed_fraction"])
        self.assertIsNone(values["covered_read_kmer_reliable_fraction"])
        none_vals = stage.v2_snapshot_values({"covered": None, "uncovered": None})
        self.assertIsNone(none_vals["covered_molecule_kmer_recall"])
        self.assertIsNone(none_vals["covered_molecule_kmer_precision"])
        self.assertIsNone(none_vals["covered_assembly_kmer_observed_fraction"])
        self.assertIsNone(none_vals["covered_read_kmer_reliable_fraction"])

    def test_old_snapshots_remain_backward_compatible(self):
        self.assertEqual(tuple(stage.SNAPSHOT_KEYS), tuple(sidecar.PUBLIC_VALUES))
        self.assertEqual(tuple(stage.V2_SNAPSHOT_KEYS),
                         ("molecule_kmer_recall", "molecule_kmer_precision",
                          "assembly_kmer_observed_fraction",
                          "read_kmer_reliable_fraction"))
        self.assertFalse(set(stage.SNAPSHOT_KEYS) & set(stage.V2_SNAPSHOT_KEYS))
        old = self.stages(covered=self.record(v2=None),
                          uncovered=self.record(v2=None))
        legacy = stage.snapshot_values(old)
        self.assertFalse(any(key.endswith("_molecule_kmer_recall")
                             or key.endswith("_molecule_kmer_precision")
                             or key.endswith("_assembly_kmer_observed_fraction")
                             or key.endswith("_read_kmer_reliable_fraction")
                             for key in legacy))
        extended = stage.snapshot_values(old, include_v2=True)
        self.assertEqual({k: v for k, v in extended.items()
                          if not k.endswith("_molecule_kmer_recall")
                          and not k.endswith("_molecule_kmer_precision")
                          and not k.endswith(
                              "_assembly_kmer_observed_fraction")
                          and not k.endswith(
                              "_read_kmer_reliable_fraction")}, legacy)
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
        self.assertFalse(any(key.endswith("_molecule_kmer_recall")
                             or key.endswith("_molecule_kmer_precision")
                             or key.endswith("_assembly_kmer_observed_fraction")
                             or key.endswith("_read_kmer_reliable_fraction")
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
        tampered = {**self.v2,
                    "values": {**self.v2["values"],
                               "molecule_kmer_recall": 0.5}}
        with self.assertRaises(ValueError):
            stage.v2_snapshot_values({"covered": tampered,
                                      "uncovered": tampered})
        bad_config = {**self.v2,
                      "config": {**self.v2["config"], "k": 0}}
        with self.assertRaises(ValueError):
            stage.v2_snapshot_values({"covered": bad_config,
                                      "uncovered": bad_config})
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
                             "v2": self.v2},
                 "uncovered": {"status": "unavailable", "report": None}},
                include_v2=True,
            )

    def test_proof_payload_sampling_and_claims(self):
        from benchmarks.assembler_bench import kmer_support as publication
        proof = {
            "schema": publication.SCHEMA,
            "policy": publication.POLICY,
            "binding_sha256": "a" * 64,
            "implementation": {"probe": "b" * 64},
            "pairs": self.v2["counts"]["pairs"],
            "status": self.v2["status"],
            "counts": self.v2["counts"],
            "values": self.v2["values"],
        }
        self.assertEqual(
            stage.v2_snapshot_values({"covered": proof, "uncovered": proof}),
            {"covered_molecule_kmer_recall": 1,
             "covered_molecule_kmer_precision": 1,
             "covered_assembly_kmer_observed_fraction": 1,
             "covered_read_kmer_reliable_fraction": 1,
             "uncovered_molecule_kmer_recall": 1,
             "uncovered_molecule_kmer_precision": 1,
             "uncovered_assembly_kmer_observed_fraction": 1,
             "uncovered_read_kmer_reliable_fraction": 1},
        )
        sampled = {**self.v2,
                   "sampling": {"method": "bottom-k",
                                "original_pair_count": 65}}
        stage.v2_snapshot_values({"covered": sampled, "uncovered": sampled})
        # A bottom-k record whose original count cannot reproduce the pair
        # denominator under the report's own max_pairs is tampered
        # provenance, however plausible the number looks: below the sample
        # it disagrees directly, and above the cap it implies a full sample
        # that the counts do not show.
        from dataclasses import replace
        capped_cfg = replace(self.cfg, max_pairs=10)
        capped = kmer.evaluate([self.genome], self.pairs[:10], capped_cfg)
        capped_sampled = {**capped,
                          "sampling": {"method": "bottom-k",
                                       "original_pair_count": 45}}
        stage.v2_snapshot_values({"covered": capped_sampled,
                                  "uncovered": capped_sampled})
        for bad in (
            {**self.v2, "sampling": {"method": "prefix",
                                     "original_pair_count": 45}},
            {**self.v2, "sampling": {"method": "bottom-k",
                                     "original_pair_count": 45}},
            {**self.v2, "sampling": {"method": "bottom-k",
                                     "original_pair_count": 1000}},
            {**self.v2, "sampling": "nonsense"},
            {**self.v2, "qualification_claim": True},
            {**self.v2, "policy": "other-policy"},
            # Mistyped configuration values that merely compare equal to
            # the canonical integers are not the canonical configuration:
            # the sibling v2 validators reject them, and so does this slot.
            {**self.v2, "config": {**self.v2["config"], "min_pairs": True}},
            {**self.v2, "config": {**self.v2["config"], "k": 7.0}},
        ):
            with self.assertRaises(ValueError):
                stage.v2_snapshot_values({"covered": bad, "uncovered": bad})

    def test_policy_schema_matches_v2_catalog_and_site(self):
        policy = stage.describe_v2_snapshot_policy()
        self.assertEqual(policy["schema"], kmer.SCHEMA)
        self.assertEqual(policy["policy"], kmer.POLICY)
        self.assertEqual(set(policy["metrics"]), set(stage.V2_SNAPSHOT_KEYS))
        self.assertTrue(set(stage.V2_SNAPSHOT_KEYS) <= set(kmer.VALUES))
        names = kmer_catalog.catalog()
        details = kmer_catalog.explanations()
        descriptions = (SITE / "metric_descriptions.js").read_text()
        categories = (SITE / "metric_categories.js").read_text()
        for prefix in stage.PRODUCTION_STAGES:
            for key in stage.V2_SNAPSHOT_KEYS:
                metric = policy["metrics"][key]
                label, unit = names[f"{prefix}_{key}"]
                self.assertTrue(label)
                self.assertEqual(metric["unit"], unit)
                self.assertEqual(metric["direction"], details[f"{prefix}_{key}"][3])
                self.assertTrue(details[f"{prefix}_{key}"][1])
                for field in ("unit", "direction", "denominator", "missing",
                              "model"):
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

    def test_observed_fraction_semantics_through_snapshot_surface(self):
        key = "covered_assembly_kmer_observed_fraction"

        def observed(contigs, pairs=None, cfg=None):
            report = kmer.evaluate(contigs,
                                   self.pairs if pairs is None else pairs,
                                   self.cfg if cfg is None else cfg)
            kmer.validate(report)
            values = stage.v2_snapshot_values(
                {"covered": report, "uncovered": report})
            return values[key], report

        # Perfect and reverse-complement assemblies: every word observed.
        self.assertEqual(observed([self.genome])[0], 1)
        self.assertEqual(observed([rc(self.genome)])[0], 1)
        # Exact duplicates and an internal tandem repeat add no new words.
        self.assertEqual(
            observed([self.genome, self.genome, rc(self.genome)])[0], 1)
        # A tandem repeat instead creates unobserved junction words.
        value, _ = observed([self.genome + self.genome])
        self.assertGreater(value, 0)
        self.assertLess(value, 1)
        # Fragmented exact substrings and two variants stay fully observed.
        mid = len(self.genome) // 2
        self.assertEqual(
            observed([self.genome[:mid + 6], self.genome[mid - 6:]])[0], 1)
        rng = random.Random(2024)
        second = "".join(rng.choice("ACGT") for _ in range(80))
        second_pairs = [((second[i:i + 10], QUAL * 10),
                         (rc(second[i + 6:i + 16]), QUAL * 10))
                        for i in range(len(second) - 15)]
        shared = self.pairs + second_pairs
        self.assertEqual(observed([self.genome, second], shared)[0], 1)
        # A wholly foreign assembly word set is present but unobserved: 0.
        self.assertEqual(observed(["TTTT" * 20])[0], 0)
        # Mixed correct + foreign: some words observed, strictly below 1.
        value, _ = observed([self.genome, "TTTT" * 20])
        self.assertGreater(value, 0)
        self.assertLess(value, 1)
        # One substitution, one deletion and one false join each create
        # unobserved junction words while the rest remains observed.
        flip = {"A": "C", "C": "G", "G": "T", "T": "A"}[self.genome[40]]
        substituted = self.genome[:40] + flip + self.genome[41:]
        for contigs in ([substituted], [self.genome[:30] + self.genome[36:]],
                        [self.genome[:30] + rc(self.genome[30:])]):
            value, report = observed(contigs)
            self.assertGreater(report["counts"]["assembly_kmers_absent"], 0)
            self.assertGreater(value, 0)
            self.assertLess(value, 1)
        # Low depth is not absent: with min_pairs=3 and two sampled pairs no
        # word is reliable (precision missing) yet observed words count here.
        from dataclasses import replace
        sparse_cfg = replace(self.cfg, min_pairs=3)
        sparse = [self.pairs[0], self.pairs[40]]
        value, report = observed([self.genome], sparse, sparse_cfg)
        self.assertGreater(report["counts"]["assembly_kmers_low_depth"], 0)
        self.assertGreater(report["counts"]["assembly_kmers_absent"], 0)
        self.assertIsNone(report["values"]["molecule_kmer_precision"])
        self.assertGreater(value, 0)
        self.assertLess(value, 1)
        # Foreign-only reads are usable evidence: assembly words are absent.
        foreign = "A" * 60
        foreign_pairs = [((foreign[i:i + 10], QUAL * 10),
                           (rc(foreign[i + 6:i + 16]), QUAL * 10))
                         for i in range(len(foreign) - 15)]
        self.assertEqual(observed([self.genome], foreign_pairs)[0], 0)
        # Tampering with the new value is rejected by evaluator validation.
        tampered = {**self.v2,
                    "values": {**self.v2["values"],
                               "assembly_kmer_observed_fraction": 0.5}}
        with self.assertRaises(ValueError):
            stage.v2_snapshot_values({"covered": tampered,
                                      "uncovered": tampered})

    def test_reliable_fraction_semantics_through_snapshot_surface(self):
        key = "covered_read_kmer_reliable_fraction"

        def reliable(contigs, pairs=None, cfg=None):
            report = kmer.evaluate(contigs,
                                   self.pairs if pairs is None else pairs,
                                   self.cfg if cfg is None else cfg)
            kmer.validate(report)
            values = stage.v2_snapshot_values(
                {"covered": report, "uncovered": report})
            return values[key], report

        # With the default threshold (min_pairs=1) every observed read word
        # is reliable, so the fraction is 1 for any assembly sharing reads.
        self.assertEqual(reliable([self.genome])[0], 1)
        # Reverse complement, duplicates, tandem repeats, fragments, two
        # variants, foreign, substituted, deleted and false-join assemblies
        # all share the same reads, so the read-side fraction is unchanged.
        mid = len(self.genome) // 2
        rng = random.Random(2024)
        second = "".join(rng.choice("ACGT") for _ in range(80))
        second_pairs = [((second[i:i + 10], QUAL * 10),
                         (rc(second[i + 6:i + 16]), QUAL * 10))
                        for i in range(len(second) - 15)]
        shared = self.pairs + second_pairs
        flip = {"A": "C", "C": "G", "G": "T", "T": "A"}[self.genome[40]]
        substituted = self.genome[:40] + flip + self.genome[41:]
        deleted = self.genome[:30] + self.genome[36:]
        false_join = self.genome[:30] + rc(self.genome[30:])
        for contigs, pairs in (
            ([rc(self.genome)], None),
            ([self.genome, self.genome, rc(self.genome)], None),
            ([self.genome + self.genome], None),
            ([self.genome[:mid + 6], self.genome[mid - 6:]], None),
            ([self.genome, second], shared),
            (["TTTT" * 20], None),
            ([self.genome, "TTTT" * 20], None),
            ([substituted], None),
            ([deleted], None),
            ([false_join], None),
        ):
            value, report = reliable(contigs, pairs)
            self.assertEqual(value, 1)
            self.assertEqual(report["values"]["read_kmer_reliable_fraction"], 1)
        # Empty assembly leaves the read-side fraction defined.
        value, report = reliable([])
        self.assertEqual(value, 1)
        # Foreign-only reads are usable evidence with the same threshold.
        foreign = "A" * 60
        foreign_pairs = [((foreign[i:i + 10], QUAL * 10),
                          (rc(foreign[i + 6:i + 16]), QUAL * 10))
                         for i in range(len(foreign) - 15)]
        self.assertEqual(reliable([self.genome], foreign_pairs)[0], 1)
        # Low depth is distinct from absent: with min_pairs=3 and two sampled
        # pairs no word is reliable, so the fraction is a measured 0.
        from dataclasses import replace
        sparse_cfg = replace(self.cfg, min_pairs=3)
        sparse = [self.pairs[0], self.pairs[40]]
        value, report = reliable([self.genome], sparse, sparse_cfg)
        self.assertEqual(value, 0)
        self.assertEqual(report["counts"]["reliable_read_kmers"], 0)
        self.assertGreater(report["counts"]["observed_read_kmers"], 0)
        # Exact duplicates never manufacture reliability.
        dup_cfg = replace(self.cfg, min_pairs=2)
        single = reliable([self.genome], [self.pairs[0]], dup_cfg)
        duplicated = reliable([self.genome], [self.pairs[0]] * 5, dup_cfg)
        self.assertEqual(single[0], 0)
        self.assertEqual(duplicated[0], 0)
        self.assertEqual(duplicated[1]["counts"]["duplicate_pairs"], 4)
        two = reliable([self.genome], [self.pairs[0], self.pairs[1]], dup_cfg)
        self.assertGreater(two[1]["counts"]["reliable_read_kmers"], 0)
        self.assertGreater(two[0], 0)
        # Missing stays missing, never zero.
        self.assertIsNone(reliable([self.genome], [])[0])
        n_pairs = [(("N" * 10, QUAL * 10), ("N" * 10, QUAL * 10))] * 5
        self.assertIsNone(reliable([self.genome], n_pairs)[0])
        # Tampering with the new value is rejected by evaluator validation.
        tampered = {**self.v2,
                    "values": {**self.v2["values"],
                               "read_kmer_reliable_fraction": 0.5}}
        with self.assertRaises(ValueError):
            stage.v2_snapshot_values({"covered": tampered,
                                      "uncovered": tampered})


if __name__ == "__main__":
    unittest.main()
