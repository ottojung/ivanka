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
