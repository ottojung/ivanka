"""Coherent release replay binds exact inputs and refuses self-declared passes."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from assembler_bench import resource_peak
from benchmarks.expanded import p0_release_readback as p0
from benchmarks.expanded import p0_p1_release_replay as replay
from benchmarks.expanded import p1_selected_qualification as p1
from benchmarks.expanded import p1_selected_readback as readback
from benchmarks.expanded.p1_full464_controller import sha256

COMMIT = "1cf107dae36c71a3b407669016ca68d51d5e7f4a"
IMAGE = "2" * 64
OTHER = "3" * 64
RAM_RECEIPT = {
    "schema": resource_peak.SCHEMA,
    "container_id": "run-1",
    "container_name": "ivanka-bench-synth-fixture-iva",
    "samples": 2,
    "observation_ended": True,
    "peak_tree_rss_bytes_sampled": 1234,
}


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, sort_keys=True) + "\n")
    return sha256(path)


def p0_report(*, resources, pass_value=True, seals=198, sample_errors=(),
              gate_errors=(), authority=False):
    return {
        "schema": p0.SCHEMA,
        "candidate": {"source_commit": COMMIT, "image": IMAGE},
        "physical_spec_sha256": p0.SPEC_PIN,
        "baseline_sha256": p0.BASELINE_PIN,
        "weight_registry_sha256": p0.WEIGHTS_PIN,
        "resource_snapshot": dict(resources),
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


def p1_report(*, resources, pass_value=True, authority=False, declared=None):
    return {
        "schema": p1.SCHEMA,
        "candidate": {"source": COMMIT, "image": IMAGE},
        "inventory_counts": {"original": 400, "replacement": 64,
                             "outstanding": 0, "total": 464},
        "witness_counts": {"original_registry_verified": 400,
                           "replacement_audit": {"verified": 64}},
        "truth_binding": {"all_parent_truth_unchanged": True},
        "selected_readback": {"pending_ivanka": []},
        "original_ram_evidence": dict(resources),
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
        self.root = Path(root).resolve()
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
        self.resources_dir = self.root / "resources"
        write(self.resources_dir / "run-1.json", RAM_RECEIPT)
        self.resource_records, self.resources = resource_peak.snapshot(
            self.resources_dir)
        self.files = {}
        for name in ("selection", "inventory", "original_registry", "plan"):
            path = self.root / f"{name}.json"
            self.files[name] = (path, write(path, {"fixture": name}))
        self.readback = self.root / "readback-spec.json"
        readback_pin = write(self.readback, {
            "schema": readback.SCHEMA, "qualification_claim": False,
            "candidate_source": COMMIT, "candidate_image": IMAGE,
            "inventory_path": str(self.files["inventory"][0]),
            "inventory_sha256": self.files["inventory"][1]})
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

    def p0(self, **changes):
        return p0_report(resources=self.resources, **changes)

    def p1(self, **changes):
        return p1_report(resources=self.resources, **changes)

    def receipt(self):
        overlay = {
            "path": "/copy/result.json", "sha256": "c" * 64,
            "plan_sha256": "d" * 64, "lease": "copy-fixture",
            "owner": "copy-fixture", "released": True,
            "fail_closed_events": 0, "image": IMAGE,
            "one_layer_overlay": True, "labels": {},
        }
        return {
            "schema": "ivanka.p1.portable-postbuild-receipt.v1",
            "receipt_sha256": sha256(self.receipt_path),
            "source_commit": COMMIT, "image": IMAGE,
            "portable_binary_sha256": "a" * 64,
            "portable_binary_path": "/build/ivanka",
            "role": "candidate", "image_identity_verified": True,
            "build_executed": True, "copy_overlay_result": overlay,
            "candidate_row": {"source_commit": COMMIT,
                              "portable_binary_sha256": "a" * 64},
        }


class CoherentReplay(unittest.TestCase):
    def replay(self, fixture, *, p0_fn=None, p1_fn=None, verifier=None):
        with patch.object(replay.p0, "DEFAULT_RESOURCES",
                          str(fixture.resources_dir)), \
             patch.object(replay.p1.readback.original, "DEFAULT_RESOURCES",
                          str(fixture.resources_dir)), \
             patch.object(replay.runner, "verify_portable_postbuild_receipt",
                          return_value=fixture.receipt()), \
             patch.object(replay.p0, "evaluate",
                          side_effect=p0_fn or (lambda *a: fixture.p0())), \
             patch.object(replay.p1, "evaluate",
                          side_effect=p1_fn or (lambda *a, **k: fixture.p1())):
            return replay.evaluate(
                fixture.spec_path, fixture.spec_pin,
                source_verifier=verifier or (lambda repository, commit: True))

    def test_positive_binds_outputs_and_preserves_p3(self):
        with TemporaryDirectory() as tmp:
            fixture = ReplayFixture(tmp)
            overlay = fixture.receipt()["copy_overlay_result"]
            report = self.replay(fixture)
        self.assertTrue(report["replay_pass"])
        self.assertFalse(report["tag_authorized"])
        self.assertFalse(report["launch_authority"])
        self.assertFalse(report["qualification_claim"])
        self.assertEqual(report["p0"]["report"]["resource_snapshot"],
                         fixture.resources)
        self.assertEqual(report["p1"]["original_ram_evidence"],
                         fixture.resources)
        self.assertEqual(report["copy_overlay_result"], overlay)
        self.assertEqual(report["p1"]["p3_missingness"]["deferred_count"], 1)
        self.assertEqual(report["p1"]["p3_missingness"]["deferred_counts"],
                         {"case:rival_ram_missing": 1})
        self.assertEqual(len(report["p0"]["report_sha256"]), 64)
        self.assertEqual(len(report["p1"]["report_sha256"]), 64)

    def test_spec_pin_and_strict_schema_required(self):
        with TemporaryDirectory() as tmp:
            fixture = ReplayFixture(tmp)
            with self.assertRaisesRegex(ValueError, "spec pin mismatch"):
                replay.evaluate(fixture.spec_path, "f" * 64,
                                source_verifier=lambda *a: True)
            fixture.spec["p0_pass"] = True
            fixture.write_spec()
            with self.assertRaisesRegex(ValueError, "replay spec schema"):
                replay.evaluate(fixture.spec_path, fixture.spec_pin,
                                source_verifier=lambda *a: True)

    def test_spec_path_must_be_canonical(self):
        with TemporaryDirectory() as tmp:
            fixture = ReplayFixture(tmp)
            alias = fixture.root / "spec-link.json"
            alias.symlink_to(fixture.spec_path)
            with self.assertRaisesRegex(ValueError, "replay spec.*canonical"):
                replay.evaluate(alias, fixture.spec_pin,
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
            with patch.object(replay.p0, "DEFAULT_RESOURCES",
                              str(fixture.resources_dir)), \
                 patch.object(replay.p1.readback.original, "DEFAULT_RESOURCES",
                              str(fixture.resources_dir)), \
                 patch.object(replay.runner, "verify_portable_postbuild_receipt",
                              return_value=receipt), \
                 self.assertRaisesRegex(ValueError, "receipt differs"):
                replay.evaluate(fixture.spec_path, fixture.spec_pin,
                                source_verifier=lambda *a: True)

    def test_receipt_digest_must_match_its_pin(self):
        with TemporaryDirectory() as tmp:
            fixture = ReplayFixture(tmp)
            receipt = fixture.receipt()
            receipt["receipt_sha256"] = "e" * 64
            with patch.object(replay.p0, "DEFAULT_RESOURCES",
                              str(fixture.resources_dir)), \
                 patch.object(replay.p1.readback.original, "DEFAULT_RESOURCES",
                              str(fixture.resources_dir)), \
                 patch.object(replay.runner, "verify_portable_postbuild_receipt",
                              return_value=receipt), \
                 self.assertRaisesRegex(ValueError, "receipt differs"):
                replay.evaluate(fixture.spec_path, fixture.spec_pin,
                                source_verifier=lambda *a: True)

    def test_incomplete_candidate_attempts_refused(self):
        with TemporaryDirectory() as tmp:
            fixture = ReplayFixture(tmp)
            with self.assertRaisesRegex(ValueError, "198 candidate attempts"):
                self.replay(fixture, p0_fn=lambda *a: fixture.p0(seals=197))

    def test_self_declared_p1_pass_not_trusted(self):
        with TemporaryDirectory() as tmp:
            fixture = ReplayFixture(tmp)
            with self.assertRaisesRegex(ValueError, "self-declared"):
                self.replay(fixture, p1_fn=lambda *a, **k: fixture.p1(
                    pass_value=False, declared=True))

    def test_numerical_failure_is_preserved_not_promoted(self):
        with TemporaryDirectory() as tmp:
            fixture = ReplayFixture(tmp)
            report = self.replay(
                fixture,
                p0_fn=lambda *a: fixture.p0(pass_value=False,
                                            sample_errors=["R001"]))
        self.assertFalse(report["replay_pass"])
        self.assertEqual(report["p0"]["errors"], ["R001"])

    def test_reader_authority_claim_refused(self):
        with TemporaryDirectory() as tmp:
            fixture = ReplayFixture(tmp)
            with self.assertRaisesRegex(ValueError, "release authority"):
                self.replay(fixture, p0_fn=lambda *a: fixture.p0(authority=True))

    def test_late_input_drift_refused(self):
        with TemporaryDirectory() as tmp:
            fixture = ReplayFixture(tmp)

            def mutate(*args):
                ledger = fixture.batch / "results.jsonl"
                ledger.write_text(ledger.read_text() + "drift\n")
                return fixture.p0()
            with self.assertRaisesRegex(ValueError, "drifted during replay"):
                self.replay(fixture, p0_fn=mutate)

    def test_late_resource_drift_refused(self):
        with TemporaryDirectory() as tmp:
            fixture = ReplayFixture(tmp)

            def drift(*args, **kwargs):
                write(fixture.resources_dir / "run-2.json",
                      {**RAM_RECEIPT, "container_id": "run-2",
                       "container_name": "ivanka-bench-synth-other-iva"})
                return fixture.p1()
            with self.assertRaisesRegex(ValueError, "resource snapshot drifted"):
                self.replay(fixture, p1_fn=drift)

    def test_p0_resource_snapshot_must_match_independent_observation(self):
        with TemporaryDirectory() as tmp:
            fixture = ReplayFixture(tmp)

            def other(*args):
                report = fixture.p0()
                report["resource_snapshot"]["manifest_sha256"] = "b" * 64
                return report
            with self.assertRaisesRegex(ValueError, "P0 resource snapshot differs"):
                self.replay(fixture, p0_fn=other)

    def test_p1_original_ram_evidence_must_match_independent_observation(self):
        with TemporaryDirectory() as tmp:
            fixture = ReplayFixture(tmp)

            def other(*args, **kwargs):
                report = fixture.p1()
                report["original_ram_evidence"]["manifest_sha256"] = "b" * 64
                return report
            with self.assertRaisesRegex(ValueError,
                                        "P1 original RAM evidence differs"):
                self.replay(fixture, p1_fn=other)

    def test_batch_path_must_resolve_without_symlink(self):
        with TemporaryDirectory() as tmp:
            fixture = ReplayFixture(tmp)
            alias = fixture.root / "batch-link"
            alias.symlink_to(fixture.batch, target_is_directory=True)
            fixture.spec["p0"]["batches"][0]["path"] = str(alias)
            fixture.write_spec()
            with self.assertRaisesRegex(ValueError, "P0 replay batch.*canonical"):
                self.replay(fixture)

    def test_duplicate_batch_path_refused(self):
        with TemporaryDirectory() as tmp:
            fixture = ReplayFixture(tmp)
            fixture.spec["p0"]["batches"].append(
                dict(fixture.spec["p0"]["batches"][0]))
            fixture.write_spec()
            with self.assertRaisesRegex(ValueError, "batch path is duplicated"):
                self.replay(fixture)

    def test_duplicate_p1_plan_path_refused(self):
        with TemporaryDirectory() as tmp:
            fixture = ReplayFixture(tmp)
            fixture.spec["p1"]["plans"].append(
                dict(fixture.spec["p1"]["plans"][0]))
            fixture.write_spec()
            with self.assertRaisesRegex(ValueError, "P1 replay path is duplicated"):
                self.replay(fixture)

    def test_duplicate_p1_plan_pin_refused(self):
        with TemporaryDirectory() as tmp:
            fixture = ReplayFixture(tmp)
            path = fixture.root / "second-plan.json"
            pin = write(path, {"fixture": "plan"})
            fixture.spec["p1"]["plans"].append({"path": str(path),
                                                "sha256": pin})
            fixture.write_spec()
            with self.assertRaisesRegex(ValueError,
                                        "replacement plan pin is duplicated"):
                self.replay(fixture)

    def test_p1_readback_must_select_same_image(self):
        with TemporaryDirectory() as tmp:
            fixture = ReplayFixture(tmp)
            write(fixture.readback, {
                "schema": readback.SCHEMA, "qualification_claim": False,
                "candidate_source": COMMIT, "candidate_image": OTHER,
                "inventory_path": str(fixture.files["inventory"][0]),
                "inventory_sha256": fixture.files["inventory"][1]})
            fixture.spec["p1"]["readback_spec"]["sha256"] = sha256(fixture.readback)
            fixture.write_spec()
            with self.assertRaisesRegex(ValueError, "does not select"):
                self.replay(fixture)

    def test_p1_readback_must_bind_pinned_inventory(self):
        with TemporaryDirectory() as tmp:
            fixture = ReplayFixture(tmp)
            write(fixture.readback, {
                "schema": readback.SCHEMA, "qualification_claim": False,
                "candidate_source": COMMIT, "candidate_image": IMAGE,
                "inventory_path": str(fixture.root / "other-inventory.json"),
                "inventory_sha256": fixture.files["inventory"][1]})
            fixture.spec["p1"]["readback_spec"]["sha256"] = sha256(fixture.readback)
            fixture.write_spec()
            with self.assertRaisesRegex(ValueError, "pinned inventory"):
                self.replay(fixture)


if __name__ == "__main__":
    unittest.main()
