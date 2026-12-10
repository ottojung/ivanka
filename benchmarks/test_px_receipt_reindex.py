import json
from pathlib import Path
import tempfile
import unittest

from assembler_bench import px_cohort_scheduler as sched
from assembler_bench import px_receipt_reindex as reindex


def arm(alias="PX-R001"):
    return {"tool_id": "opaque", "cohort": "physical", "alias": alias,
            "input_sha256": {"R1": "a" * 64, "R2": "b" * 64},
            "source_commit": "c" * 40, "adapter_commit": "d" * 40,
            "image_sha256": "e" * 64}


class ReceiptReindexTests(unittest.TestCase):
    def _orphan(self, root, expected):
        sched.record_outcome(root, expected, None, "failure",
                             failure_reason="measurement_unavailable")
        sched._write_index(root, {})
        return sched.receipt_path(root, expected)

    def test_dry_run_then_apply_indexes_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            expected = arm()
            path = self._orphan(root, expected)
            digest = sched.sha256_file(path)
            self.assertEqual(reindex.inspect_receipt(root, expected),
                             {"receipt_id": "opaque-physical-PX-R001",
                              "action": "would-index", "receipt_sha256": digest,
                              "attempt": 1, "outcome": "failure"})
            self.assertEqual(sched._load_index(root), {})
            applied = reindex.apply_receipt(root, expected)
            self.assertEqual(applied["action"], "indexed")
            self.assertEqual(sched._load_index(root),
                             {"opaque-physical-PX-R001": digest})
            audit = list((root / "receipts" / "reindex-audit").glob("*.json"))
            self.assertEqual(len(audit), 1)
            self.assertEqual(json.loads(audit[0].read_text())["receipt_sha256"],
                             digest)
            self.assertEqual(reindex.apply_receipt(root, expected)["action"],
                             "indexed")

    def test_changed_indexed_receipt_is_never_replaced(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            expected = arm()
            sched.record_outcome(root, expected, None, "failure",
                                 failure_reason="measurement_unavailable")
            path = sched.receipt_path(root, expected)
            before = sched._load_index(root)
            path.write_bytes(path.read_bytes() + b" ")
            with self.assertRaisesRegex(ValueError, "changed"):
                reindex.inspect_receipt(root, expected)
            with self.assertRaisesRegex(ValueError, "changed"):
                reindex.apply_receipt(root, expected)
            self.assertEqual(sched._load_index(root), before)

    def test_orphan_with_drifted_identity_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            expected = arm()
            path = self._orphan(root, expected)
            data = json.loads(path.read_bytes())
            data["image_sha256"] = "f" * 64
            path.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, "identity drift"):
                reindex.inspect_receipt(root, expected)
            self.assertEqual(sched._load_index(root), {})

    def test_orphan_retry_without_preserved_attempt_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            expected = arm()
            path = self._orphan(root, expected)
            data = json.loads(path.read_bytes())
            data["attempt"] = 2
            path.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, "preserved attempt"):
                reindex.inspect_receipt(root, expected)
            self.assertEqual(sched._load_index(root), {})

    def test_symlinked_receipt_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            expected = arm()
            target = root / "elsewhere.json"
            target.write_text("{}")
            path = sched.receipt_path(root, expected)
            path.parent.mkdir(parents=True)
            path.symlink_to(target)
            with self.assertRaisesRegex(ValueError, "symbolic link"):
                reindex.inspect_receipt(root, expected)

    def test_absent_receipt_is_not_an_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(reindex.inspect_receipt(Path(tmp), arm()),
                             {"receipt_id": "opaque-physical-PX-R001",
                              "action": "absent"})


if __name__ == "__main__":
    unittest.main()
