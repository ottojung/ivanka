"""Hidden physical samples run through the open runner, named by a host spec."""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from expanded import p1_bounded_pilot_runner as runner


def spec_file(folder, ids):
    path = Path(folder) / "hidden-spec.json"
    path.write_text(json.dumps({"cases": {cid: {
        "reads_dir": str(folder), "r1": cid + "_R1.fastq.gz", "r2": cid + "_R2.fastq.gz",
        "r1_sha256": hashlib.sha256((cid + "1").encode()).hexdigest(),
        "r2_sha256": hashlib.sha256((cid + "2").encode()).hexdigest()} for cid in ids}}))
    return path, hashlib.sha256(path.read_bytes()).hexdigest()


class HiddenCohort(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ids = [f"physical-canary-B{i:03d}" for i in (1, 2, 3)]
        self.path, self.sha = spec_file(self.tmp.name, self.ids)
        self.args = argparse.Namespace(
            commit="a" * 40, cases=self.ids[1], data=Path("/unused"),
            physical_cohort=self.path, physical_cohort_sha256=self.sha)

    def tearDown(self):
        self.tmp.cleanup()

    def test_roster_comes_from_the_host_spec(self):
        doc, pin = runner.request_case_manifest(self.args)
        self.assertEqual(len(pin), 64)
        self.assertEqual(doc["physical_cohort"], {
            "case_ids": self.ids, "spec_path": str(self.path),
            "spec_sha256": self.sha, "cohort": "hidden"})
        self.assertEqual(runner.physical_spec_pin(self.args), self.sha)
        specs = runner.physical_case_specs(doc)
        self.assertEqual(sorted(specs), self.ids)
        self.assertEqual(specs[self.ids[0]]["spec_sha256"], self.sha)

    def test_refuses_a_changed_spec_or_foreign_case(self):
        self.args.physical_cohort_sha256 = "0" * 64
        with self.assertRaises(ValueError):
            runner.request_case_manifest(self.args)
        self.args.physical_cohort_sha256 = self.sha
        for cases in ("physical-canary-B004", "physical-canary-R001", "clonal-s001",
                      self.ids[0] + ",clonal-s001"):
            self.args.cases = cases
            with self.subTest(cases=cases), self.assertRaises(ValueError):
                runner.request_case_manifest(self.args)

    def test_hidden_spec_holds_only_b_cases(self):
        for ids in (["physical-canary-R001"], ["physical-canary-H001"], []):
            path, sha = spec_file(self.tmp.name, ids)
            self.args.physical_cohort, self.args.physical_cohort_sha256 = path, sha
            self.args.cases = ids[0] if ids else "physical-canary-B001"
            with self.subTest(ids=ids), self.assertRaises(ValueError):
                runner.request_case_manifest(self.args)

    def test_spec_and_digest_come_together(self):
        self.args.physical_cohort_sha256 = None
        with self.assertRaises(ValueError):
            runner.request_case_manifest(self.args)

    def test_open_cohort_unchanged_without_a_host_spec(self):
        args = argparse.Namespace(commit=runner.RELEASE_PORTABLE_SOURCE,
                                  cases="physical-canary-R001", data=Path("/unused"))
        self.assertIsNone(runner.hidden_cohort_request(args))
        self.assertEqual(runner.physical_spec_pin(args), runner.RELEASE_PHYSICAL_SPEC_SHA256)
        manifest = {"physical_cohort": {"case_ids": self.ids, "spec_path": "x",
                                        "spec_sha256": self.sha},
                    "residual_cases": [], "control_cases": []}
        with self.assertRaises(ValueError):  # B### never passes as the open roster
            runner.physical_case_specs(manifest)

    def test_a_frozen_rival_may_name_the_hidden_cohort(self):
        self.args.calibration_rival = "spades"
        doc, _ = runner.request_case_manifest(self.args)
        self.assertEqual(doc["physical_cohort"]["cohort"], "hidden")
        self.args.physical_cohort = self.args.physical_cohort_sha256 = None
        self.args.commit = runner.RELEASE_PORTABLE_SOURCE
        with self.assertRaises(ValueError):
            runner.request_case_manifest(self.args)


if __name__ == "__main__":
    unittest.main()
