"""Snapshot-display delegation: publication display values via stage policy.

Locks that `read_metrics_publication.proof_values` (the mapping attached
to case diagnostics for the snapshot/website) delegates to
`read_metrics_stage_policy.proof_snapshot_values` with byte-identical
results on every valid proof shape, and that the delegation is
fail-closed where the legacy inline comprehension was silent.
Also pins the `read-metrics-production-v1` likelihood policy wording
(units, direction, denominator, missingness, approximate labeling) and
records why the receipt-bound collectors stay byte-untouched.
Synthetic fixtures only; no patient reads.
"""
import random
import unittest
from dataclasses import asdict, replace
from pathlib import Path

from benchmarks import read_metrics_stage_policy as stage
from benchmarks.assembler_bench import metric_catalog_read as catalog
from benchmarks.assembler_bench import read_metrics_publication as pub
from benchmarks.assembler_bench import read_metrics_sidecar as sidecar
from benchmarks.assembler_bench import read_metrics_policy as policy
from benchmarks.read_metrics_oracle import Config, evaluate, rc


def legacy_proof_values(proof):
    """The pre-delegation inline mapping, kept as a behavior oracle."""
    return {s + "_" + k: v for s, r in proof["stages"].items()
            if r["status"] == "measured"
            for k, v in r["values"].items() if v is not None}


class SnapshotDelegationTests(unittest.TestCase):
    def setUp(self):
        rng = random.Random(20261206)
        self.genome = "".join(rng.choice("ACGT") for _ in range(60))
        self.cfg = Config(k=7, min_pairs=1, insert_min=16,
                          insert_max=16, max_pairs=50)
        self.pairs = [
            ((self.genome[i:i + 10], "I" * 10),
             (rc(self.genome[i + 6:i + 16]), "I" * 10))
            for i in range(45)
        ]

    def proof(self, covered_seqs, uncovered_status="measured"):
        covered = evaluate(list(covered_seqs), self.pairs, self.cfg)
        stages = {
            "covered": {
                "status": "measured",
                "source_sha256": {"conseq.csv": "a" * 64},
                "provenance": "execution_pinned",
                "counts": {k: covered["counts"][k]
                           for k in policy.COUNT_KEYS},
                "values": {k: covered["values"][k]
                           for k in sidecar.PUBLIC_VALUES},
            },
        }
        if uncovered_status == "measured":
            uncovered = evaluate([self.genome], self.pairs, self.cfg)
            stages["uncovered"] = {
                "status": "measured",
                "source_sha256": {"conseq_all.csv": "b" * 64},
                "provenance": "execution_pinned",
                "counts": {k: uncovered["counts"][k]
                           for k in policy.COUNT_KEYS},
                "values": {k: uncovered["values"][k]
                           for k in sidecar.PUBLIC_VALUES},
            }
        else:
            stages["uncovered"] = {
                "status": "unavailable",
                "source_sha256": {},
                "provenance": "no_verified_retained_stage",
                "counts": {},
                "values": {},
            }
        return {"stages": stages}

    def test_delegated_display_matches_legacy_mapping(self):
        for proof in (self.proof([self.genome]),
                      self.proof([self.genome], "unavailable"),
                      self.proof([], "unavailable")):
            self.assertEqual(pub.proof_values(proof),
                             stage.proof_snapshot_values(proof["stages"]))
            self.assertEqual(pub.proof_values(proof),
                             legacy_proof_values(proof))

    def test_missing_stays_absent_while_empty_scores_zero(self):
        partial = self.proof([self.genome], "unavailable")
        values = pub.proof_values(partial)
        self.assertFalse(any(k.startswith("uncovered_") for k in values))
        self.assertTrue(any(k.startswith("covered_") for k in values))
        empty = self.proof([], "unavailable")
        empty_values = pub.proof_values(empty)
        self.assertEqual(empty_values["covered_read_kmer_recall"], 0)
        self.assertEqual(empty_values["covered_read_supported_continuity_nt"], 0)
        self.assertIn("covered_read_kmer_recall", empty_values)

    def test_both_unavailable_yields_no_display_values(self):
        proof = self.proof([self.genome], "unavailable")
        proof["stages"]["covered"] = {
            "status": "unavailable", "source_sha256": {},
            "provenance": "no_verified_retained_stage",
            "counts": {}, "values": {},
        }
        self.assertEqual(pub.proof_values(proof), {})
        self.assertEqual(stage.proof_snapshot_values(proof["stages"]), {})

    def test_delegation_is_fail_closed(self):
        good = self.proof([self.genome])
        slim_counts = dict(good["stages"]["covered"]["counts"])
        slim_counts["pairs"] = len(self.pairs[:10])
        mismatched = {
            "covered": good["stages"]["covered"],
            "uncovered": {**good["stages"]["uncovered"],
                          "counts": slim_counts},
        }
        with self.assertRaises(ValueError):
            stage.proof_snapshot_values(mismatched)
        with self.assertRaises(ValueError):
            pub.proof_values({"stages":mismatched})
        with self.assertRaises(ValueError):
            stage.proof_snapshot_values({"covered": good["stages"]["covered"]})
        native = dict(good["stages"])
        native["native"] = native["covered"]
        with self.assertRaises(ValueError):
            stage.proof_snapshot_values(native)
        missing_key = {k: dict(v) for k, v in good["stages"].items()}
        missing_key["covered"] = dict(missing_key["covered"])
        missing_key["covered"]["values"] = {
            k: v for k, v in missing_key["covered"]["values"].items()
            if k != "read_kmer_recall"
        }
        with self.assertRaises(ValueError):
            stage.proof_snapshot_values(missing_key)
        no_counts = {k: dict(v) for k, v in good["stages"].items()}
        no_counts["covered"] = dict(no_counts["covered"], counts={})
        with self.assertRaises(ValueError):
            stage.proof_snapshot_values(no_counts)
        bad_status = {k: dict(v) for k, v in good["stages"].items()}
        bad_status["covered"] = dict(bad_status["covered"], status="pending")
        with self.assertRaises(ValueError):
            stage.proof_snapshot_values(bad_status)
        with self.assertRaises(ValueError):
            stage.proof_snapshot_values({})

    def test_publication_rejects_malformed_stages_before_attachment(self):
        from unittest.mock import patch
        proof = self.proof([self.genome])
        with patch.object(pub, "proof_snapshot_values", wraps=stage.proof_snapshot_values) as flatten:
            self.assertEqual(pub.proof_values(proof), legacy_proof_values(proof))
            flatten.assert_called_once_with(proof["stages"])
        for n in (True, -1, 1.0, None):
            bad = self.proof([self.genome])
            bad["stages"]["covered"]["counts"]["pairs"] = n
            with self.assertRaises(ValueError):
                pub.proof_values(bad)
        bad = self.proof([self.genome], "unavailable")
        bad["stages"]["uncovered"]["values"]["read_kmer_recall"] = 0
        with self.assertRaises(ValueError):
            pub.proof_values(bad)
        bad = self.proof([self.genome])
        bad["stages"]["covered"]["values"]["unreviewed_metric"] = 1
        with self.assertRaises(ValueError):
            pub.proof_values(bad)

    def test_shared_key_list_between_collector_policy_and_display(self):
        self.assertEqual(tuple(stage.SNAPSHOT_KEYS),
                         tuple(sidecar.PUBLIC_VALUES))
        proof = self.proof([self.genome])
        for key in stage.SNAPSHOT_KEYS:
            self.assertIn(f"covered_{key}", pub.proof_values(proof))
            self.assertIn(f"uncovered_{key}", pub.proof_values(proof))
        self.assertEqual(set(pub.METRICS),
                         {f"{p}_{k}" for p in stage.PRODUCTION_STAGES
                          for k in stage.SNAPSHOT_KEYS})

    def test_production_policy_pin_matches_catalog(self):
        cfg = stage.production_config()
        self.assertEqual(asdict(cfg), asdict(Config()))
        stage.require_production_config(cfg)
        for field, value in (("k", 21), ("noise", 0.02),
                             ("max_pairs", 10), ("insert_max", 700)):
            with self.assertRaises(ValueError):
                stage.require_production_config(replace(cfg, **{field: value}))
        described = stage.describe_production_likelihood_policy()
        self.assertEqual(described["schema"], stage.PRODUCTION_POLICY_VERSION)
        self.assertEqual(described["schema"], "read-metrics-production-v1")
        names = catalog.catalog()
        details = catalog.explanations()
        for key in stage.SNAPSHOT_KEYS:
            metric = described["metrics"][key]
            for prefix in stage.PRODUCTION_STAGES:
                label, unit = names[f"{prefix}_{key}"]
                self.assertTrue(label)
                self.assertEqual(unit, metric["unit"])
                self.assertEqual(details[f"{prefix}_{key}"][3],
                                 metric["direction"])
                self.assertTrue(details[f"{prefix}_{key}"][1])
            for field in ("unit", "direction", "denominator", "missing"):
                self.assertTrue(metric[field], f"{key}.{field}")
        approx = described["approximations"] + described["generative_model"]
        self.assertIn("UPPER BOUND", approx)
        self.assertIn("never an exact likelihood", approx)
        self.assertIn("1%", described["generative_model"])
        self.assertIn("collapsed", described["generative_model"])

    def test_collector_science_untouched_and_unpinned_to_stage_module(self):
        policy.require_implementation(sidecar.code_identity(), asdict(Config()))
        source = Path(sidecar.__file__).read_text()
        self.assertNotIn("stage_policy", source)
        self.assertNotIn("snapshot_values", source)


if __name__ == "__main__":
    unittest.main()
