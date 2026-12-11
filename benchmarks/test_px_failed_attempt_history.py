"""An authorized third failure keeps both exact attempts, never one rewritten."""
import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from assembler_bench import px_cohort_ingest as ingest
from assembler_bench import px_cohort_scheduler as sched
from assembler_bench import px_failed_accounting as failed
from assembler_bench import px_history_validation as validation
from assembler_bench import px_measured_public as measured
from assembler_bench import px_retry_authorization as auth
from assembler_bench.current_inputs import PANEL, PHYSICAL_MANIFEST
from assembler_bench.public_view import PHYSICAL_SCORE
from test_kernel_accounting import record


class FailedAttemptHistoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.arm = {
            "tool_id": "minia", "cohort": "physical", "alias": "PX-R001",
            "input_sha256": {"R1": "a" * 64, "R2": "b" * 64},
            "source_commit": "c" * 40, "adapter_commit": "d" * 40,
            "image_sha256": "e" * 64}
        for _ in (1, 2):
            receipt = sched.record_outcome(
                self.root, self.arm, None, "failure",
                failure_reason="identity_lost", runner_receipt_sha256="f" * 64,
                runner_attestation={"kernel_accounting": record()})
        sched.write_resource(self.root, self.arm, receipt)
        self.previous = ingest._failed_case(
            self.root, sched.receipt_id(self.arm), receipt, self.arm,
            "real", "R001")
        guard = {auth.guard_source.RESERVE_SOURCE: "1" * 64}
        with patch.object(auth.guard_source, "verify", return_value=guard):
            auth.authorize(self.root, self.arm)
            auth.claim(self.root, self.arm)
        measured_record = record()
        measured_record["cgroup"]["memory.peak"] = "2097152"
        self.receipt = sched.record_outcome(
            self.root, self.arm, None, "failure", failure_reason="wall_limit",
            runner_receipt_sha256="f" * 64,
            runner_attestation={"kernel_accounting": measured_record})
        sched.write_resource(self.root, self.arm, self.receipt)
        self.candidate = ingest._failed_case(
            self.root, sched.receipt_id(self.arm), self.receipt, self.arm,
            "real", "R001")

    def test_third_failure_preserves_both_exact_attempts(self):
        self.assertEqual(self.previous["attempt"], 2)
        self.assertEqual(self.candidate["attempt"], 3)
        self.assertEqual([e["attempt"] for e in
                          self.candidate[failed.HISTORY_KEY]], [2])
        self.assertEqual(
            self.previous["failed_attempt_kernel"]["values"]["kernel_peak_memory_mib"],
            1.0)
        self.assertEqual(
            self.candidate["failed_attempt_kernel"]["values"]["kernel_peak_memory_mib"],
            2.0)
        cases = [copy.deepcopy(self.previous)]
        self.assertTrue(ingest.reconcile_case(
            cases, self.candidate, self.root, self.receipt))
        self.assertEqual(cases[0]["attempt"], 3)
        preserved = cases[0][failed.HISTORY_KEY][0]["case"]
        self.assertEqual(preserved, self.previous)
        failed.validate_history(cases[0])
        failed.verify_history(self.root, self.arm, cases[0])
        self.assertFalse(ingest.reconcile_case(
            cases, self.candidate, self.root, self.receipt))
        self.assertEqual(cases[0][failed.HISTORY_KEY][0]["case"],
                         self.previous)

    def test_tampered_preserved_attempt_is_refused(self):
        cases = [copy.deepcopy(self.previous)]
        ingest.reconcile_case(cases, self.candidate, self.root, self.receipt)
        path = sched.attempt_path(self.root, self.arm, 2)
        original = path.read_bytes()
        tampered = json.loads(original)
        tampered["kernel_accounting"]["cgroup"]["memory.peak"] = "3145728"
        sched._atomic_write(path, sched._json_bytes(tampered))
        with self.assertRaisesRegex(ValueError, "preserved failed attempt"):
            failed.verify_history(self.root, self.arm, cases[0])
        path.write_bytes(original)
        failed.verify_history(self.root, self.arm, cases[0])

    def test_archive_readback_keeps_both_attempts(self):
        checked = measured.check_case(self.previous, self.candidate)
        self.assertEqual(checked["attempt"], 3)
        self.assertEqual(checked[failed.HISTORY_KEY][0]["case"],
                         self.previous)
        version = {"image_sha256": self.arm["image_sha256"],
                   "source_commit": self.arm["source_commit"],
                   "adapter_commit": self.arm["adapter_commit"],
                   "measured_cases_sha256": "0" * 64, "cases": [checked]}
        validation.check_version(version)
        tampered = copy.deepcopy(checked)
        tampered[failed.HISTORY_KEY][0]["case"]["failed_attempt_kernel"][
            "values"]["kernel_peak_memory_mib"] = 9.0
        with self.assertRaises(ValueError):
            measured.check_case(
                tampered[failed.HISTORY_KEY][0]["case"], self.candidate)
        broken = copy.deepcopy(checked)
        broken[failed.HISTORY_KEY][0]["attempt"] = 3
        with self.assertRaisesRegex(ValueError, "invalid failed-attempt history"):
            validation.check_version(dict(version, cases=[broken]))

    def test_measured_snapshot_readback_rebinds_both_attempts(self):
        checked = measured.check_case(self.previous, self.candidate)
        snapshot = self.root / "measured-cases.json"
        sched._atomic_json(snapshot, [checked])
        marker = {"measured_cases_sha256": sched.sha256_file(snapshot)}
        item = {"id": self.arm["tool_id"], "image_sha256": self.arm["image_sha256"],
                "cases": [copy.deepcopy(self.previous)]}
        row = {"alias": "R001", "score": {self.arm["tool_id"]: None},
               "seconds": {self.arm["tool_id"]: None},
               "failures": [self.arm["tool_id"]], "outcome": "failure",
               "measurement_evidence": {self.arm["tool_id"]: {
                   "image_sha256": self.arm["image_sha256"]}},
               "diagnostics": {self.arm["tool_id"]:
                               self.previous["diagnostics"]}}
        report = {"runs": [{"cohort": "real", "samples": [row]}]}
        cases, pilot_only = measured.measured_cases(
            self.root, marker, item, report)
        self.assertEqual(pilot_only, [])
        self.assertEqual(cases[0]["attempt"], 3)
        self.assertEqual(cases[0][failed.HISTORY_KEY][0]["case"],
                         self.previous)

    def test_public_evidence_validation_accepts_exact_history(self):
        from assembler_bench import public_validation
        from assembler_bench.public_view import EVIDENCE_SCHEMA
        evidence = {"schema": EVIDENCE_SCHEMA,
                    "assemblers": [{"id": "minia", "status": "failed",
                                    "cases": [self.candidate]}],
                    "cohorts": {"real": {"assemblers": ["minia"]}}}
        self.assertEqual(public_validation.check_evidence(evidence), 1)
        tampered = copy.deepcopy(evidence)
        tampered["assemblers"][0]["cases"][0][failed.HISTORY_KEY][0][
            "attempt"] = 3
        with self.assertRaisesRegex(ValueError, "invalid failed-attempt history"):
            public_validation.check_evidence(tampered)

    def test_history_is_bound_to_its_own_manifest_and_panel(self):
        self.assertEqual(self.candidate["canonical_manifest_sha256"],
                         PHYSICAL_MANIFEST)
        self.assertEqual(self.candidate["reference_panel_sha256"], PANEL)
        self.assertEqual(self.candidate["score_origin"], PHYSICAL_SCORE)
        wrong = dict(self.candidate)
        wrong[failed.HISTORY_KEY] = [
            dict(self.candidate[failed.HISTORY_KEY][0],
                 case=dict(self.previous, canonical_alias="R002"))]
        with self.assertRaisesRegex(ValueError, "identity differs"):
            failed.validate_history(wrong)


if __name__ == "__main__":
    unittest.main()
