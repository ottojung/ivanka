"""Explicit fresh-absence retention path for one failed PX arm."""
import hashlib
import json
from contextlib import nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest import mock

from benchmarks import clean_run
from benchmarks.assembler_bench import px_attempt_retention as attempts
from benchmarks.clean_run import (SharedStore, clean_unsealed_px,
                                  fresh_absence_admission)

CID = "1" * 64


class FreshAbsenceProbeTests(unittest.TestCase):
    def store(self, root):
        return SharedStore(root)

    def test_two_listings_must_both_lack_the_exact_cid(self):
        with TemporaryDirectory() as td:
            root = Path(td).resolve()
            store = self.store(root)
            with mock.patch.object(clean_run.pilot, "ROOT", root), \
                 mock.patch.object(clean_run.pilot, "command") as command:
                command.side_effect = [clean_run.pilot.STORE, "2" * 64] * 2
                self.assertTrue(store.fresh_absent(CID))
                command.side_effect = [clean_run.pilot.STORE, CID,
                                   clean_run.pilot.STORE, "2" * 64]
                self.assertFalse(store.fresh_absent(CID))
                command.side_effect = [clean_run.pilot.STORE, "2" * 64,
                                   clean_run.pilot.STORE, CID]
                self.assertFalse(store.fresh_absent(CID))

    def test_wrong_graph_root_is_a_refusal(self):
        with TemporaryDirectory() as td:
            root = Path(td).resolve()
            with mock.patch.object(clean_run.pilot, "ROOT", root), \
                 mock.patch.object(clean_run.pilot, "command",
                                   return_value="/wrong"):
                self.assertFalse(self.store(root).fresh_absent(CID))

    def test_probe_error_is_not_absence(self):
        with TemporaryDirectory() as td:
            root = Path(td).resolve()
            with mock.patch.object(clean_run.pilot, "ROOT", root), \
                 mock.patch.object(clean_run.pilot, "command",
                                   side_effect=RuntimeError("podman failed")):
                self.assertFalse(self.store(root).fresh_absent(CID))

    def test_malformed_cid_is_never_absent(self):
        with TemporaryDirectory() as td:
            self.assertFalse(self.store(Path(td).resolve()).fresh_absent("1" * 63))

    def test_malformed_inventory_is_a_refusal(self):
        with TemporaryDirectory() as td:
            root = Path(td).resolve()
            with mock.patch.object(clean_run.pilot, "ROOT", root), \
                 mock.patch.object(clean_run.pilot, "command") as command:
                command.side_effect = [clean_run.pilot.STORE, "not-a-cid"]
                self.assertFalse(self.store(root).fresh_absent(CID))


class FreshAbsenceAdmissionTests(unittest.TestCase):
    def receipt(self, **over):
        row = {"terminal": True, "outcome": "failure", "attempt": 1}
        row.update(over)
        return row

    def test_ordinary_failed_terminal_attempt_is_admitted(self):
        fresh_absence_admission(self.receipt(), False)

    def test_success_requires_a_superseded_seal(self):
        with self.assertRaisesRegex(ValueError, "superseded"):
            fresh_absence_admission(self.receipt(outcome="success"), False)
        fresh_absence_admission(
            self.receipt(outcome="success", attempt=2), False, superseded=True)

    def test_unterminal_receipt_is_refused(self):
        with self.assertRaisesRegex(ValueError, "terminal"):
            fresh_absence_admission(self.receipt(terminal=False), False)

    def test_attempt_must_be_a_bounded_int(self):
        for attempt in (0, 3, True, "1", None):
            with self.assertRaisesRegex(ValueError, "bounded attempt"):
                fresh_absence_admission(self.receipt(attempt=attempt), False)

    def test_retry_preserved_is_refused(self):
        with self.assertRaisesRegex(ValueError, "preserved for retry"):
            fresh_absence_admission(self.receipt(), True)


class CleanUnsealedControlTests(unittest.TestCase):
    def arm_root(self, td):
        root = Path(td).resolve()
        arm = root / "outputs" / "tool-PX-R001"
        (arm / "scratch").mkdir(parents=True)
        (arm / "scratch" / "junk.tmp").write_text("junk\n")
        return root, arm

    def run_clean(self, arm, *, apply, allow, absent=True,
                  retire_result=None):
        receipt = {"terminal": True, "outcome": "failure", "attempt": 1,
                       "runner_receipt_sha256": "a" * 64}
        identity = ("tool-physical-PX-R001", {"alias": "PX-R001"},
                    receipt, CID, {"released_lease": "x"}, False)
        retired = retire_result or {"policy_verified": True,
                                    "removed_unlisted_allocated_bytes": 4096}
        with mock.patch.object(clean_run, "arm_lock",
                               return_value=nullcontext()), \
             mock.patch.object(clean_run, "unsealed_px_identity",
                               return_value=identity) as identify, \
             mock.patch.object(clean_run.px, "retire_finished_arm",
                               return_value=retired) as retire, \
             mock.patch.object(clean_run.SharedStore, "fresh_absent",
                               return_value=absent) as probe:
            store = SharedStore(Path(arm).parent.parent)
            result = clean_unsealed_px(arm, store, apply,
                                       allow_fresh_absence=allow)
        return result, identify, retire, probe

    def test_apply_probes_absence_again_under_the_arm_lock(self):
        with TemporaryDirectory() as td:
            _, arm = self.arm_root(td)
            result, _, retire, probe = self.run_clean(
                arm, apply=True, allow=True, absent=True)
            self.assertEqual(result["status"], "cleaned")
            probe.assert_called_once_with(CID)
            retire.assert_called_once()

    def test_changed_absence_refuses_before_retention(self):
        with TemporaryDirectory() as td:
            _, arm = self.arm_root(td)
            with self.assertRaisesRegex(ValueError, "absence changed"):
                self.run_clean(arm, apply=True, allow=True, absent=False)

    def test_without_the_explicit_flag_no_fresh_probe_is_used(self):
        with TemporaryDirectory() as td:
            _, arm = self.arm_root(td)
            result, _, _, probe = self.run_clean(arm, apply=False, allow=False)
            self.assertEqual(result["status"], "planned")
            probe.assert_not_called()

    def test_dry_run_never_probes_or_retires(self):
        with TemporaryDirectory() as td:
            _, arm = self.arm_root(td)
            result, _, retire, probe = self.run_clean(arm, apply=False, allow=True)
            self.assertEqual(result["status"], "planned")
            probe.assert_not_called()
            retire.assert_not_called()

    def test_fresh_absence_is_scoped_to_one_px_output_arm(self):
        with TemporaryDirectory() as td:
            root = Path(td).resolve()
            (root / "misc").mkdir()
            with self.assertRaises(SystemExit):
                clean_run.main([str(root), "--fresh-absence"])


class UnsealedIdentityFreshTests(unittest.TestCase):
    def identity(self, receipt, *, retry=False, proof=None):
        with TemporaryDirectory() as td:
            root = Path(td).resolve()
            folder = root / "outputs" / "tool-PX-R001"
            folder.mkdir(parents=True)
            store = SharedStore(root)
            arm = {"tool_id": "tool", "alias": "PX-R001", "cohort": "physical"}
            proof = proof if proof is not None else {"retry_absence_check": True}
            with mock.patch.object(clean_run.sched, "arm_from_receipt",
                                   return_value=arm), \
                 mock.patch.object(clean_run.px, "arm_output_dir",
                                   return_value=folder), \
                 mock.patch.object(clean_run.sched, "verify_receipt",
                                   return_value=receipt), \
                 mock.patch.object(clean_run, "_retry_preserved",
                                   return_value=retry), \
                 mock.patch.object(clean_run, "_active_fds", return_value=None), \
                 mock.patch.object(clean_run.SharedStore, "launcher_proof",
                                   return_value=(CID, proof)) as launcher, \
                 mock.patch.object(clean_run.SharedStore, "lease_active",
                                   return_value=False), \
                 mock.patch.object(clean_run.SharedStore, "dead",
                                   return_value=True):
                result = clean_run.unsealed_px_identity(
                    folder, store, allow_fresh_absence=True)
                return result, launcher

    def failure(self, **over):
        row = {"terminal": True, "outcome": "failure", "attempt": 1}
        row.update(over)
        return row

    def test_failed_arm_with_missing_cleanup_uses_fresh_absence(self):
        result, launcher = self.identity(self.failure())
        self.assertEqual(result[3], CID)
        fresh = launcher.call_args.kwargs["fresh_absence"]
        self.assertEqual(fresh.__func__, SharedStore.fresh_absent)

    def test_present_cleanup_proof_is_not_resealed_as_fresh(self):
        with self.assertRaisesRegex(ValueError, "not applicable"):
            self.identity(self.failure(), proof={})

    def test_success_without_a_superseded_seal_is_refused_with_the_flag(self):
        with self.assertRaisesRegex(ValueError, "superseded"):
            self.identity(self.failure(outcome="success"))

    def test_retry_preserved_is_refused_with_the_flag(self):
        with self.assertRaisesRegex(ValueError, "preserved for retry"):
            self.identity(self.failure(), retry=True)

    def test_watchdog_arm_never_gets_fresh_absence(self):
        _, launcher = self.identity(
            self.failure(failure_reason="watchdog_evidence_unreadable"))
        self.assertNotIn("fresh_absence", launcher.call_args.kwargs)
        self.assertTrue(launcher.call_args.kwargs["allow_watchdog_terminal"])


class ReconciledLeaseBindingTests(unittest.TestCase):
    def fixture(self, root, *, close_proof=None):
        cid = "1" * 64
        log = root / "run-example.log"
        log.write_bytes(b"terminal launcher log")
        digest = hashlib.sha256(log.read_bytes()).hexdigest()
        report = {"tool": "skesa", "mode": "pilot", "status": "killed",
                  "reason": "measurement_unavailable", "bound_cid": cid,
                  "pilot_cleanup": {"pilot_container_id": cid,
                                    "fresh_absence_check": True},
                  "guard_result": {"cid": cid}}
        log.with_suffix(".json").write_text(json.dumps(report))
        prior = {"tool_id": "skesa", "outcome": "failure",
                 "failure_reason": "measurement_unavailable", "attempt": 1,
                 "runner_receipt_sha256": digest}
        active = {"state": "active", "owner": "example", "cid": cid}
        close = {"state": "reconciled", "owner": "example", "cid": cid}
        if close_proof is not None:
            close = dict(close, proof=close_proof)
        leases = {"example": [("active", active), ("reconciled", close)]}
        return prior, {digest: [(log.with_suffix(".json"), report)]}, leases

    def test_reconciled_lease_needs_explicit_fresh_absence(self):
        with TemporaryDirectory() as td:
            root = Path(td).resolve()
            prior, reports, leases = self.fixture(root)
            with self.assertRaisesRegex(ValueError, "not released"):
                attempts._bound_report(root, prior, reports, leases)
            cid, source = attempts._bound_report(
                root, prior, reports, leases, retry_absence=lambda c: True)
            self.assertEqual(cid, "1" * 64)
            self.assertEqual(source["lease_state"], "reconciled")
            self.assertEqual(source["lease_absence"], "fresh")

    def test_false_fresh_absence_still_refuses(self):
        with TemporaryDirectory() as td:
            root = Path(td).resolve()
            prior, reports, leases = self.fixture(root)
            with self.assertRaisesRegex(ValueError, "lacks exact-CID proof"):
                attempts._bound_report(root, prior, reports, leases,
                                       retry_absence=lambda c: False)


class RetireFinishedSealTests(unittest.TestCase):
    def test_launcher_binding_is_sealed_without_changing_source_hashes(self):
        with TemporaryDirectory() as td:
            root = Path(td).resolve()
            output = root / "outputs" / "tool-PX-R001"
            output.mkdir(parents=True)
            arm = {"tool_id": "tool", "alias": "PX-R001", "cohort": "physical"}
            cid, digest, receipt_sha = "1" * 64, "a" * 64, "c" * 64
            receipt = {"outcome": "failure", "runner_receipt_sha256": digest}
            report = {"retention_container_id": cid,
                      "runner_receipt_sha256": digest}
            binding = {"launcher_report": "b" * 64, "launcher_log": digest,
                       "retry_absence_check": True, "lease_state": "reconciled",
                       "lease_absence": "fresh"}
            with mock.patch.object(clean_run.px.sched, "sha256_file",
                                   return_value=receipt_sha), \
                 mock.patch.object(clean_run.px.sched, "verify_receipt",
                                   return_value=receipt), \
                 mock.patch.object(clean_run.px, "_observed_dead",
                                   return_value=True), \
                 mock.patch.object(clean_run.px, "native_artifacts",
                                   return_value={}), \
                 mock.patch.object(clean_run.px, "terminal_retire",
                                   return_value={"retired": True}):
                clean_run.px.retire_finished_arm(
                    root, arm, receipt, report, launcher_binding=binding)
            seal = json.loads((output / "terminal_evidence.json").read_text())
            self.assertEqual(seal["launcher_binding"], binding)
            self.assertEqual(seal["source_hashes"],
                             {"receipt": receipt_sha, "launcher_log": digest,
                              "launcher_container_id": cid})

    def test_no_binding_keeps_the_historical_seal_shape(self):
        with TemporaryDirectory() as td:
            root = Path(td).resolve()
            output = root / "outputs" / "tool-PX-R001"
            output.mkdir(parents=True)
            arm = {"tool_id": "tool", "alias": "PX-R001", "cohort": "physical"}
            cid, digest, receipt_sha = "1" * 64, "a" * 64, "c" * 64
            receipt = {"outcome": "failure", "runner_receipt_sha256": digest}
            report = {"retention_container_id": cid,
                      "runner_receipt_sha256": digest}
            with mock.patch.object(clean_run.px.sched, "sha256_file",
                                   return_value=receipt_sha), \
                 mock.patch.object(clean_run.px.sched, "verify_receipt",
                                   return_value=receipt), \
                 mock.patch.object(clean_run.px, "_observed_dead",
                                   return_value=True), \
                 mock.patch.object(clean_run.px, "native_artifacts",
                                   return_value={}), \
                 mock.patch.object(clean_run.px, "terminal_retire",
                                   return_value={"retired": True}):
                clean_run.px.retire_finished_arm(root, arm, receipt, report)
            seal = json.loads((output / "terminal_evidence.json").read_text())
            self.assertNotIn("launcher_binding", seal)


if __name__ == "__main__":
    unittest.main()
