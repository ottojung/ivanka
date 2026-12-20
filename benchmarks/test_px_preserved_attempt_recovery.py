"""Complete an interrupted retry-receipt publication instead of rerunning it.

A retry writes its attempt receipt before the canonical receipt and index.
If the process stops between those writes, the canonical receipt still names
the previous attempt, so every later dispatch repeats the same retry and the
preserved attempt is never published. The observed live shape is an arm with
a canonical attempt-1 infrastructure failure and an already valid preserved
attempt-2 failure.
"""
from pathlib import Path
import json
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from assembler_bench import px_cohort_scheduler as sched
from assembler_bench import px_parallel_supervisor as parallel
from assembler_bench import px_retry_authorization as auth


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

    def interrupted_extra_attempt(self):
        """Leave canonical attempt 2 while a spent-grant attempt 3 is preserved."""
        for digest in ("f" * 64, "1" * 64):
            sched.record_outcome(self.root, ARM, None, "failure",
                                 failure_reason="identity_lost",
                                 runner_receipt_sha256=digest)
        guard = {auth.guard_source.RESERVE_SOURCE: "2" * 64}
        with patch.object(auth.guard_source, "verify", return_value=guard):
            auth.authorize(self.root, ARM)
            auth.claim(self.root, ARM)
        canonical = sched.receipt_path(self.root, ARM)
        original_receipt = canonical.read_bytes()
        original_index = sched.index_path(self.root).read_bytes()
        sched.record_outcome(self.root, ARM, None, "failure",
                             failure_reason="identity_lost",
                             runner_receipt_sha256="3" * 64)
        preserved = sched.attempt_path(self.root, ARM, 3)
        preserved_bytes = preserved.read_bytes()
        canonical.write_bytes(original_receipt)
        sched.index_path(self.root).write_bytes(original_index)
        self.assertEqual(sched.verify_receipt(self.root, ARM)["attempt"], 2)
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
            with self.assertRaises(parallel.Deferred):
                parallel.execute_arm(supervisor, ARM, {}, request, "pin")
        supervisor._run_arm.assert_not_called()
        self.assertEqual(sched.verify_receipt(self.root, ARM)["attempt"], 2)

    def test_build_plan_completes_preserved_retry_without_dispatch(self):
        # A consumed extra-attempt grant leaves the canonical attempt out of
        # the pending queue, so only a plan-time recovery can finish it.
        preserved, preserved_bytes = self.interrupted_retry()
        plan = build_plan(self.root)
        self.assertEqual(plan["retry_recovered"], [{
            "receipt_id": sched.receipt_id(ARM), "attempt": 2}])
        # The adopted attempt-2 harness fault is reissued under Intent 025,
        # so it stays visibly blocked until its next grant exists.
        self.assertEqual((plan["accepted_arms"], plan["pending_arms"]), (0, 0))
        self.assertEqual(plan["blocked"][0]["reason"], "retry_grant_missing")
        self.assertEqual(sched.verify_receipt(self.root, ARM)["attempt"], 2)
        self.assertEqual(preserved.read_bytes(), preserved_bytes)

    def test_build_plan_completes_spent_grant_extra_attempt(self):
        preserved, preserved_bytes = self.interrupted_extra_attempt()
        plan = build_plan(self.root)
        self.assertEqual(plan["retry_recovered"], [{
            "receipt_id": sched.receipt_id(ARM), "attempt": 3}])
        self.assertEqual((plan["accepted_arms"], plan["pending_arms"]), (0, 0))
        self.assertEqual(plan["blocked"][0]["reason"], "retry_grant_missing")
        self.assertEqual(sched.verify_receipt(self.root, ARM)["attempt"], 3)
        self.assertEqual(preserved.read_bytes(), preserved_bytes)

    def test_build_plan_blocks_arm_on_concurrent_receipt_transition(self):
        # A writer that crashes between its receipt and index renames can land
        # exactly between the plan read and the recovery lock. That is not
        # adoption evidence: block only this arm instead of failing the plan.
        self.interrupted_retry()
        canonical = sched.receipt_path(self.root, ARM).read_bytes()
        preserved = sched.attempt_path(self.root, ARM, 2).read_bytes()
        real = sched.verify_receipt
        calls = []

        def torn_after_read(root, arm):
            value = real(root, arm)
            if not calls:
                calls.append(1)
                entries = sched._load_index(root)
                del entries[sched.receipt_id(arm)]
                sched._write_index(root, entries)
            return value

        with patch.object(sched, "verify_receipt", side_effect=torn_after_read):
            plan = build_plan(self.root)
        self.assertEqual(plan["blocked_arms"], 1)
        self.assertEqual(plan["blocked"][0]["reason"], "receipt_unindexed")
        self.assertNotIn("retry_recovered", plan)
        self.assertEqual(sched.receipt_path(self.root, ARM).read_bytes(),
                         canonical)
        self.assertEqual(sched.attempt_path(self.root, ARM, 2).read_bytes(),
                         preserved)
        self.assertNotIn(sched.receipt_id(ARM), sched._load_index(self.root))

    def test_build_plan_keeps_changed_preserved_bytes_pending(self):
        preserved, _ = self.interrupted_retry()
        preserved.write_bytes(preserved.read_bytes() + b"\n")
        plan = build_plan(self.root)
        self.assertNotIn("retry_recovered", plan)
        self.assertEqual((plan["accepted_arms"], plan["pending_arms"]), (0, 1))
        self.assertEqual(sched.verify_receipt(self.root, ARM)["attempt"], 1)

    def resource_path(self):
        return (self.root / "results"
                / (sched.receipt_id(ARM) + "-resource.json"))

    def test_adoption_publishes_the_resource_record(self):
        # The interrupted writer never reached write_resource, so the adopted
        # receipt would otherwise have no matching resource evidence.
        self.interrupted_retry()
        prior = sched.verify_receipt(self.root, ARM)
        adopted = sched.recover_preserved_failure(self.root, ARM, prior)
        record = json.loads(self.resource_path().read_bytes())
        self.assertEqual(record["attempt"], adopted["attempt"])
        self.assertEqual(record["outcome"], adopted["outcome"])
        self.assertEqual(record["peak_rss_bytes"], adopted.get("peak_rss_bytes"))

    def test_build_plan_repairs_a_stale_resource_record(self):
        # An adoption that stopped after the canonical write leaves the
        # previous attempt's record beside the newer receipt; ingest refuses
        # that arm, so plan construction reconciles the derived record.
        self.interrupted_retry()
        adopted = sched.recover_preserved_failure(
            self.root, ARM, sched.verify_receipt(self.root, ARM))
        stale = sched._json_bytes(dict(sched._resource_record(ARM, adopted),
                                       attempt=1))
        self.resource_path().write_bytes(stale)
        plan = build_plan(self.root)
        self.assertEqual(plan["accepted_arms"], 0)
        self.assertEqual(plan["blocked"][0]["reason"], "retry_grant_missing")
        record = json.loads(self.resource_path().read_bytes())
        self.assertEqual(record["attempt"], 2)
        # A second plan build finds the record current and writes nothing.
        before = self.resource_path().read_bytes()
        build_plan(self.root)
        self.assertEqual(self.resource_path().read_bytes(), before)


class PreservedSuccessRecoveryTests(unittest.TestCase):
    """A success interrupted before its canonical write must not wedge the arm.

    The preserved success cannot simply be adopted at plan time: the ordinary
    post-execution diagnostics and retention still have to run, so only the
    dispatching path may complete it.
    """

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def interrupted_success(self):
        sched.record_outcome(self.root, ARM, None, "failure",
                             failure_reason="identity_lost",
                             runner_receipt_sha256="f" * 64)
        canonical = sched.receipt_path(self.root, ARM)
        index = sched.index_path(self.root)
        receipt1, index1 = canonical.read_bytes(), index.read_bytes()
        output = self.root / "outputs" / "opaque-PX-R001"
        output.mkdir(parents=True)
        final = output / sched.MAX_ARTIFACT
        final.write_text("MAX,seed,region,count\n")
        sched.record_outcome(self.root, ARM, final, "success", seconds=1.5)
        preserved = sched.attempt_path(self.root, ARM, 2)
        preserved_bytes = preserved.read_bytes()
        canonical.write_bytes(receipt1)
        index.write_bytes(index1)
        self.assertEqual(sched.verify_receipt(self.root, ARM)["attempt"], 1)
        return final, preserved, preserved_bytes

    def test_interrupted_success_publication_is_completed(self):
        _, preserved, preserved_bytes = self.interrupted_success()
        prior = sched.verify_receipt(self.root, ARM)
        adopted = sched.recover_preserved_success(self.root, ARM, prior)
        self.assertEqual(adopted["attempt"], 2)
        self.assertEqual(adopted["outcome"], "success")
        self.assertEqual(sched.receipt_path(self.root, ARM).read_bytes(),
                         preserved_bytes)
        self.assertEqual(sched.verify_receipt(self.root, ARM), adopted)
        self.assertEqual(preserved.read_bytes(), preserved_bytes)
        self.assertIsNone(sched.recover_preserved_success(self.root, ARM, prior))

    def test_changed_final_artifact_is_never_adopted(self):
        final, _, _ = self.interrupted_success()
        final.write_text("MAX,seed,region,count\nchanged\n")
        prior = sched.verify_receipt(self.root, ARM)
        self.assertIsNone(sched.recover_preserved_success(self.root, ARM, prior))
        self.assertEqual(sched.verify_receipt(self.root, ARM)["attempt"], 1)
        final.unlink()
        self.assertIsNone(sched.recover_preserved_success(self.root, ARM, prior))
        self.assertEqual(sched.verify_receipt(self.root, ARM)["attempt"], 1)

    def test_failure_and_success_recovery_stay_separate(self):
        _, preserved, _ = self.interrupted_success()
        prior = sched.verify_receipt(self.root, ARM)
        self.assertIsNone(sched.recover_preserved_failure(self.root, ARM, prior))
        self.assertEqual(sched.verify_receipt(self.root, ARM)["attempt"], 1)
        success = sched.recover_preserved_success(self.root, ARM, prior)
        self.assertEqual(success["attempt"], 2)
        self.assertEqual(preserved.read_bytes(), sched.receipt_path(
            self.root, ARM).read_bytes())

    def test_symlinked_preserved_success_is_refused(self):
        _, preserved, preserved_bytes = self.interrupted_success()
        target = self.root / "elsewhere.json"
        target.write_bytes(preserved_bytes)
        preserved.unlink()
        preserved.symlink_to(target)
        prior = sched.verify_receipt(self.root, ARM)
        self.assertIsNone(sched.recover_preserved_success(self.root, ARM, prior))
        self.assertEqual(sched.verify_receipt(self.root, ARM)["attempt"], 1)

    def test_execute_arm_completes_posthoc_for_adopted_success(self):
        final, _, preserved_bytes = self.interrupted_success()
        case = MagicMock()
        supervisor = MagicMock(root=self.root, registry=self.root / "registry")
        supervisor._stopped.return_value = False
        supervisor.source.case.return_value = case
        request = MagicMock(key=parallel.request_key(ARM))
        self.assertEqual(
            parallel.execute_arm(supervisor, ARM, {}, request, "pin"),
            "finished")
        supervisor._run_arm.assert_not_called()
        adopted = sched.verify_receipt(self.root, ARM)
        self.assertEqual(adopted["attempt"], 2)
        self.assertEqual(adopted["output_sha256"],
                         sched.sha256_file(final))
        supervisor.source.case.assert_called_once_with("physical", "PX-R001")
        supervisor._posthoc.assert_called_once_with(ARM, case, adopted)
        self.assertEqual(sched.attempt_path(self.root, ARM, 2).read_bytes(),
                         preserved_bytes)

    def test_build_plan_leaves_preserved_success_for_dispatch(self):
        # Plan construction cannot run the posthoc diagnostics, so it must
        # neither adopt the success nor accept the arm as complete.
        _, preserved, preserved_bytes = self.interrupted_success()
        plan = build_plan(self.root)
        self.assertNotIn("retry_recovered", plan)
        self.assertEqual((plan["accepted_arms"], plan["pending_arms"]), (0, 1))
        self.assertEqual(sched.verify_receipt(self.root, ARM)["attempt"], 1)
        self.assertEqual(preserved.read_bytes(), preserved_bytes)

    def interrupted_extra_success(self):
        """Leave canonical attempt 2 while a spent-grant attempt 3 success is preserved."""
        for digest in ("f" * 64, "1" * 64):
            sched.record_outcome(self.root, ARM, None, "failure",
                                 failure_reason="identity_lost",
                                 runner_receipt_sha256=digest)
        guard = {auth.guard_source.RESERVE_SOURCE: "2" * 64}
        with patch.object(auth.guard_source, "verify", return_value=guard):
            auth.authorize(self.root, ARM)
            auth.claim(self.root, ARM)
        canonical = sched.receipt_path(self.root, ARM)
        index = sched.index_path(self.root)
        receipt2, index2 = canonical.read_bytes(), index.read_bytes()
        output = self.root / "outputs" / "opaque-PX-R001"
        output.mkdir(parents=True)
        final = output / sched.MAX_ARTIFACT
        final.write_text("MAX,seed,region,count\n")
        sched.record_outcome(self.root, ARM, final, "success", seconds=1.5)
        preserved = sched.attempt_path(self.root, ARM, 3)
        preserved_bytes = preserved.read_bytes()
        canonical.write_bytes(receipt2)
        index.write_bytes(index2)
        self.assertEqual(sched.verify_receipt(self.root, ARM)["attempt"], 2)
        return final, preserved, preserved_bytes

    def test_spent_grant_success_is_adopted(self):
        final, _, _ = self.interrupted_extra_success()
        prior = sched.verify_receipt(self.root, ARM)
        adopted = sched.recover_preserved_success(self.root, ARM, prior)
        self.assertEqual(adopted["attempt"], 3)
        self.assertEqual(adopted["output_sha256"], sched.sha256_file(final))
        self.assertEqual(sched.verify_receipt(self.root, ARM), adopted)

    def test_spent_grant_success_stays_dispatchable(self):
        # The arm is otherwise accepted, so only keeping it pending lets the
        # dispatching posthoc path publish the preserved success.
        _, preserved, preserved_bytes = self.interrupted_extra_success()
        plan = build_plan(self.root)
        self.assertEqual((plan["accepted_arms"], plan["pending_arms"]), (0, 1))
        self.assertEqual([a["alias"] for a in sched.resume(plan, self.root)],
                         ["PX-R001"])
        self.assertEqual(sched.verify_receipt(self.root, ARM)["attempt"], 2)
        self.assertEqual(preserved.read_bytes(), preserved_bytes)

    def test_changed_artifact_blocks_spent_grant_arm(self):
        final, _, _ = self.interrupted_extra_success()
        final.write_text("MAX,seed,region,count\nchanged\n")
        plan = build_plan(self.root)
        self.assertEqual((plan["accepted_arms"], plan["pending_arms"]), (0, 0))
        self.assertEqual(plan["blocked"][0]["reason"], "retry_grant_missing")
        self.assertEqual(sched.resume(plan, self.root), [])

    def test_execute_arm_adopts_spent_grant_success(self):
        _, _, _ = self.interrupted_extra_success()
        case = MagicMock()
        supervisor = MagicMock(root=self.root, registry=self.root / "registry")
        supervisor._stopped.return_value = False
        supervisor.source.case.return_value = case
        request = MagicMock(key=parallel.request_key(ARM))
        self.assertEqual(
            parallel.execute_arm(supervisor, ARM, {}, request, "pin"),
            "finished")
        supervisor._run_arm.assert_not_called()
        adopted = sched.verify_receipt(self.root, ARM)
        self.assertEqual(adopted["attempt"], 3)
        supervisor._posthoc.assert_called_once_with(ARM, case, adopted)


if __name__ == "__main__":
    unittest.main()
