import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from assembler_bench import px_cohort_scheduler as s


class MissingHistoryTests(unittest.TestCase):
    def test_missing_prior_blocks_only_its_arm(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            registry = root/"registry.json"
            registry.write_text("{}")
            tool = {"id":"minia","source_commit":"a"*40,
                    "adapter_commit":"b"*40,"image_sha256":"c"*64}
            pins = {"R1":"d"*64,"R2":"e"*64}
            arm = {"tool_id":"minia","cohort":"physical","alias":"PX-R001",
                   "input_sha256":pins, **{k:v for k,v in tool.items() if k!="id"}}
            s.record_outcome(root,arm,None,"failure",failure_reason="identity_lost",
                             runner_receipt_sha256="f"*64)
            s.record_outcome(root,arm,None,"failure",failure_reason="identity_lost",
                             runner_receipt_sha256="f"*64)
            prior=s.attempt_path(root,arm,1)
            original=prior.read_bytes()
            prior.unlink()
            with self.assertRaises(s.MissingRetryHistory):
                s.verify_receipt(root,arm)
            source=SimpleNamespace(validate=lambda **_: {("physical","PX-R001"):pins,
                                                        ("physical","PX-R002"):pins},
                cases=lambda cohort: [SimpleNamespace(alias=a) for a in ("PX-R001","PX-R002")]
                        if cohort=="physical" else [])
            with patch.object(s,"_tool_rows",return_value=(
                    {"policy":{"frozen_seven_manifest_sha256":"a"*64}},[tool])),                     patch.object(s,"remap_candidates",return_value=([],None)):
                plan=s.build_plan(registry,source,root)
                self.assertEqual(plan["total_arms"],2)
                self.assertEqual(plan["accepted_arms"],0)
                self.assertEqual(plan["blocked_arms"],1)
                self.assertEqual(plan["pending_arms"],1)
                self.assertEqual([a["alias"] for a in s.resume(plan,root)],["PX-R002"])
                self.assertFalse(prior.exists())
                prior.write_bytes(original)
                restored=s.build_plan(registry,source,root)
                # The integrity block is gone; Intent 025 now keeps the arm
                # visibly blocked until its next grant exists.
                self.assertEqual(restored["blocked_arms"],1)
                self.assertEqual(restored["blocked"][0]["reason"],
                                 "retry_grant_missing")
                self.assertEqual(restored["accepted_arms"],0)
                self.assertEqual(restored["pending_arms"],1)
                self.assertEqual([a["alias"] for a in s.resume(restored,root)],
                                 ["PX-R002"])
                self.assertNotEqual(s._plan_digest(plan),s._plan_digest(restored))


GUARD_FIELDS = {"guard_commit": "1" * 40,
                "guard_control_source_sha256": "2" * 64,
                "guard_identity_sha256": "3" * 64,
                "reserve_origin_commit": "4" * 40,
                "guard_source_sha256": "5" * 64,
                "guard_stack_sha256": {"parallel_recovery.py": "6" * 64}}


class MissingHistoryRetirementTests(unittest.TestCase):
    """One authenticated retirement can stand in for one absent attempt."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.registry = self.root/"registry.json"
        self.registry.write_text("{}")
        self.tool = {"id": "minia", "source_commit": "a"*40,
                     "adapter_commit": "b"*40, "image_sha256": "c"*64}
        self.pins = {"R1": "d"*64, "R2": "e"*64}
        self.arm = {"tool_id": "minia", "cohort": "physical",
                    "alias": "PX-R001", "input_sha256": self.pins,
                    **{k: v for k, v in self.tool.items() if k != "id"}}
        for _ in range(2):
            s.record_outcome(self.root, self.arm, None, "failure",
                             failure_reason="identity_lost",
                             runner_receipt_sha256="f"*64)
        self.next = s.attempt_path(self.root, self.arm, 2)
        s.attempt_path(self.root, self.arm, 1).unlink()

    def retire(self, attempt=1, **overrides):
        record = {
            "schema": "ivanka.px.unbound-intermediates-retirement.v1",
            "archive": f"outputs/attempts/minia-PX-R001.attempt-{attempt:03d}",
            "missing_receipt": f"receipts/attempts/minia-physical-PX-R001.attempt-{attempt:03d}.json",
            "canonical_receipt_sha256": hashlib.sha256(
                self.next.read_bytes()).hexdigest(),
            "files": {"read_summary.csv": "9"*64},
            "disposition": "delete-unscored-intermediate-tables"}
        record.update(overrides)
        path = (self.root/"state"/"missing-history-retirements"
                /f"minia-PX-R001.attempt-{attempt:03d}.json")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(record))
        return path

    def test_authenticated_retirement_lets_the_next_grant_be_minted(self):
        from assembler_bench import px_retry_authorization as authz
        self.retire()
        self.assertEqual(s.verify_receipt(self.root, self.arm)["attempt"], 2)
        self.assertEqual(authz._preserved_attempts(self.root, self.arm),
                         {"2": hashlib.sha256(self.next.read_bytes()).hexdigest()})
        with patch.object(authz, "_live_guard_fields", return_value=GUARD_FIELDS):
            authz.authorize(self.root, self.arm)
            self.assertIsNotNone(authz.verify_next(self.root, self.arm))
        source = SimpleNamespace(
            validate=lambda **_: {("physical", "PX-R001"): self.pins},
            cases=lambda cohort: [SimpleNamespace(alias="PX-R001")]
            if cohort == "physical" else [])
        with patch.object(s, "_tool_rows", return_value=(
                {"policy": {"frozen_seven_manifest_sha256": "a"*64}},
                [self.tool])), \
                patch.object(s, "remap_candidates", return_value=([], None)), \
                patch.object(authz, "_live_guard_fields",
                             return_value=GUARD_FIELDS):
            plan = s.build_plan(self.registry, source, self.root)
            resumed = s.resume(plan, self.root)
        self.assertEqual(plan["blocked_arms"], 0)
        self.assertEqual([a["alias"] for a in plan["pending"]], ["PX-R001"])
        self.assertEqual([a["alias"] for a in resumed], ["PX-R001"])

    def test_retirement_alone_does_not_authorize_dispatch(self):
        self.retire()
        source = SimpleNamespace(
            validate=lambda **_: {("physical", "PX-R001"): self.pins},
            cases=lambda cohort: [SimpleNamespace(alias="PX-R001")]
            if cohort == "physical" else [])
        with patch.object(s, "_tool_rows", return_value=(
                {"policy": {"frozen_seven_manifest_sha256": "a"*64}},
                [self.tool])), \
                patch.object(s, "remap_candidates", return_value=([], None)):
            plan = s.build_plan(self.registry, source, self.root)
        self.assertEqual(plan["blocked_arms"], 1)
        self.assertEqual(plan["blocked"][0]["reason"], "retry_grant_missing")
        self.assertEqual(plan["pending_arms"], 0)

    def test_retirement_with_another_digest_proves_nothing(self):
        from assembler_bench import px_retry_authorization as authz
        self.retire(canonical_receipt_sha256="8"*64)
        with self.assertRaises(s.MissingRetryHistory):
            s.verify_receipt(self.root, self.arm)
        with self.assertRaisesRegex(ValueError, "preserved attempt receipt is missing"):
            authz._preserved_attempts(self.root, self.arm)

    def test_retirement_for_another_receipt_path_proves_nothing(self):
        self.retire(missing_receipt="receipts/attempts/other.attempt-001.json")
        with self.assertRaises(s.MissingRetryHistory):
            s.verify_receipt(self.root, self.arm)

    def test_retirement_with_an_unknown_file_proves_nothing(self):
        self.retire(files={"merged_contigs.csv": "9"*64, "notes.txt": "9"*64})
        with self.assertRaises(s.MissingRetryHistory):
            s.verify_receipt(self.root, self.arm)

    def test_retirement_for_a_different_archive_proves_nothing(self):
        self.retire(archive="outputs/attempts/minia-PX-R001.attempt-002")
        with self.assertRaises(s.MissingRetryHistory):
            s.verify_receipt(self.root, self.arm)

    def test_symlinked_retirement_proves_nothing(self):
        path = self.retire()
        target = path.with_name("real.json")
        path.rename(target)
        path.symlink_to(target)
        with self.assertRaises(s.MissingRetryHistory):
            s.verify_receipt(self.root, self.arm)

    def test_unreadable_retirement_proves_nothing(self):
        path = self.retire()
        path.write_bytes(b"{not json")
        with self.assertRaises(s.MissingRetryHistory):
            s.verify_receipt(self.root, self.arm)

    def test_retirement_with_a_foreign_schema_proves_nothing(self):
        self.retire(schema="ivanka.px.other.v1")
        with self.assertRaises(s.MissingRetryHistory):
            s.verify_receipt(self.root, self.arm)

    def test_retirement_with_empty_files_proves_nothing(self):
        self.retire(files={})
        with self.assertRaises(s.MissingRetryHistory):
            s.verify_receipt(self.root, self.arm)

    def test_retirement_without_the_preserved_next_attempt_proves_nothing(self):
        self.retire()
        self.next.unlink()
        with self.assertRaises(s.MissingRetryHistory):
            s.verify_receipt(self.root, self.arm)

    def test_oversized_retirement_proves_nothing(self):
        path = self.retire(files={"read_summary.csv": "9"*64,
                                  "padding": "9"*64})
        path.write_bytes(b"{" + b" " * (64 * 1024) + b"}")
        with self.assertRaises(s.MissingRetryHistory):
            s.verify_receipt(self.root, self.arm)

    def test_nonregular_retirement_proves_nothing(self):
        self.retire()
        path = (self.root/"state"/"missing-history-retirements"
                /"minia-PX-R001.attempt-001.json")
        path.unlink()
        path.mkdir()
        with self.assertRaises(s.MissingRetryHistory):
            s.verify_receipt(self.root, self.arm)

    def test_last_attempt_has_no_retirement_successor(self):
        from assembler_bench import px_missing_history as missing
        self.retire()
        self.assertIsNone(missing.proof(self.root, self.arm, s.MAX_ATTEMPT))
