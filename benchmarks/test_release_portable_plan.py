"""A release-specific immutable plan must never rewrite historical receipts."""
import copy
import json
import shlex
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from expanded import p1_bounded_pilot_runner as runner
from expanded import p1_portable_build_admission as admission


class ReleasePortablePlan(unittest.TestCase):
    def test_source_specific_plan_and_old_pin(self):
        old = runner.load_portable_plan()
        release = runner.load_portable_plan(source_commit=runner.RELEASE_PORTABLE_SOURCE)
        self.assertEqual(runner.sha256(runner.PORTABLE_PLAN), runner.PORTABLE_PLAN_SHA256)
        self.assertEqual(release["prior_plan_sha256"], runner.PORTABLE_PLAN_SHA256)
        self.assertEqual(runner.verify_portable_plan(old)["candidates"], 3)
        self.assertEqual(runner.verify_portable_plan(release)["candidates"], 1)
        self.assertEqual(admission.candidate_row(source_commit=runner.RELEASE_PORTABLE_SOURCE),
                         release["candidates"][0])
        self.assertFalse(release["build_executed"])
        with self.assertRaises(ValueError):
            runner.load_portable_plan(runner.PORTABLE_PLAN_SHA256,
                                      source_commit=runner.RELEASE_PORTABLE_SOURCE)

    def test_additional_source_plan_preserves_historical_plan(self):
        source = "e" * 40
        old = runner.load_portable_plan(source_commit=runner.RELEASE_PORTABLE_SOURCE)
        plan = copy.deepcopy(old)
        plan["candidates"][0]["source_commit"] = source
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            path = folder / (source + ".json")
            path.write_text(json.dumps(plan))
            with patch.object(runner, "RELEASE_PORTABLE_PLAN_DIR", folder):
                self.assertTrue(runner.is_release_portable_source(source))
                self.assertFalse(runner.is_release_portable_source("d" * 40))
                self.assertEqual(runner.portable_plan_identity(source),
                                 (path, runner.sha256(path), runner.RELEASE_PORTABLE_SCHEMA))
                self.assertEqual(runner.verify_portable_plan(plan)["produced"], 1)
                self.assertEqual(admission.candidate_row(source_commit=source),
                                 plan["candidates"][0])
                self.assertEqual(runner.load_portable_plan(source_commit=runner.RELEASE_PORTABLE_SOURCE),
                                 old)
                inv = admission.render_invocations(plan_path="/plan", receipt_path="/receipt",
                                                    receipt_sha="a" * 64, out="/out", source_commit=source)
                self.assertIn("--commit " + source, inv["pilot_check"])
                self.assertIn("--parallel-priority 0", inv["pilot_check_physical"])
                with self.assertRaisesRegex(ValueError, "pin mismatch"):
                    runner.load_portable_plan(runner.RELEASE_PORTABLE_PLAN_SHA256,
                                              source_commit=source)
                path.unlink()
                with self.assertRaisesRegex(ValueError, "exact source pin"):
                    runner.verify_portable_plan(plan)

    def test_release_plan_mutation_rejected(self):
        plan = runner.load_portable_plan(source_commit=runner.RELEASE_PORTABLE_SOURCE)
        altered = copy.deepcopy(plan)
        altered["candidates"][0]["portable_binary_sha256"] = "b" * 64
        with self.assertRaisesRegex(ValueError, "exact source pin"):
            runner.verify_portable_plan(altered)
        with self.assertRaisesRegex(ValueError, "post-build"):
            runner.require_portable_image_identity_verified(
                runner.RELEASE_PORTABLE_SOURCE, "a" * 64)

    def test_receipt_cannot_cross_plan_domains(self):
        source = runner.RELEASE_PORTABLE_SOURCE
        fake = {"source_commit": source, "prebuild_plan_sha256": runner.PORTABLE_PLAN_SHA256}
        with patch.object(runner, "load_portable_postbuild_receipt", return_value=(fake, "a" * 64)):
            with self.assertRaisesRegex(ValueError, "not bound to prebuild plan"):
                runner.verify_portable_postbuild_receipt("fixture", expected_sha="a"*64,
                                                        source_commit=source)
        fake["prebuild_plan_sha256"] = runner.RELEASE_PORTABLE_PLAN_SHA256
        with patch.object(runner, "load_portable_postbuild_receipt", return_value=(fake, "a" * 64)):
            with self.assertRaisesRegex(ValueError, "missing verified build evidence"):
                runner.verify_portable_postbuild_receipt("fixture", expected_sha="a"*64,
                                                        source_commit=source)

    def test_receipt_writer_uses_copy_plan_source(self):
        source = runner.RELEASE_PORTABLE_SOURCE
        row = admission.candidate_row(source_commit=source)
        copy_plan = {"source_commit": source, "artifact_sha256": row["portable_binary_sha256"],
                     "pilot_role": row["role"]}
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            result = folder / "result.json"
            result.write_text(json.dumps({"fixture": True}))
            with patch.object(runner, "verify_copy_overlay_result") as verify:
                with self.assertRaisesRegex(ValueError, "differs from source-specific"):
                    admission.write_receipt(folder, plan={**copy_plan, "artifact_sha256": "c"*64},
                                            result=result, image_digest="d"*64, operator_confirm="fixture")
                self.assertFalse((folder / "portable-postbuild-receipt.json").exists())
                with self.assertRaisesRegex(ValueError, "requires verified COPY"):
                    admission.write_receipt(folder, plan=copy_plan, result=result,
                                            image_digest="d"*64, operator_confirm="fixture", verify=False)
                self.assertFalse((folder / "portable-postbuild-receipt.json").exists())
                receipt = admission.write_receipt(folder, plan=copy_plan, result=result,
                                                  image_digest="d"*64, operator_confirm="fixture")
                verify.assert_called_once()
                self.assertEqual(receipt["doc"]["source_commit"], source)
                self.assertEqual(receipt["doc"]["prebuild_plan_sha256"], runner.RELEASE_PORTABLE_PLAN_SHA256)

    def test_invocations_name_exact_source(self):
        source = runner.RELEASE_PORTABLE_SOURCE
        inv = admission.render_invocations(plan_path="/plan", receipt_path="/receipt",
                                            receipt_sha="a"*64, out="/out", source_commit=source)
        self.assertIn("expected_commit=" + repr(source), inv["guarded_build"])
        self.assertIn("--commit " + source, inv["pilot_check"])

    def test_default_release_checks_have_separate_canonical_rosters(self):
        source = runner.RELEASE_PORTABLE_SOURCE
        inv = admission.render_invocations(plan_path="/plan", receipt_path="/receipt",
                                            receipt_sha="a"*64, out="/out", source_commit=source)
        def args(text):
            parts=shlex.split(text)
            return {name:parts[parts.index(name)+1] for name in
                    ("--cases","--out","--parallel-priority")}
        synthetic=args(inv["pilot_check"])
        physical=args(inv["pilot_check_physical"])
        self.assertFalse(any(c.startswith("physical-canary-") for c in synthetic["--cases"].split(",")))
        self.assertEqual(physical["--cases"],"physical-canary-R042")
        self.assertEqual(synthetic["--parallel-priority"],"1")
        self.assertEqual(physical["--parallel-priority"],"0")
        self.assertNotEqual(synthetic["--out"],physical["--out"])
        self.assertNotIn("--armed",inv["pilot_check"])
        self.assertNotIn("--armed",inv["pilot_check_physical"])
        with self.assertRaisesRegex(ValueError,"mixed"):
            admission.render_invocations(plan_path="/plan",receipt_path="/receipt",
                receipt_sha="a"*64,out="/out",source_commit=source,
                cases="physical-canary-R001,equal_strains-s000")
        only=admission.render_invocations(plan_path="/plan",receipt_path="/receipt",
            receipt_sha="a"*64,out="/out",source_commit=source,cases="physical-canary-R001")
        self.assertEqual(args(only["pilot_check"])["--parallel-priority"],"0")
        self.assertNotIn("pilot_check_physical",only)
        historical=admission.render_invocations(plan_path="/plan",receipt_path="/receipt",
            receipt_sha="a"*64,out="/out")
        self.assertIn("physical-canary-R042",historical["pilot_check"])
        self.assertNotIn("pilot_check_physical",historical)
        self.assertNotIn("--parallel-priority",historical["pilot_check"])
