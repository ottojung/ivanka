"""The one authorized extra PX attempt dispatches under the parallel supervisor.

The parallel dispatcher already holds the exact per-arm lock and the shared
worker barrier when it calls ``_run_arm``. Falling back to an exclusive idle
boundary for the one-shot extra attempt therefore defers the grant forever on a
busy pool. These regressions bind the dispatch to that existing exclusive
context and prove the grant is consumed only immediately before the spawn.
"""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from assembler_bench import px_cohort_scheduler as sched
from assembler_bench import px_parallel_supervisor as parallel
from assembler_bench import px_retry_authorization as authz
from assembler_bench import px_supervisor as sup
from benchmarks.kernel_accounting.profile import ResourceProfile
from fail_closed_guard.errors import GuardExceeded
from fail_closed_guard.resource_budget import PX, Request

PRIOR = {"attempt": 2, "outcome": "failure",
         "failure_reason": "measurement_unavailable"}
GRANT = {"authorization_sha256": "a" * 64}


class ParallelExtraAttemptTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        (self.root / "registry.json").write_text("{}")
        (self.root / "baseline.json").write_text("{}")
        self.source = MagicMock()
        self.source.case.return_value = object()
        self.runner = MagicMock(return_value={"outcome": "success"})
        self.supervisor = sup.BackgroundSupervisor(
            self.root / "registry.json", self.root / "baseline.json",
            self.source, self.root, self.runner)
        self.arm = {"tool_id": "opaque", "cohort": "physical",
                    "alias": "PX-R001"}
        self.request = Request(parallel.request_key(self.arm), PX,
                               ResourceProfile(10, 4_000_000_000, True))

    def tearDown(self):
        self.tmp.cleanup()

    def _run(self, *, grant=GRANT, claim=None, admit=None,
             parallel_request="request", retry_prepared=True):
        with patch.object(sched, "verify_receipt", return_value=PRIOR), \
             patch.object(sched, "admit_arm",
                          side_effect=admit), \
             patch.object(sched, "write_resource"), \
             patch.object(sched, "write_checkpoint"), \
             patch.object(authz, "verify", return_value=grant), \
             patch.object(authz, "claim",
                          side_effect=claim) as claim_call, \
             patch.object(self.supervisor, "_record",
                          return_value={"outcome": "success",
                                        "attempt": 3}), \
             patch.object(self.supervisor, "_posthoc"), \
             patch.object(self.supervisor, "_retire_terminal"):
            self.claim_call = claim_call
            outcome = self.supervisor._run_arm(
                self.arm, {}, [],
                parallel_request=(self.request
                                  if parallel_request == "request"
                                  else None),
                retry_prepared=retry_prepared)
        return outcome, claim_call

    def test_authorized_extra_attempt_dispatches_in_parallel(self):
        order = []

        def consume(*_args, **_kwargs):
            order.append("claim")

        self.runner.side_effect = lambda *a, **k: order.append("runner") or {
            "outcome": "success"}
        outcome, claim = self._run(claim=consume)
        self.assertIsNone(outcome)
        self.runner.assert_called_once()
        self.assertEqual(claim.call_count, 1)
        # The durable one-shot consumption precedes the real spawn.
        self.assertEqual(order, ["claim", "runner"])

    def test_missing_authorization_defers_without_spawn_or_claim(self):
        outcome, claim = self._run(grant=None)
        self.assertEqual(outcome, "deferred")
        claim.assert_not_called()
        self.runner.assert_not_called()

    def test_refused_admission_leaves_the_grant_unconsumed(self):
        with self.assertRaises(GuardExceeded):
            self._run(admit=GuardExceeded("parallel_capacity_unavailable"))
        # No authorization was consumed: the arm can be admitted later.
        self.claim_call.assert_not_called()
        self.runner.assert_not_called()

    def test_consumed_authorization_defers_instead_of_spawning(self):
        outcome, claim = self._run(
            claim=ValueError("retry authorization was already consumed"))
        self.assertEqual(outcome, "deferred")
        self.assertEqual(claim.call_count, 1)
        self.runner.assert_not_called()

    def test_serial_extra_attempt_still_dispatches(self):
        outcome, claim = self._run(parallel_request=None)
        self.assertIsNone(outcome)
        self.runner.assert_called_once()
        self.assertEqual(claim.call_count, 1)


if __name__ == "__main__":
    unittest.main()
