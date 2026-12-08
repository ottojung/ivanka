"""Source-only roster preparation for the coherent candidate."""
import argparse
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from expanded import p1_bounded_pilot_runner as runner


class ReleaseRoster(unittest.TestCase):
    def setUp(self):
        self.args = argparse.Namespace(commit=runner.RELEASE_PORTABLE_SOURCE,
                                       cases="physical-canary-R001", data=Path("/unused"))

    def test_physical_complete_roster(self):
        ids = [f"physical-canary-R{i:03d}" for i in range(1, 199)]
        with patch.object(runner, "load_pinned_json",
                          return_value=({"cases": dict.fromkeys(ids)}, runner.RELEASE_PHYSICAL_SPEC_SHA256)) as read:
            doc, pin = runner.request_case_manifest(self.args)
            self.assertEqual(len(pin), 64)
            self.assertEqual(runner.explicit_cases(doc), tuple(ids))
            self.assertEqual(runner.physical_spec_pin(self.args), runner.RELEASE_PHYSICAL_SPEC_SHA256)
            self.assertEqual(read.call_args.args, (runner.RELEASE_PHYSICAL_SPEC, runner.RELEASE_PHYSICAL_SPEC_SHA256))
            self.args.cases = "physical-canary-R199"
            with self.assertRaises(ValueError):
                runner.request_case_manifest(self.args)

    def test_synthetic_complete_roster(self):
        ids = [f"family-s{i:03d}" for i in range(464)]
        self.args.cases = ids[0]
        with tempfile.TemporaryDirectory() as tmp:
            self.args.data = Path(tmp)
            cohort = self.args.data / "cohort.json"
            cohort.write_text(json.dumps({"cases": [{"id": cid} for cid in ids]}))
            with patch.dict(runner.PINS, {"cohort.json": runner.sha256(cohort)}):
                doc, pin = runner.request_case_manifest(self.args)
                self.assertEqual(runner.explicit_cases(doc), tuple(ids))
                self.assertEqual(len(pin), 64)
                self.assertEqual(runner.physical_case_specs(doc), {})
                cohort.write_text("{}")
                with self.assertRaises(ValueError):
                    runner.request_case_manifest(self.args)

    def test_reject_mixed_or_implicit_request(self):
        for text in ("physical-canary-R001,clonal-s001", "", None,
                     "physical-canary-R001,physical-canary-R001"):
            self.args.cases = text
            with self.subTest(text=text), self.assertRaises(ValueError):
                runner.request_case_manifest(self.args)
        self.args.cases = "physical-canary-R001"
        self.args.calibration_plan = Path("/unused")
        with self.assertRaises(ValueError):
            runner.request_case_manifest(self.args)

    def test_historical_route_preserved(self):
        self.args.commit = "a" * 40
        with patch.object(runner, "load_case_manifest", return_value=({"historical": True}, "pin")):
            self.assertEqual(runner.request_case_manifest(self.args), ({"historical": True}, "pin"))
        self.assertEqual(runner.physical_spec_pin(self.args), runner.PINS_V2["physical_spec"])
