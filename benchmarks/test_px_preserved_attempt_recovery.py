"""Complete an interrupted retry-receipt publication instead of rerunning it.

A retry writes its attempt receipt before the canonical receipt and index.
If the process stops between those writes, the canonical receipt still names
the previous attempt, so every later dispatch repeats the same retry and the
preserved attempt is never published. The observed live shape is an arm with
a canonical attempt-1 infrastructure failure and an already valid preserved
attempt-2 failure.
"""
from pathlib import Path
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from assembler_bench import px_cohort_scheduler as sched
from assembler_bench import px_parallel_supervisor as parallel


ARM = {"tool_id": "opaque", "cohort": "physical", "alias": "PX-R001",
       "input_sha256": {"R1": "a" * 64, "R2": "b" * 64},
       "source_commit": "c" * 40, "adapter_commit": "d" * 40,
       "image_sha256": "e" * 64}


def build_plan(root):
    registry = root / "registry.json"
    registry.write_text("{}")
    tool = {"id": ARM["tool_id"], "source_commit": ARM["source_commit"],
            "adapter_commit": ARM["adapter_commit"],
            "image_sha256": ARM["image_sha256"]}
    source = SimpleNamespace(
        validate=lambda **_: {("physical", ARM["alias"]): ARM["input_sha256"]},
        cases=lambda cohort: ([SimpleNamespace(alias=ARM["alias"])]
                              if cohort == "physical" else []))
    with patch.object(sched, "_tool_rows", return_value=(
            {"policy": {"frozen_seven_manifest_sha256": "f" * 64}}, [tool])), \
            patch.object(sched, "remap_candidates", return_value=([], None)):
        return sched.build_plan(registry, source, root)


class PreservedAttemptRecoveryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def interrupted_retry(self):
        """Leave canonical attempt 1 while a valid attempt 2 stays preserved."""
        sched.record_outcome(self.root, ARM, None, "failure",
                             failure_reason="identity_lost",
                             runner_receipt_sha256="f" * 64)
        canonical = sched.receipt_path(self.root, ARM)
        original_receipt = canonical.read_bytes()
        original_index = sched.index_path(self.root).read_bytes()
        sched.record_outcome(self.root, ARM, None, "failure",
                             failure_reason="identity_lost",
                             runner_receipt_sha256="1" * 64)
        preserved = sched.attempt_path(self.root, ARM, 2)
        preserved_bytes = preserved.read_bytes()
        canonical.write_bytes(original_receipt)
        sched.index_path(self.root).write_bytes(original_index)
        self.assertEqual(sched.verify_receipt(self.root, ARM)["attempt"], 1)
        return preserved, preserved_bytes

    def test_interrupted_retry_publication_is_completed(self):
        preserved, preserved_bytes = self.interrupted_retry()
        prior = sched.verify_receipt(self.root, ARM)
        adopted = sched.recover_preserved_failure(self.root, ARM, prior)
        self.assertEqual(adopted["attempt"], 2)
        self.assertEqual(sched.verify_receipt(self.root, ARM), adopted)
        self.assertEqual(preserved.read_bytes(), preserved_bytes)

    def test_changed_preserved_bytes_are_never_adopted(self):
        preserved, _ = self.interrupted_retry()
        preserved.write_bytes(preserved.read_bytes() + b"\n")
        prior = sched.verify_receipt(self.root, ARM)
        self.assertIsNone(sched.recover_preserved_failure(self.root, ARM, prior))
        self.assertEqual(sched.verify_receipt(self.root, ARM)["attempt"], 1)

    def test_adoption_requires_the_exact_prior_canonical_receipt(self):
        preserved, _ = self.interrupted_retry()
        prior = sched.verify_receipt(self.root, ARM)
        self.assertIsNone(sched.recover_preserved_failure(
            self.root, ARM, dict(prior, peak_rss_bytes=0)))
        self.assertEqual(sched.verify_receipt(self.root, ARM)["attempt"], 1)
        self.assertEqual(sched.recover_preserved_failure(self.root, ARM, prior)["attempt"], 2)
        self.assertIsNone(sched.recover_preserved_failure(self.root, ARM, prior))

    def test_execute_arm_adopts_before_dispatching_the_retry(self):
        self.interrupted_retry()
        supervisor = MagicMock(root=self.root, registry=self.root / "registry")
        supervisor._stopped.return_value = False
        request = MagicMock(key=parallel.request_key(ARM))
        with patch.object(parallel.sup, "eligibility_fingerprint",
                          return_value="pin"):
            self.assertEqual(
                parallel.execute_arm(supervisor, ARM, {}, request, "pin"),
                "already")
        supervisor._run_arm.assert_not_called()
        self.assertEqual(sched.verify_receipt(self.root, ARM)["attempt"], 2)

    def test_build_plan_completes_preserved_retry_without_dispatch(self):
        # A consumed extra-attempt grant leaves the canonical attempt out of
        # the pending queue, so only a plan-time recovery can finish it.
        preserved, preserved_bytes = self.interrupted_retry()
        plan = build_plan(self.root)
        self.assertEqual(plan["retry_recovered"], [{
            "receipt_id": sched.receipt_id(ARM), "attempt": 2}])
        self.assertEqual((plan["accepted_arms"], plan["pending_arms"]), (1, 0))
        self.assertEqual(sched.verify_receipt(self.root, ARM)["attempt"], 2)
        self.assertEqual(preserved.read_bytes(), preserved_bytes)

    def test_build_plan_keeps_changed_preserved_bytes_pending(self):
        preserved, _ = self.interrupted_retry()
        preserved.write_bytes(preserved.read_bytes() + b"\n")
        plan = build_plan(self.root)
        self.assertNotIn("retry_recovered", plan)
        self.assertEqual((plan["accepted_arms"], plan["pending_arms"]), (0, 1))
        self.assertEqual(sched.verify_receipt(self.root, ARM)["attempt"], 1)


if __name__ == "__main__":
    unittest.main()
