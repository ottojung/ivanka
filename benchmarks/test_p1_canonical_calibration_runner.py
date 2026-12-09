"""The durable comparator entrypoint never weakens historical pilot admission."""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from benchmarks.expanded import p1_bounded_pilot_runner as r
from benchmarks.expanded import p1_synthetic_cohort as roster


class CanonicalCalibrationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.path = self.root / "cohort.json"
        self.ids = [f"fixture-s{i:03d}" for i in range(464)]
        self.path.write_text(json.dumps({"cases": [{"id": x} for x in self.ids]}))
        self.pin = hashlib.sha256(self.path.read_bytes()).hexdigest()
        self.args = argparse.Namespace(
            canonical_calibration_roster=True, data=self.root, cases="fixture-s001-bg180",
            calibration_rival="haploflow", parallel_priority=1,
            calibration_plan=self.root / "plan.json", calibration_plan_sha256="a"*64,
            frozen_rival_attestation=self.root / "att.json",
            frozen_rival_attestation_sha256="b"*64, portable_postbuild_receipt=None,
            portable_postbuild_receipt_sha256=None)

    def load(self):
        with patch.dict(r.PINS, {"cohort.json":self.pin}):
            return r.request_case_manifest(self.args)

    def test_exact_pinned_roster_and_deterministic_identity(self):
        doc,pin = self.load()
        self.assertEqual(roster.full_cases(doc),tuple(self.ids))
        self.assertEqual(doc["synthetic_cohort"]["cohort_sha256"],self.pin)
        self.assertEqual(doc["residual_cases"],[])
        self.assertEqual(doc["control_cases"],[])
        self.assertEqual((doc,pin),self.load())
        self.assertEqual(pin,hashlib.sha256(json.dumps(
            doc,sort_keys=True,separators=(",",":")).encode()).hexdigest())

    def test_cohort_drift_and_symlink_refused(self):
        self.path.write_bytes(self.path.read_bytes()+b"\n")
        with self.assertRaisesRegex(ValueError,"digest differs"):
            self.load()
        self.path.unlink()
        dest=self.root/"elsewhere"
        dest.write_text("{}")
        self.path.symlink_to(dest)
        with self.assertRaisesRegex(ValueError,"missing or symlink"):
            self.load()

    def test_wrong_mode_refused_before_roster_read(self):
        self.path.unlink()
        for key,value in (("calibration_rival","ivanka"),("calibration_rival","skesa"),
                          ("calibration_rival",None),("parallel_priority",0),
                          ("parallel_priority",2),("parallel_priority",None),
                          ("cases","fixture-s001"),("cases","fixture-s001-bg180,fixture-s002-bg180"),
                          ("cases",None),("calibration_plan",None),("calibration_plan_sha256",None),
                          ("frozen_rival_attestation",None),("frozen_rival_attestation_sha256",None),
                          ("portable_postbuild_receipt",self.root/"receipt"),
                          ("portable_postbuild_receipt_sha256","f"*64)):
            with self.subTest(key=key,value=value):
                old=getattr(self.args,key)
                setattr(self.args,key,value)
                try:
                    with self.assertRaisesRegex(ValueError,"one explicit P1 frozen original rival"):
                        self.load()
                finally:
                    setattr(self.args,key,old)

    def test_legacy_path_unchanged(self):
        self.args.canonical_calibration_roster=False
        with patch.object(r,"load_case_manifest",return_value=({"old":True},"old")) as legacy:
            self.assertEqual(self.load(),({"old":True},"old"))
            legacy.assert_called_once_with()

    def test_cli_validates_final_parsed_arguments_not_first_occurrence(self):
        common=["--canonical-calibration-roster","--check","--watchdog-path","unused",
                "--calibration-rival","haploflow","--cases","fixture-s001-bg180",
                "--parallel-priority","1","--calibration-plan","plan",
                "--calibration-plan-sha256","a"*64,"--frozen-rival-attestation","att",
                "--frozen-rival-attestation-sha256","b"*64]
        # Run only the new request validation, not a real guard or assembler.
        def check(args,**kwargs):
            r.request_case_manifest(args)
            self.fail("an invalid request reached execution")
        with patch.object(r,"run",side_effect=check):
            for suffix in (["--calibration-rival","ivanka"],
                           ["--cases","fixture-s001-bg180,fixture-s002-bg180"],
                           ["--parallel-priority","2"]):
                with self.assertRaises(SystemExit) as error:
                    r.main(common+suffix)
                self.assertEqual(error.exception.code,2)


if __name__=="__main__":
    unittest.main()
