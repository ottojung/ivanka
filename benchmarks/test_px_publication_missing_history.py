import tempfile
import unittest
from pathlib import Path

from assembler_bench import px_cohort_ingest as ingest
from assembler_bench import px_cohort_scheduler as sched


class PublicationMissingHistoryTests(unittest.TestCase):
    def test_missing_history_isolated_but_index_integrity_still_strict(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            arm = dict(tool_id="minia", cohort="physical", alias="PX-R001",
                       source_commit="a"*40, adapter_commit="b"*40,
                       image_sha256="c"*64,
                       input_sha256={"R1":"d"*64, "R2":"e"*64})
            peer = dict(arm, alias="PX-R002")
            for item in (arm, arm):
                sched.record_outcome(root, item, None, "failure",
                                     failure_reason="identity_lost")
            sched.record_outcome(root, peer, None, "failure", failure_reason="error")
            prior = sched.attempt_path(root, arm, 1)
            original = prior.read_bytes()
            prior.unlink()
            with self.assertLogs(level="WARNING"):
                receipts, blocked = ingest._publication_receipts(root)
            self.assertEqual(list(receipts), [sched.receipt_id(peer)])
            self.assertEqual(list(blocked), [sched.receipt_id(arm)])
            with self.assertRaises(sched.MissingRetryHistory):
                sched.verify_receipt(root, arm)
            self.assertFalse(prior.exists())
            prior.write_bytes(original)
            receipts, blocked = ingest._publication_receipts(root)
            self.assertEqual(len(receipts), 2)
            self.assertFalse(blocked)
            sched.receipt_path(root, peer).write_text("{}")
            with self.assertRaisesRegex(ValueError, "differs from index"):
                ingest._publication_receipts(root)

    def test_pending_retry_excluded_from_snapshot_until_terminal(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            arm = dict(tool_id="minia", cohort="physical", alias="PX-R001",
                       source_commit="a"*40, adapter_commit="b"*40,
                       image_sha256="c"*64,
                       input_sha256={"R1":"d"*64, "R2":"e"*64})
            peer = dict(arm, alias="PX-R002")
            old = sched.record_outcome(root, arm, None, "failure",
                                       failure_reason="watchdog_evidence_unreadable")
            sched.write_resource(root, arm, old)
            terminal = sched.record_outcome(root, peer, None, "failure",
                                            failure_reason="wall_limit")
            sched.write_resource(root, peer, terminal)
            receipts, blocked = ingest._publication_receipts(root)
            self.assertEqual(receipts, {sched.receipt_id(peer): terminal})
            self.assertEqual(blocked, {sched.receipt_id(arm): old})
            # Worker advances after the snapshot; the old attempt cannot
            # reach normalization, failure readback or publication.
            new = sched.record_outcome(root, arm, None, "failure",
                                       failure_reason="measurement_unavailable")
            sched.write_resource(root, arm, new)
            self.assertEqual(receipts, {sched.receipt_id(peer): terminal})
            self.assertEqual(ingest._failed_case(
                root, sched.receipt_id(peer), terminal, peer, "real", "R002")["outcome"], "failure")
            later, blocked = ingest._publication_receipts(root)
            self.assertFalse(blocked)
            self.assertEqual(later[sched.receipt_id(arm)], new)
            self.assertEqual(ingest._failed_case(
                root, sched.receipt_id(arm), new, arm, "real", "R001")["attempt"], 2)
