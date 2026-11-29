"""Hermetic tests for auditable, no-rerun diagnostic score recovery."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from assembler_bench import remap_runner as runner
from assembler_bench import remap_score_recovery as recovery
from reference_panel import panel_sha256


class ScoreRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.attempt = self.root / "attempt"
        self.attempt.mkdir()
        self.panel = self.root / "panel.json"
        self.panel_obj = [["ref-1", "ACGTACGTACGT"]]
        self.panel.write_text(json.dumps(self.panel_obj, separators=(",", ":"), ensure_ascii=True))
        self.panel_pin = panel_sha256(self.panel_obj)
        reads = self.root / "reads"
        reads.mkdir()
        (reads / "R1.fastq.gz").write_bytes(b"read one\n")
        (reads / "R2.fastq.gz").write_bytes(b"read two\n")
        case = runner.Case(
            alias="R001", cohort="real",
            r1_sha256=hashlib.sha256(b"read one\n").hexdigest(),
            r2_sha256=hashlib.sha256(b"read two\n").hexdigest(),
            reads_dir=str(reads), attempt_dir=str(self.attempt),
            timer=str(self.attempt / "timer.json"),
            cidfile=str(self.attempt / "cid"),
            storage_root=str(self.root / "store"), runroot=str(self.root / "run"),
            name="podman-name-remap-R001-test", stamp="20261128T000000Z",
            token="testtoken", r1_name="R1.fastq.gz", r2_name="R2.fastq.gz")
        with patch.object(runner, "PANEL_SHA256", self.panel_pin):
            self.plan = runner.plan_case(
                case, runner.input_manifest([case]), stamp="20261128T000000Z",
                token="testtoken")
        (self.attempt / "conseq.csv").write_text(
            "sample,region,q-cutoff,consensus-percent-cutoff,offset,sequence\n"
            "sample-x,HCV-3a,15,MAX,0,ACGTACGTACGT\n")
        (self.attempt / "timing.json").write_text(json.dumps({
            "timing_origin": "micall_in_container_monotonic_v1",
            "seconds": 12.5, "exit_code": 0}))
        (self.attempt / "execution.json").write_text(json.dumps({
            "status": "failed", "returncode": 0,
            "final_max_present": True,
            "final_max_sha256": hashlib.sha256(
                (self.attempt / "conseq.csv").read_bytes()).hexdigest()}))
        (self.attempt / "guarded-execution.json").write_text(json.dumps({
            "status": "finished", "unmount_verified": True,
            "bound_cid": "a" * 64,
            "guard_receipt": {
                "bound_cid": "a" * 64,
                "teardown": {"cid": "a" * 64, "container_removed": True,
                             "fresh_absence_check": True}}}))
        with patch.object(runner, "PANEL_SHA256", self.panel_pin):
            self.receipt = runner.build_receipt(
                self.plan, status="failed",
                failure_reason="posthoc_scoring_error:ValueError",
                outputs={"conseq_csv_sha256": hashlib.sha256(
                    (self.attempt / "conseq.csv").read_bytes()).hexdigest()})
        self.receipt_bytes = (self.attempt / "receipt.json").read_bytes() if (
            self.attempt / "receipt.json").exists() else None

    def test_recovers_score_without_touching_original_receipt(self):
        record = recovery.recover_score_from_retained(
            attempt_dir=self.attempt, receipt=self.receipt,
            panel_path=self.panel, expected_panel_sha=self.panel_pin,
            expected_source_commit=runner.SOURCE_COMMIT)
        self.assertEqual(record["schema"], recovery.RECOVERY_SCHEMA)
        self.assertEqual(record["qualification_claim"], "NONE")
        self.assertTrue(record["no_rerun"])
        self.assertEqual(record["original_receipt_sha256"],
                         self.receipt["receipt_sha256"])
        self.assertEqual(record["recovered_seconds"], 12.5)
        self.assertEqual(record["recovered_score"], 12.0)
        self.assertEqual(record["panel_sha256"], self.panel_pin)
        self.assertEqual(self.receipt["status"], "failed")
        self.assertIsNone(self.receipt["score"])

    def test_drifted_conseq_or_timing_fails_closed(self):
        (self.attempt / "conseq.csv").write_text("tampered\n")
        with self.assertRaisesRegex(ValueError, "final MAX digest drift"):
            recovery.recover_score_from_retained(
                attempt_dir=self.attempt, receipt=self.receipt,
                panel_path=self.panel)
        (self.attempt / "conseq.csv").write_text(
            "sample,region,q-cutoff,consensus-percent-cutoff,offset,sequence\n"
            "sample-x,HCV-3a,15,MAX,0,ACGTACGTACGT\n")
        (self.attempt / "timing.json").write_text(json.dumps({
            "timing_origin": "micall_in_container_monotonic_v1",
            "seconds": -1.0, "exit_code": 0}))
        with self.assertRaisesRegex(ValueError, "runtime is not finite"):
            recovery.recover_score_from_retained(
                attempt_dir=self.attempt, receipt=self.receipt,
                panel_path=self.panel)

    def test_drifted_guard_bounds_fail_closed_even_with_valid_receipt(self):
        drifted = dict(self.receipt)
        drifted["guard_bounds"] = dict(drifted["guard_bounds"])
        drifted["guard_bounds"]["wall_seconds"] = 10 ** 9
        drifted["receipt_sha256"] = runner.digest(
            {k: v for k, v in drifted.items() if k != "receipt_sha256"})
        with self.assertRaisesRegex(ValueError, "guard bounds disagree"):
            recovery.recover_score_from_retained(
                attempt_dir=self.attempt, receipt=drifted,
                panel_path=self.panel)

    def test_timing_origin_and_clean_execution_record_are_bound(self):
        record = recovery.recover_score_from_retained(
            attempt_dir=self.attempt, receipt=self.receipt,
            panel_path=self.panel)
        self.assertEqual(record["timing_origin"],
                         "micall_in_container_monotonic_v1")
        self.assertEqual(record["evidence_sha256"]["timing_json"],
                         hashlib.sha256(
                             (self.attempt / "timing.json").read_bytes()).hexdigest())
        self.assertEqual(record["evidence_sha256"]["execution_json"],
                         hashlib.sha256(
                             (self.attempt / "execution.json").read_bytes()).hexdigest())
        bad = json.loads((self.attempt / "timing.json").read_text())
        bad["timing_origin"] = "other"
        (self.attempt / "timing.json").write_text(json.dumps(bad))
        with self.assertRaisesRegex(ValueError, "timing origin drift"):
            recovery.recover_score_from_retained(
                attempt_dir=self.attempt, receipt=self.receipt,
                panel_path=self.panel)

    def test_wrong_panel_or_source_pin_fails_closed(self):
        other = self.root / "other-panel.json"
        other.write_text(json.dumps([["ref-1", "TTTTTTTTTTTT"]]))
        with self.assertRaisesRegex(ValueError, "panel digest drift"):
            recovery.recover_score_from_retained(
                attempt_dir=self.attempt, receipt=self.receipt,
                panel_path=other)
        with self.assertRaisesRegex(ValueError, "source commit disagrees"):
            recovery.recover_score_from_retained(
                attempt_dir=self.attempt, receipt=self.receipt,
                panel_path=self.panel, expected_source_commit="0" * 40)


if __name__ == "__main__":
    unittest.main()
