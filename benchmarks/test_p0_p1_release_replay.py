"""Coherent release replay binds exact inputs and refuses self-declared passes."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from benchmarks.expanded import p0_release_readback as p0
from benchmarks.expanded import p0_p1_release_replay as replay
from benchmarks.expanded import p1_selected_qualification as p1
from benchmarks.expanded import p1_selected_readback as readback
from benchmarks.expanded.p1_full464_controller import sha256

COMMIT = "1cf107dae36c71a3b407669016ca68d51d5e7f4a"
IMAGE = "2" * 64
OTHER = "3" * 64


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, sort_keys=True) + "\n")
    return sha256(path)


def p0_report(*, pass_value=True, seals=198, sample_errors=(), gate_errors=(),
              authority=False):
    return {
        "schema": p0.SCHEMA,
        "candidate": {"source_commit": COMMIT, "image": IMAGE},
        "physical_spec_sha256": p0.SPEC_PIN,
        "baseline_sha256": p0.BASELINE_PIN,
        "weight_registry_sha256": p0.WEIGHTS_PIN,
        "terminal_seals": {f"R{i:03d}": {} for i in range(1, seals + 1)},
        "p0_numerical_pass": pass_value,
        "numerical_result": {
            "p0_pass": pass_value,
            "sample_errors": list(sample_errors),
            "gate": {
                "psi_minimum_exponent": 1,
                "errors": list(gate_errors),
                "candidate_images_by_cohort": {"real": [IMAGE]},
                "completeness": {"real": {"deferred_to_p3": ["R098:ram"],
                                          "complete": False}},
                "benchmark_complete": False,
            },
        },
        "qualification_claim": False,
        "tag_authorized": authority,
    }


def p1_report(*, pass_value=True, authority=False, declared=None):
    return {
        "schema": p1.SCHEMA,
        "candidate": {"source": COMMIT, "image": IMAGE},
        "inventory_counts": {"original": 400, "replacement": 64,
                             "outstanding": 0, "total": 464},
        "witness_counts": {"original_registry_verified": 400,
                           "replacement_audit": {"verified": 64}},
        "truth_binding": {"all_parent_truth_unchanged": True},
        "selected_readback": {"pending_ivanka": []},
        "original_ram_evidence": {"frozen": "ram-pin"},
        "numerical_result": {"pass": pass_value, "psi_minimum_exponent": 1,
                             "candidate_arm_sha256": [IMAGE],
                             "errors": ["case:rival"] if not pass_value else []},
        "p1_numerical_pass": pass_value if declared is None else declared,
        "completeness": {
            "all_464_candidate_attempts": True,
            "p3_deferred_count": 1,
            "p3_deferred_counts": {"case:rival_ram_missing": 1},
            "p3_deferred": [{"rival": "ABySS", "metric": "ram",
                             "reason": "missing"}],
            "full_release_complete": False,
        },
        "cohort_adopted": False,
        "qualification_claim": False,
        "tag_authorized": authority,
    }


class ReplayFixture:
    def __init__(self, root):
        self.root = Path(root)
        self.receipt_path = self.root / "receipt.json"
        write(self.receipt_path, {"fixture": "receipt"})
        self.batch = self.root / "p0-batch"
        self.batch_pins = {
            "prepared_manifest_sha256": write(
                self.batch / "prepared_manifest.json", {"fixture": "manifest"}),
            "results_sha256": write(
                self.batch / "results.jsonl", {"fixture": "ledger"}),
            "summary_sha256": write(
                self.batch / "summary.json", {"fixture": "summary"}),
        }
        self.readback = self.root / "readback-spec.json"
        readback_pin = write(self.readback, {
            "schema": readback.SCHEMA, "qualification_claim": False,
            "candidate_source": COMMIT, "candidate_image": IMAGE})
        self.files = {}
        for name in ("selection", "inventory", "original_registry", "plan"):
            path = self.root / f"{name}.json"
            self.files[name] = (path, write(path, {"fixture": name}))
        self.spec = {
            "schema": replay.SPEC_SCHEMA,
            "candidate": {
                "source_commit": COMMIT, "image": IMAGE,
                "portable_postbuild_receipt": {
                    "path": str(self.receipt_path), "sha256": sha256(self.receipt_path)},
            },
            "p0": {"batches": [{"path": str(self.batch), **self.batch_pins}]},
            "p1": {
                "selection": self.pin("selection"),
                "inventory": self.pin("inventory"),
                "original_registry": self.pin("original_registry"),
                "readback_spec": {"path": str(self.readback),
                                  "sha256": readback_pin},
                "plans": [self.pin("plan")],
            },
        }
        self.spec_path = self.root / "replay-spec.json"
        self.write_spec()

    def pin(self, name):
        path, pin = self.files[name]
        return {"path": str(path), "sha256": pin}

    def write_spec(self):
        self.spec_path.write_text(json.dumps(self.spec, sort_keys=True) + "\n")
        self.spec_pin = sha256(self.spec_path)

    def receipt(self):
        return {"source_commit": COMMIT, "image": IMAGE,
                "image_identity_verified": True, "build_executed": True,
                "copy_overlay_result": {"path": "/copy/result.json",
                                        "sha256": "c" * 64,
                                        "plan_sha256": "d" * 64}}


class CoherentReplay(unittest.TestCase):
    def replay(self, fixture, *, p0_fn=None, p1_fn=None, verifier=None):
        with patch.object(replay.runner, "verify_portable_postbuild_receipt",
                          return_value=fixture.receipt()), \
             patch.object(replay.p0, "evaluate",
                          side_effect=p0_fn or (lambda *a: p0_report())), \
             patch.object(replay.p1, "evaluate",
                          side_effect=p1_fn or (lambda *a, **k: p1_report())):
            return replay.evaluate(
                fixture.spec_path, fixture.spec_pin,
                source_verifier=verifier or (lambda repository, commit: True))

    def test_positive_binds_outputs_and_preserves_p3(self):
        with TemporaryDirectory() as tmp:
            report = self.replay(ReplayFixture(tmp))
        self.assertTrue(report["replay_pass"])
        self.assertFalse(report["tag_authorized"])
        self.assertFalse(report["launch_authority"])
        self.assertFalse(report["qualification_claim"])
        self.assertEqual(report["p1"]["p3_missingness"]["deferred_count"], 1)
        self.assertEqual(report["p1"]["p3_missingness"]["deferred_counts"],
                         {"case:rival_ram_missing": 1})
        self.assertEqual(len(report["p0"]["report_sha256"]), 64)
        self.assertEqual(len(report["p1"]["report_sha256"]), 64)

    def test_spec_pin_and_strict_schema_required(self):
        with TemporaryDirectory() as tmp:
            fixture = ReplayFixture(tmp)
            with patch.object(replay.runner, "verify_portable_postbuild_receipt",
                              return_value=fixture.receipt()), \
                 patch.object(replay.p0, "evaluate", return_value=p0_report()), \
                 patch.object(replay.p1, "evaluate", return_value=p1_report()), \
                 self.assertRaisesRegex(ValueError, "spec pin mismatch"):
                replay.evaluate(fixture.spec_path, "f" * 64,
                                source_verifier=lambda *a: True)
            fixture.spec["p0_pass"] = True
            fixture.write_spec()
            with self.assertRaisesRegex(ValueError, "replay spec schema"):
                replay.evaluate(fixture.spec_path, fixture.spec_pin,
                                source_verifier=lambda *a: True)

    def test_signed_source_required(self):
        with TemporaryDirectory() as tmp:
            fixture = ReplayFixture(tmp)
            with self.assertRaisesRegex(ValueError, "signed source"):
                self.replay(fixture, verifier=lambda repository, commit: False)

    def test_receipt_cannot_select_another_candidate(self):
        with TemporaryDirectory() as tmp:
            fixture = ReplayFixture(tmp)
            receipt = fixture.receipt()
            receipt["image"] = OTHER
            with patch.object(replay.runner, "verify_portable_postbuild_receipt",
                              return_value=receipt), \
                 self.assertRaisesRegex(ValueError, "receipt differs"):
                replay.evaluate(fixture.spec_path, fixture.spec_pin,
                                source_verifier=lambda *a: True)

    def test_incomplete_candidate_attempts_refused(self):
        with TemporaryDirectory() as tmp:
            fixture = ReplayFixture(tmp)
            with self.assertRaisesRegex(ValueError, "198 candidate attempts"):
                self.replay(fixture, p0_fn=lambda *a: p0_report(seals=197))

    def test_self_declared_p1_pass_not_trusted(self):
        with TemporaryDirectory() as tmp:
            fixture = ReplayFixture(tmp)
            with self.assertRaisesRegex(ValueError, "self-declared"):
                self.replay(fixture, p1_fn=lambda *a, **k: p1_report(
                    pass_value=False, declared=True))

    def test_numerical_failure_is_preserved_not_promoted(self):
        with TemporaryDirectory() as tmp:
            report = self.replay(
                ReplayFixture(tmp),
                p0_fn=lambda *a: p0_report(pass_value=False, sample_errors=["R001"]))
        self.assertFalse(report["replay_pass"])
        self.assertEqual(report["p0"]["errors"], ["R001"])

    def test_reader_authority_claim_refused(self):
        with TemporaryDirectory() as tmp:
            fixture = ReplayFixture(tmp)
            with self.assertRaisesRegex(ValueError, "release authority"):
                self.replay(fixture, p0_fn=lambda *a: p0_report(authority=True))

    def test_late_input_drift_refused(self):
        with TemporaryDirectory() as tmp:
            fixture = ReplayFixture(tmp)

            def mutate(*args):
                ledger = fixture.batch / "results.jsonl"
                ledger.write_text(ledger.read_text() + "drift\n")
                return p0_report()
            with self.assertRaisesRegex(ValueError, "drifted during replay"):
                self.replay(fixture, p0_fn=mutate)

    def test_p1_readback_must_select_same_image(self):
        with TemporaryDirectory() as tmp:
            fixture = ReplayFixture(tmp)
            write(fixture.readback, {
                "schema": readback.SCHEMA, "qualification_claim": False,
                "candidate_source": COMMIT, "candidate_image": OTHER})
            fixture.spec["p1"]["readback_spec"]["sha256"] = sha256(fixture.readback)
            fixture.write_spec()
            with self.assertRaisesRegex(ValueError, "does not select"):
                self.replay(fixture)


if __name__ == "__main__":
    unittest.main()
