"""An already consumed PX retry stays readable across guard upgrades."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from assembler_bench import px_cohort_scheduler as sched
from assembler_bench import px_retry_authorization as auth


class HistoricalRetryBindingTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.arm = {
            "tool_id": "minia", "cohort": "physical", "alias": "PX-R001",
            "input_sha256": {"R1": "a"*64, "R2": "b"*64},
            "source_commit": "c"*40, "adapter_commit": "d"*40, "image_sha256": "e"*64,
        }
        for _ in range(2):
            sched.record_outcome(self.root, self.arm, None, "failure",
                                 failure_reason="identity_lost",
                                 runner_receipt_sha256="f"*64)
        sched.attempt_path(self.root, self.arm, 2).write_bytes(
            sched.receipt_path(self.root, self.arm).read_bytes())
        self.guard = {auth.guard_source.RESERVE_SOURCE: "1"*64}
        with patch.object(auth.guard_source, "verify", return_value=self.guard):
            self.path, self.digest = auth.authorize(self.root, self.arm)

    def consume(self):
        with patch.object(auth.guard_source, "verify", return_value=self.guard):
            auth.claim(self.root, self.arm)

    def test_unspent_still_uses_live_guard(self):
        with patch.object(auth.guard_source, "verify", return_value=self.guard):
            self.assertEqual(auth.verify(self.root, self.arm)["authorization_sha256"], self.digest)
        with patch.object(auth.guard_source, "verify", return_value={
            auth.guard_source.RESERVE_SOURCE: "2"*64}):
            with self.assertRaisesRegex(ValueError, "does not bind"):
                auth.verify(self.root, self.arm)
            with self.assertRaises(ValueError):
                auth.claim(self.root, self.arm)

    def test_spent_readback_and_attempt3_survive_upgrade(self):
        self.consume()
        with patch.object(auth.guard_source, "verify", side_effect=AssertionError("live guard accessed")):
            self.assertEqual(auth.verify_spent(self.root, self.arm)["authorization_sha256"], self.digest)
            self.assertIsNone(auth.verify(self.root, self.arm))
            with self.assertRaisesRegex(ValueError, "already consumed"):
                auth.claim(self.root, self.arm)
            # Exercise actual receipt writer and reader, not just the helper.
            sched.record_outcome(self.root, self.arm, None, "failure",
                                 failure_reason="identity_lost",
                                 runner_receipt_sha256="f"*64)
            self.assertEqual(sched.verify_receipt(self.root, self.arm)["attempt"], 3)

    def test_missing_marker_is_not_spent(self):
        self.assertIsNone(auth.verify_spent(self.root, self.arm))

    def test_marker_and_prior_receipts_still_bind(self):
        self.consume()
        marker = auth.dispatch_path(self.root, self.arm)
        original = marker.read_bytes()
        marker.write_text(json.dumps({**json.loads(original), "extra_attempt": 2}))
        with self.assertRaisesRegex(ValueError, "marker does not bind"):
            auth.verify_spent(self.root, self.arm)
        marker.write_bytes(original)
        prior = sched.attempt_path(self.root, self.arm, 1)
        prior.write_bytes(prior.read_bytes()+b"\n")
        with self.assertRaisesRegex(ValueError, "does not bind"):
            auth.verify_spent(self.root, self.arm)

    def test_recorded_guard_drift_is_rejected(self):
        self.consume()
        original = json.loads(self.path.read_bytes())
        self.path.write_text(json.dumps({**original, "guard_identity_sha256": "2"*64}))
        with self.assertRaisesRegex(ValueError, "does not bind"):
            auth.verify_spent(self.root, self.arm)


if __name__ == "__main__":
    unittest.main()
