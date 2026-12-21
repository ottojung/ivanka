"""Legacy public observations cannot silently become cohort measurements."""
import copy
import unittest

from assembler_bench import px_legacy_history as legacy
from assembler_bench import px_timing_semantics as timing
from assembler_bench import px_measured_public as public


class LegacyHistoryTests(unittest.TestCase):
    def setUp(self):
        self.pair = {"R1": "1" * 64, "R2": "2" * 64}
        self.canonical = {
            "canonical_alias": "R053", "cohort": "real", "score": 298.0,
            "canonical_manifest_sha256": "3" * 64,
            "reference_panel_sha256": "4" * 64, "score_origin": "score",
            "outcome": "success", "image_sha256": "5" * 64,
            "source_commit": "6" * 40, "adapter_commit": "7" * 40,
            "input_sha256": self.pair, "output_sha256": "8" * 64,
            "attempt": 1, timing.RUNTIME_KEY: 11.25,
            "diagnostics": {"kernel_peak_memory_mib": 10},
        }
        self.old = {k: self.canonical[k] for k in (
            "canonical_alias", "cohort", "score", "canonical_manifest_sha256",
            "reference_panel_sha256", "score_origin")}
        self.old.update({
            "read_sha256": self.pair, "paired_input_sha256": "9" * 64,
            timing.LAUNCHER_KEY: 13.32, timing.ORIGIN_KEY: timing.LEGACY_ORIGIN,
            "binding_receipts": 3, "diagnostics": {"peak_ram_observed_mib": None},
        })
        self.pilot = {
            "schema": "ivanka.exploratory.pilot.receipt.v1", "tool_id": "idba-ud",
            **{k: self.canonical[k] for k in (
                "image_sha256", "source_commit", "adapter_commit")},
            "physical": {
                "status": "success", "canonical_alias": "PX-R053",
                "read_sha256": self.pair, "source_input_sha256": "9" * 64,
                "canonical_manifest_sha256": "3" * 64,
                "observed_total_wall_seconds": 13.32,
                "pilot_container_removed": True, "conseq_sha256": "8" * 64,
            },
        }
        self.sha = "a" * 64

    def test_legacy_failure_preserves_old_shape(self):
        canonical = dict(self.canonical, outcome="failure", score=None,
                         runtime_seconds=None, failure_reason="crash")
        old = {k: v for k, v in canonical.items()
               if k not in ("attempt", timing.RUNTIME_KEY)}
        result = public.check_case(old, canonical)
        self.assertEqual(result[legacy.KEY]["case"], old)
        self.assertEqual(result[legacy.KEY]["kind"], "legacy_attempt_metadata")
        legacy.validate(result, {})
        with self.assertRaises(ValueError):
            public.check_case(dict(old, failure_reason="timeout"), canonical)

    def test_bound_pilot_keeps_distinct_timing(self):
        result = public.check_case(self.old, self.canonical,
                                   pilot=self.pilot, tool="idba-ud", pilot_sha=self.sha)
        self.assertEqual(result[timing.RUNTIME_KEY], 11.25)
        self.assertEqual(result[legacy.KEY]["case"][timing.LAUNCHER_KEY], 13.32)
        self.assertEqual(result[legacy.KEY]["case"], self.old)
        legacy.validate(result, {"previous_pilot_sha256": self.sha})
        with self.assertRaises(ValueError):
            legacy.validate(result, {"previous_pilot_sha256": "b" * 64})

    def test_mismatch_refused(self):
        for key, value in (("score", 299), ("peak_ram_observed_mib", 1),
                           ("image_sha256", "b" * 64), ("read_sha256", {})):
            with self.subTest(key=key), self.assertRaises(ValueError):
                public.check_case(dict(self.old, **{key: value}), self.canonical,
                                  pilot=self.pilot, tool="idba-ud", pilot_sha=self.sha)
        for key, value in (("adapter_commit", "0" * 40), ("image_sha256", "0" * 64)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                public.check_case(self.old, self.canonical,
                                  pilot=dict(self.pilot, **{key: value}),
                                  tool="idba-ud", pilot_sha=self.sha)
        wrong = copy.deepcopy(self.pilot)
        wrong["physical"]["source_input_sha256"] = "b" * 64
        with self.assertRaises(ValueError):
            public.check_case(self.old, self.canonical, pilot=wrong,
                              tool="idba-ud", pilot_sha=self.sha)
        with self.assertRaises(ValueError):
            public.check_case(self.old, self.canonical)

    def test_non_mapping_snapshot_refused(self):
        with self.assertRaises(ValueError):
            legacy.validate(dict(self.canonical, previous_publication=[]), {})

    def test_pilot_only_binds_identity_without_fake_indexed_case(self):
        item = dict(self.canonical, id="idba-ud")
        observation = legacy.pilot_only(self.old, item, self.pilot, self.sha)
        self.assertEqual(observation["case"], self.old)
        self.assertNotIn("outcome", observation["case"])
        for key, value in (("launcher_seconds", 13.4),
                           ("canonical_manifest_sha256", "b" * 64)):
            with self.assertRaises(ValueError):
                legacy.pilot_only(dict(self.old, **{key: value}), item,
                                  self.pilot, self.sha)

    def test_legacy_success_missing_attempt_preserved(self):
        old = dict(self.canonical)
        del old["attempt"]
        result = public.check_case(old, self.canonical)
        self.assertEqual(result[legacy.KEY]["case"], old)
        legacy.validate(result, {})
        with self.assertRaises(ValueError):
            public.check_case(dict(old, runtime_seconds=None), self.canonical)

    def _read_metrics_case(self):
        from dataclasses import asdict
        from benchmarks.read_metrics_oracle import Config
        from assembler_bench import read_metrics_sidecar as sidecar
        stages = {"covered": {
            "status": "measured",
            "source_sha256": {"conseq.csv": self.canonical["output_sha256"]},
            "counts": {"pairs": 5, "reliable_kmers": 4, "assembly_kmers": 4,
                       "shared_kmers": 2, "tolerant_compatible_pairs": 1},
            "values": {"seeded_mean_pair_nll_upper_bound": 1.5,
                       "read_kmer_recall": 0.5, "read_kmer_precision": 0.5,
                       "read_supported_continuity_nt": 10.0,
                       "paired_read_consistency": 0.2},
            "provenance": "execution_pinned"}, "uncovered": {
            "status": "unavailable", "source_sha256": {}, "counts": {},
            "values": {}, "provenance": "no_verified_retained_stage"}}
        proof = {
            "schema": sidecar.SCHEMA, "sidecar_sha256": "d" * 64,
            "source": {"tool": "idba-ud", "cohort": "real", "alias": "R053",
                       "image_sha256": self.canonical["image_sha256"],
                       "reads": self.pair,
                       "covered_sha256": self.canonical["output_sha256"],
                       "receipt_file_sha256": "c" * 64},
            "config": asdict(Config()), "implementation": sidecar.code_identity(),
            "sampling": {"method": "bottom-k", "sampled_pairs": 5,
                         "original_pair_count": 5},
            "stages": stages, "terminal_seal_sha256": None,
            "sibling_registry_sha256": None}
        diagnostics = {stage + "_" + key: value
                       for stage, record in stages.items()
                       for key, value in record["values"].items()}
        old = dict(self.canonical, read_metrics_evidence=proof,
                   diagnostics=dict(self.canonical["diagnostics"], **diagnostics))
        return old, proof

    def test_verified_read_metrics_extension_preserved(self):
        old, _ = self._read_metrics_case()
        result = public.check_case(old, self.canonical, tool="idba-ud",
                                   receipt_sha256="c" * 64)
        self.assertEqual(result[legacy.KEY]["kind"], "legacy_read_metrics")
        self.assertEqual(result[legacy.KEY]["case"], old)
        self.assertEqual(result[legacy.KEY]["tool"], "idba-ud")
        legacy.validate(result, {})

    def test_read_metrics_extension_refusals(self):
        old, proof = self._read_metrics_case()
        # No tool identity, no preservation.
        with self.assertRaises(ValueError):
            public.check_case(old, self.canonical)
        # The proof must belong to the exact archived receipt.
        with self.assertRaises(ValueError):
            public.check_case(old, self.canonical, tool="idba-ud",
                              receipt_sha256="b" * 64)
        # A derived diagnostic value cannot be edited independently.
        tampered = dict(old, diagnostics=dict(old["diagnostics"],
                                              covered_read_kmer_recall=0.75))
        with self.assertRaises(ValueError):
            public.check_case(tampered, self.canonical, tool="idba-ud")
        # The archived case stays authoritative on every shared key.
        with self.assertRaises(ValueError):
            public.check_case(old, dict(self.canonical, score=299.0),
                              tool="idba-ud")
        # Extra unproven top-level fields are not a read-metrics extension.
        with self.assertRaises(ValueError):
            public.check_case(dict(old, note="extra"), self.canonical,
                              tool="idba-ud")
        # A structurally valid but unverified proof is refused.
        broken = copy.deepcopy(proof)
        broken["stages"]["covered"]["values"]["read_kmer_recall"] = 0.25
        with self.assertRaises(ValueError):
            public.check_case(dict(old, read_metrics_evidence=broken),
                              self.canonical, tool="idba-ud")
        # A preserved record cannot smuggle a different shape.
        result = public.check_case(old, self.canonical, tool="idba-ud")
        for bad in (dict(result, previous_publication=dict(result[legacy.KEY],
                                                           tool=None)),
                    dict(result, previous_publication=dict(result[legacy.KEY],
                                                          kind="legacy_pilot"))):
            with self.assertRaises(ValueError):
                legacy.validate(bad, {})
