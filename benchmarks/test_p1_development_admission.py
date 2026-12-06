import copy
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from benchmarks.expanded import p1_development_admission as a


class DevelopmentAdmissionTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root/"plan.json"
        self.plan = {"case": "case-bg180", "source_commit": "a"*40,
                     "artifact_sha256": "b"*64, "evidence_root": str(self.root),
                     "calibration_plan_sha256": "c"*64}
        self.path.write_text(json.dumps(self.plan))
        self.pin = hashlib.sha256(self.path.read_bytes()).hexdigest()
        self.legacy = {**{k:self.plan[k] for k in
                          ("case", "source_commit", "artifact_sha256")},
                       "qualification_claim": False, "plan_sha256": self.pin,
                       "diagnostic_sha256": "d"*64,
                       "output_sha256": {"conseq.csv": "e"*64},
                       "calibration": {"candidate_root": str(self.root),
                                       "plan_sha256": "c"*64,
                                       "cases": {"case-bg180": {
                                           "parent_id": "case",
                                           "candidate_manifest_sha256": "f"*64,
                                           "candidate_sha256": {a.TRUTH: "1"*64}}}}}
        self.hybrid = {k:self.legacy[k] for k in
                       ("case", "source_commit", "artifact_sha256",
                        "qualification_claim", "plan_sha256", "diagnostic_sha256")}
        self.hybrid.update(execution_status="success", input_sha256="2"*64,
                           manifest_sha256="f"*64, truth_sha256="1"*64,
                           covered_sha256="e"*64, status="success", score=9800,
                           score_origin="raw_multitruth_exclusive_alignment_v1")

    def test_pass_is_explicitly_not_canonical(self):
        with patch.object(a.readback, "verify_hybrid",
                          return_value=(self.legacy, self.hybrid)), \
                patch.object(a.admission, "assess", return_value={"pass": True}) as assess:
            report = a.verify(self.path, self.pin)
        self.assertTrue(report["admission"]["pass"])
        self.assertFalse(report["qualification_claim"])
        self.assertFalse(report["canonical_admission_witness"])
        self.assertEqual(report["alignment_score"], 9800)
        assess.assert_called_once_with(self.root/"outputs",
                                       self.root/"case-bg180"/a.TRUTH,
                                       expected_output="e"*64, expected_truth="1"*64)

    def test_missing_raw_score_does_not_prevent_admission_diagnostic(self):
        hybrid = {**self.hybrid, "score": None, "status": "alignment_unavailable"}
        with patch.object(a.readback, "verify_hybrid", return_value=(self.legacy, hybrid)), \
                patch.object(a.admission, "assess", return_value={"pass": False}):
            report = a.verify(self.path, self.pin)
        self.assertFalse(report["admission"]["pass"])
        self.assertIsNone(report["alignment_score"])

    def test_cross_bound_evidence_refused(self):
        for key in ("case", "source_commit", "artifact_sha256", "plan_sha256",
                    "diagnostic_sha256", "manifest_sha256", "truth_sha256",
                    "covered_sha256", "qualification_claim", "execution_status"):
            with self.subTest(key=key), patch.object(
                    a.readback, "verify_hybrid",
                    return_value=(self.legacy, {**self.hybrid, key: "wrong"})), \
                    patch.object(a.admission, "assess") as assess:
                with self.assertRaises(ValueError):
                    a.verify(self.path, self.pin)
                assess.assert_not_called()

    def test_missing_calibration_refused(self):
        legacy = copy.deepcopy(self.legacy)
        legacy.pop("calibration")
        with patch.object(a.readback, "verify_hybrid", return_value=(legacy, self.hybrid)):
            with self.assertRaisesRegex(ValueError, "calibration overlay required"):
                a.verify(self.path, self.pin)

    def test_plan_mutation_refused(self):
        self.path.write_text("{}")
        with patch.object(a.readback, "verify_hybrid",
                          return_value=(self.legacy, self.hybrid)):
            with self.assertRaisesRegex(ValueError, "plan hash differs"):
                a.verify(self.path, self.pin)
