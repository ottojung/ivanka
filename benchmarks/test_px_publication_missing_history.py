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
            for item in (arm, arm, peer):
                sched.record_outcome(root, item, None, "failure",
                                     failure_reason="identity_lost")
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
