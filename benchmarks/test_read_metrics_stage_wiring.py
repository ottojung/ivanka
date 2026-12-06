"""Stage-policy wiring: shared-sample collection and snapshot display.

Conformance proof that the receipt-bound collectors already satisfy the
stage policy (one shared deterministic original-pair sample, identical
configuration, missing distinct from zero) and that the stage module maps
exactly onto the covered_/uncovered_ snapshot display categories.
Native contigs stay diagnostic-only and never enter snapshot diagnostics.
Synthetic fixtures only; no patient reads.
"""
import hashlib
import json
import random
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from benchmarks import read_metrics_stage_policy as stage
from benchmarks.assembler_bench import metric_catalog_read as catalog
from benchmarks.assembler_bench import px_cohort_scheduler as sched
from benchmarks.assembler_bench import read_metrics_sidecar as sidecar
from benchmarks.read_metrics_oracle import (
    Config,
    evaluate,
    original_pair_sample,
    rc,
)

SITE = Path(__file__).resolve().parents[1] / "site" / "bench"


class StageWiringTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / "px"
        self.folder = self.root / "outputs" / "test-PX-H001"
        self.folder.mkdir(parents=True)
        rng = random.Random(31337)
        self.genome = "".join(rng.choice("ACGT") for _ in range(60))
        self.reads = [Path(self.tmp.name) / ("mate%d.fq" % i) for i in (1, 2)]
        for mate, path in enumerate(self.reads, 1):
            seqs = [
                self.genome[i : i + 10]
                if mate == 1
                else rc(self.genome[i + 6 : i + 16])
                for i in range(45)
            ]
            path.write_text(
                "".join(
                    f"@id{i}/{mate}\n{s}\n+\nIIIIIIIIII\n" for i, s in enumerate(seqs)
                )
            )
        self.covered = self.folder / "conseq.csv"
        self.covered.write_text(
            "region,q-cutoff,consensus-percent-cutoff,offset,sequence\n"
            "seed,15,MAX,0," + self.genome + "\n"
        )
        self.uncovered = self.folder / "conseq_all.csv"
        self.uncovered.write_text(
            "seed,region,q-cutoff,consensus-percent-cutoff,seed-offset,sequence\n"
            "seed,,15,MAX,0," + self.genome + "\n"
        )
        self.arm = {
            "tool_id": "test",
            "cohort": "synthetic",
            "alias": "PX-H001",
            "source_commit": "a" * 40,
            "adapter_commit": "b" * 40,
            "image_sha256": "c" * 64,
            "input_sha256": {
                "R1": sidecar.sha(self.reads[0]),
                "R2": sidecar.sha(self.reads[1]),
            },
        }
        self.identifier = sched.receipt_id(self.arm)
        sched.record_outcome(
            self.root,
            self.arm,
            self.covered,
            "success",
            seconds=1,
            runner_receipt_sha256="d" * 64,
        )
        self.cfg = Config(k=7, min_pairs=1, insert_min=16, insert_max=16, max_pairs=50)

    def seal(self):
        seal = {
            "schema": "ivanka.retention.terminal.v1",
            "sealed": True,
            "source_hashes": {
                "receipt": sidecar.sha(sched.receipt_path(self.root, self.arm))
            },
            "metrics": {
                "outputs": {
                    "conseq.csv": {"sha256": sidecar.sha(self.covered)},
                    "conseq_all.csv": {"sha256": sidecar.sha(self.uncovered)},
                }
            },
        }
        path = self.folder / "terminal_evidence.json"
        raw = json.dumps(seal).encode()
        path.write_bytes(raw)
        (self.folder / "terminal_evidence.json.sha256").write_text(
            hashlib.sha256(raw).hexdigest() + "\n"
        )

    def test_collector_matches_shared_sample_stage_policy(self):
        self.seal()
        report = sidecar.collect(self.root, self.identifier, *self.reads, self.cfg)
        pairs, _ = original_pair_sample(*self.reads, self.cfg.max_pairs)
        expected = stage.evaluate_stages(
            {"covered": [self.genome], "uncovered": [self.genome]}, pairs, self.cfg
        )
        for name in stage.PRODUCTION_STAGES:
            self.assertEqual(report["stages"][name]["status"], "measured")
            self.assertEqual(
                report["stages"][name]["report"]["values"],
                expected[name]["values"],
            )
        denominators = {
            name: report["stages"][name]["report"]["counts"]["pairs"]
            for name in stage.PRODUCTION_STAGES
        }
        self.assertEqual(set(denominators.values()), {len(pairs)})
        self.assertEqual(
            stage.snapshot_values(report["stages"]),
            sidecar.public_values(report),
        )

    def test_unsealed_stage_stays_missing_not_zero(self):
        report = sidecar.collect(self.root, self.identifier, *self.reads, self.cfg)
        self.assertEqual(report["stages"]["uncovered"]["status"], "unavailable")
        values = stage.snapshot_values(report["stages"])
        for key in stage.SNAPSHOT_KEYS:
            self.assertIsNone(values[f"uncovered_{key}"])
            self.assertIsNotNone(values[f"covered_{key}"])
        pairs, _ = original_pair_sample(*self.reads, self.cfg.max_pairs)
        empty = stage.evaluate_stages({"uncovered": []}, pairs, self.cfg)
        self.assertEqual(empty["uncovered"]["values"]["read_kmer_recall"], 0)
        self.assertEqual(
            empty["uncovered"]["values"]["read_supported_continuity_nt"], 0
        )

    def test_native_stage_never_enters_snapshot(self):
        pairs, _ = original_pair_sample(*self.reads, self.cfg.max_pairs)
        native = stage.evaluate_stages(
            {"native": [self.genome], "covered": [self.genome]}, pairs, self.cfg
        )
        self.assertEqual(
            native["native"]["values"], native["covered"]["values"]
        )
        record = {"status": "measured", "report": native["native"]}
        with self.assertRaises(ValueError):
            stage.snapshot_values({"native": record, "covered": record})
        proof_keys = set(stage.snapshot_values(
            {
                "covered": {"status": "measured", "report": native["covered"]},
                "uncovered": {"status": "unavailable", "report": None},
            }
        ))
        self.assertFalse({k for k in proof_keys if k.startswith("native_")})

    def test_snapshot_keys_match_policy_catalog_and_site(self):
        self.assertEqual(tuple(stage.SNAPSHOT_KEYS), tuple(sidecar.PUBLIC_VALUES))
        policy = stage.describe_production_likelihood_policy()
        self.assertEqual(set(policy["metrics"]), set(stage.SNAPSHOT_KEYS))
        names = catalog.catalog()
        details = catalog.explanations()
        for prefix in stage.PRODUCTION_STAGES:
            for key in stage.SNAPSHOT_KEYS:
                label, unit = names[f"{prefix}_{key}"]
                self.assertTrue(label)
                self.assertEqual(unit, policy["metrics"][key]["unit"])
                self.assertEqual(details[f"{prefix}_{key}"][3],
                                 policy["metrics"][key]["direction"])
        descriptions = (SITE / "metric_descriptions.js").read_text()
        categories = (SITE / "metric_categories.js").read_text()
        for prefix in stage.PRODUCTION_STAGES:
            for key in stage.SNAPSHOT_KEYS:
                self.assertIn(f'"{prefix}_{key}"', descriptions)
                self.assertIn(f'"{prefix}_{key}"', categories)

    def test_snapshot_denominators_and_shape_are_fail_closed(self):
        pairs, _ = original_pair_sample(*self.reads, self.cfg.max_pairs)
        full = evaluate([self.genome], pairs, self.cfg)
        slim = evaluate([self.genome], pairs[:10], self.cfg)
        good = {"status": "measured", "report": full}
        with self.assertRaises(ValueError):
            stage.snapshot_values({"covered": good})
        with self.assertRaises(ValueError):
            stage.snapshot_values(
                {
                    "covered": good,
                    "uncovered": {"status": "measured", "report": slim},
                }
            )
        with self.assertRaises(ValueError):
            stage.snapshot_values(
                {
                    "covered": {"status": "pending", "report": None},
                    "uncovered": {"status": "unavailable", "report": None},
                }
            )
        with self.assertRaises(ValueError):
            stage.snapshot_values(
                {
                    "covered": {"status": "unavailable", "report": full},
                    "uncovered": {"status": "unavailable", "report": None},
                }
            )
        both_missing = stage.snapshot_values(
            {
                "covered": {"status": "unavailable", "report": None},
                "uncovered": {"status": "unavailable", "report": None},
            }
        )
        self.assertTrue(all(value is None for value in both_missing.values()))


if __name__ == "__main__":
    unittest.main()
