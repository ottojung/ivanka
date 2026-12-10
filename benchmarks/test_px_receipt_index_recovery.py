"""Fail-closed recovery of a canonical receipt left outside its index."""
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from assembler_bench import px_cohort_scheduler as sched

PINS = {"R1": "d" * 64, "R2": "e" * 64}
TOOL = {"source_commit": "a" * 40, "adapter_commit": "b" * 40,
        "image_sha256": "c" * 64}


def arm(alias):
    return {"tool_id": "minia", "cohort": "physical", "alias": alias,
            "input_sha256": PINS, **TOOL}


def source():
    aliases = ("PX-R001", "PX-R002")
    return SimpleNamespace(
        validate=lambda **_: {("physical", alias): PINS for alias in aliases},
        cases=lambda cohort: ([SimpleNamespace(alias=alias) for alias in aliases]
                              if cohort == "physical" else []))


def build_plan(root):
    registry = root / "registry.json"
    registry.write_text("{}")
    tool = {"id": "minia", **TOOL}
    with patch.object(sched, "_tool_rows", return_value=(
            {"policy": {"frozen_seven_manifest_sha256": "f" * 64}}, [tool])), \
            patch.object(sched, "remap_candidates", return_value=([], None)):
        return sched.build_plan(registry, source(), root)


def drop_index_entry(root, case):
    entries = sched._load_index(root)
    del entries[sched.receipt_id(case)]
    sched._write_index(root, entries)


class ReceiptIndexRecoveryTests(unittest.TestCase):
    def test_interrupted_index_publication_is_recovered_after_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            case = arm("PX-R001")
            receipt = sched.record_outcome(
                root, case, None, "failure", failure_reason="no_contigs")
            drop_index_entry(root, case)
            path = sched.receipt_path(root, case)
            with self.assertRaises(sched.ReceiptIntegrityError) as caught:
                sched.verify_receipt(root, case)
            self.assertEqual(caught.exception.reason, "unindexed")
            self.assertEqual(caught.exception.actual_sha256,
                             sched.sha256_file(path))
            self.assertEqual(sched.recover_unindexed_receipt(root, case),
                             receipt)
            self.assertEqual(sched._load_index(root)[sched.receipt_id(case)],
                             sched.sha256_file(path))
            self.assertEqual(sched.verify_receipt(root, case), receipt)

    def test_build_plan_recovers_orphan_and_keeps_peer_runnable(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            orphan, peer = arm("PX-R001"), arm("PX-R002")
            sched.record_outcome(
                root, orphan, None, "failure", failure_reason="no_contigs")
            drop_index_entry(root, orphan)
            plan = build_plan(root)
            self.assertEqual(plan["blocked_arms"], 0)
            self.assertEqual(plan["accepted_arms"], 1)
            self.assertEqual(plan["pending_arms"], 1)
            self.assertEqual(plan["recovered"], [{
                "receipt_id": sched.receipt_id(orphan),
                "receipt_sha256": sched.sha256_file(
                    sched.receipt_path(root, orphan))}])
            self.assertEqual([a["alias"] for a in sched.resume(plan, root)],
                             [peer["alias"]])

    def test_changed_indexed_receipt_blocks_only_its_arm(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            changed, peer = arm("PX-R001"), arm("PX-R002")
            sched.record_outcome(
                root, changed, None, "failure", failure_reason="no_contigs")
            path = sched.receipt_path(root, changed)
            expected = sched.sha256_file(path)
            path.write_bytes(path.read_bytes() + b" ")
            actual = sched.sha256_file(path)
            index = sched.index_path(root).read_bytes()
            with self.assertRaises(sched.ReceiptIntegrityError) as caught:
                sched.verify_receipt(root, changed)
            self.assertEqual((caught.exception.reason,
                              caught.exception.expected_sha256,
                              caught.exception.actual_sha256),
                             ("changed", expected, actual))
            plan = build_plan(root)
            self.assertEqual(plan["accepted_arms"], 0)
            self.assertEqual(plan["pending_arms"], 1)
            self.assertEqual(plan["blocked_arms"], 1)
            blocked = plan["blocked"][0]
            self.assertEqual(blocked["reason"], "receipt_changed")
            self.assertEqual(blocked["expected_sha256"], expected)
            self.assertEqual(blocked["actual_sha256"], actual)
            self.assertEqual(sched.index_path(root).read_bytes(), index)
            self.assertEqual(sched.sha256_file(path), actual)
            with self.assertRaises(sched.ReceiptIntegrityError):
                sched.recover_unindexed_receipt(root, changed)
            self.assertEqual(sched.index_path(root).read_bytes(), index)
            self.assertEqual([a["alias"] for a in sched.resume(plan, root)],
                             [peer["alias"]])

    def test_invalid_unindexed_receipt_is_reported_not_adopted(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            case = arm("PX-R001")
            sched.record_outcome(
                root, case, None, "failure", failure_reason="no_contigs")
            drop_index_entry(root, case)
            path = sched.receipt_path(root, case)
            data = json.loads(path.read_bytes())
            data["alias"] = "PX-R999"
            path.write_bytes(sched._json_bytes(data))
            before = path.read_bytes()
            with self.assertRaises(sched.ReceiptIntegrityError) as caught:
                sched.recover_unindexed_receipt(root, case)
            self.assertEqual(caught.exception.reason, "invalid")
            self.assertNotIn(sched.receipt_id(case), sched._load_index(root))
            self.assertEqual(path.read_bytes(), before)
            plan = build_plan(root)
            self.assertEqual(plan["blocked_arms"], 1)
            self.assertEqual(plan["blocked"][0]["reason"], "receipt_invalid")
            self.assertEqual(plan["pending_arms"], 1)

    def test_record_outcome_completes_interrupted_publication(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            case = arm("PX-R001")
            sched.record_outcome(
                root, case, None, "failure", failure_reason="no_contigs")
            drop_index_entry(root, case)
            with self.assertRaisesRegex(ValueError, "terminal PX arm"):
                sched.record_outcome(
                    root, case, None, "failure", failure_reason="no_contigs")
            self.assertIn(sched.receipt_id(case), sched._load_index(root))
            self.assertEqual(sched.verify_receipt(root, case)["outcome"],
                             "failure")


if __name__ == "__main__":
    unittest.main()
