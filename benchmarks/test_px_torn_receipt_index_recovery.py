"""Recover a canonical receipt left ahead of its index by a torn write.

`_write_canonical_receipt` renames the receipt into place before it replaces
the index entry. A crash between those two writes leaves valid terminal
evidence whose indexed digest still names the preserved previous attempt, so
every plan read rejects the arm as changed. Only that exact shape is
recoverable; any other digest disagreement stays an integrity error.
"""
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


def set_index(root, case, digest):
    entries = sched._load_index(root)
    entries[sched.receipt_id(case)] = digest
    sched._write_index(root, entries)


def torn_index(root, case):
    """Leave attempt 2 canonical while the index still names attempt 1."""
    sched.record_outcome(root, case, None, "failure",
                         failure_reason="identity_lost",
                         runner_receipt_sha256="f" * 64)
    stale = sched._load_index(root)[sched.receipt_id(case)]
    sched.record_outcome(root, case, None, "failure",
                         failure_reason="identity_lost",
                         runner_receipt_sha256="1" * 64)
    set_index(root, case, stale)
    return stale


class TornReceiptIndexRecoveryTests(unittest.TestCase):
    def test_torn_index_publication_is_recovered(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            case = arm("PX-R001")
            stale = torn_index(root, case)
            path = sched.receipt_path(root, case)
            preserved = sched.attempt_path(root, case, 1)
            preserved_bytes = preserved.read_bytes()
            self.assertNotEqual(stale, sched.sha256_file(path))
            with self.assertRaises(sched.ReceiptIntegrityError) as caught:
                sched.verify_receipt(root, case)
            self.assertEqual(caught.exception.reason, "changed")
            receipt = sched.recover_torn_receipt_index(root, case)
            self.assertEqual(receipt["attempt"], 2)
            self.assertEqual(sched._load_index(root)[sched.receipt_id(case)],
                             sched.sha256_file(path))
            self.assertEqual(sched.verify_receipt(root, case), receipt)
            self.assertEqual(preserved.read_bytes(), preserved_bytes)
            self.assertEqual(sched.recover_torn_receipt_index(root, case),
                             receipt)

    def test_build_plan_recovers_torn_index_and_keeps_peer_runnable(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            torn, peer = arm("PX-R001"), arm("PX-R002")
            stale = torn_index(root, torn)
            plan = build_plan(root)
            self.assertEqual(plan["blocked_arms"], 1)
            self.assertEqual(plan["blocked"][0]["reason"], "retry_grant_missing")
            self.assertEqual(plan["accepted_arms"], 0)
            self.assertEqual(plan["pending_arms"], 1)
            self.assertEqual(plan["recovered"], [{
                "receipt_id": sched.receipt_id(torn),
                "receipt_sha256": sched.sha256_file(
                    sched.receipt_path(root, torn)),
                "index_replaced": stale}])
            self.assertEqual([a["alias"] for a in sched.resume(plan, root)],
                             [peer["alias"]])

    def test_unrelated_index_digest_is_never_replaced(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            case = arm("PX-R001")
            torn_index(root, case)
            unrelated = "0" * 64
            set_index(root, case, unrelated)
            path = sched.receipt_path(root, case)
            before = path.read_bytes()
            with self.assertRaises(sched.ReceiptIntegrityError) as caught:
                sched.recover_torn_receipt_index(root, case)
            self.assertEqual(caught.exception.reason, "changed")
            self.assertEqual(sched._load_index(root)[sched.receipt_id(case)],
                             unrelated)
            self.assertEqual(path.read_bytes(), before)
            plan = build_plan(root)
            self.assertEqual(plan["blocked_arms"], 1)
            self.assertEqual(plan["blocked"][0]["reason"], "receipt_changed")

    def test_missing_preserved_prior_is_not_recovered(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            case = arm("PX-R001")
            stale = torn_index(root, case)
            sched.attempt_path(root, case, 1).unlink()
            path = sched.receipt_path(root, case)
            before = path.read_bytes()
            with self.assertRaises(sched.MissingRetryHistory):
                sched.recover_torn_receipt_index(root, case)
            self.assertEqual(sched._load_index(root)[sched.receipt_id(case)],
                             stale)
            self.assertEqual(path.read_bytes(), before)
            plan = build_plan(root)
            self.assertEqual(plan["blocked_arms"], 1)
            self.assertEqual(plan["blocked"][0]["reason"],
                             "missing_retry_history")

    def test_noncanonical_canonical_bytes_are_not_reindexed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            case = arm("PX-R001")
            stale = torn_index(root, case)
            path = sched.receipt_path(root, case)
            path.write_bytes(path.read_bytes() + b" ")
            actual = sched.sha256_file(path)
            with self.assertRaises(sched.ReceiptIntegrityError) as caught:
                sched.recover_torn_receipt_index(root, case)
            self.assertEqual(caught.exception.reason, "changed")
            self.assertEqual(sched._load_index(root)[sched.receipt_id(case)],
                             stale)
            self.assertEqual(sched.sha256_file(path), actual)


if __name__ == "__main__":
    unittest.main()
