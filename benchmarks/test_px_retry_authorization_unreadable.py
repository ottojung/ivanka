import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from assembler_bench import px_cohort_scheduler as s


class UnreadableRetryAuthorizationTests(unittest.TestCase):
    """A torn grant write must block one arm, not the whole PX queue."""

    def _plan(self, root, registry, tool, source):
        with patch.object(s, "_tool_rows", return_value=(
                {"policy": {"frozen_seven_manifest_sha256": "a"*64}},
                [tool])), patch.object(
                    s, "remap_candidates", return_value=([], None)):
            return s.build_plan(registry, source, root)

    def test_unreadable_grant_blocks_only_its_arm(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            registry = root/"registry.json"
            registry.write_text("{}")
            tool = {"id": "minia", "source_commit": "a"*40,
                    "adapter_commit": "b"*40, "image_sha256": "c"*64}
            pins = {"R1": "d"*64}
            arm = {"tool_id": "minia", "cohort": "physical",
                   "alias": "PX-R001", "input_sha256": pins,
                   **{k: v for k, v in tool.items() if k != "id"}}
            # Two infrastructure failures exhaust the ordinary attempts, so
            # the arm stays pending only while an authorization verifies.
            for _ in range(2):
                s.record_outcome(root, arm, None, "failure",
                                 failure_reason="identity_lost",
                                 runner_receipt_sha256="f"*64)
            grant = (root/"authorizations" /
                     (s.receipt_id(arm) + ".json"))
            grant.parent.mkdir()
            grant.write_bytes(b"")  # interrupted write, zero bytes
            source = SimpleNamespace(
                validate=lambda **_: {("physical", "PX-R001"): pins},
                cases=lambda cohort: [SimpleNamespace(alias="PX-R001")]
                if cohort == "physical" else [])
            plan = self._plan(root, registry, tool, source)
            self.assertEqual(plan["blocked_arms"], 1)
            self.assertEqual(plan["blocked"][0]["reason"],
                             "retry_authorization_invalid")
            self.assertEqual(plan["pending_arms"], 0)
            self.assertEqual([a["alias"] for a in s.resume(plan, root)], [])
            # A plan made while the grant was still absent can reach resume
            # after a torn write; resume must refuse only that arm too.
            raced = dict(plan, pending=[arm])
            self.assertEqual(s.resume(raced, root), [])
            # Evidence is never deleted or rewritten by a mere plan read.
            self.assertTrue(grant.exists())
            self.assertEqual(grant.read_bytes(), b"")


if __name__ == "__main__":
    unittest.main()
