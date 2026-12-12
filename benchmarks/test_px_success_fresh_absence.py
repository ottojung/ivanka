"""Explicit fresh-absence re-proof for a superseded successful PX arm.

A successful attempt whose launcher teardown predates the recorded
``fresh_absence_check`` field may be retired only through the explicit
``--fresh-absence`` opt-in.  The exact bound CID must be absent from two
uncached pinned-store listings, its worker lease must be closed, no writer may
hold the arm, and the receipt/canonical seal hashes must not change during the
re-proof.  The historical launcher proof is still preferred: when it is
complete this path records no substituted absence.
"""
import hashlib
import json
from contextlib import nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest import mock

from benchmarks import clean_run
from benchmarks import retained_artifacts as r
from benchmarks.assembler_bench import px_attempt_retention as attempts
from benchmarks.clean_run import SharedStore, fresh_absence_admission

CID = "1" * 64
OTHER_CID = "2" * 64
LOG = "a" * 64


def absence(cid=CID):
    return {"pilot_container_id": cid, "fresh_absence_check": True}


def teardown(cid=CID, **over):
    row = {"cid": cid, "container_removed": True, "kernel_enforcement": False}
    row.update(over)
    return row


def launcher_fixture(root, *, teardown_row=None, cleanup=True,
                    lease_state="released", lease_proof=None,
                    prior_active=True, release_owner="example"):
    """One successful attempt-2 launcher report with a closed lease."""
    root = Path(root).resolve()
    log = root / "run-example.log"
    log.write_bytes(b"terminal launcher log")
    digest = hashlib.sha256(log.read_bytes()).hexdigest()
    report = {
        "tool": "minia", "mode": "pilot", "status": "finished",
        "exit_code": 0, "bound_cid": CID, "log_sha256": digest,
        "pilot_cleanup": absence() if cleanup else None,
        "guard_result": {
            "cid": CID,
            "teardown": (teardown() if teardown_row is None else teardown_row)},
    }
    log.with_suffix(".json").write_text(json.dumps(report))
    prior = {"tool_id": "minia", "outcome": "success", "failure_reason": None,
             "attempt": 2, "runner_receipt_sha256": digest}
    rows = []
    if prior_active:
        rows.append(("active", {"state": "active", "owner": "example",
                                "cid": CID}))
    if lease_state == "released":
        rows.append(("released", {
            "state": "released", "owner": release_owner, "cid": CID,
            "proof": absence() if lease_proof is None else lease_proof}))
    elif lease_state == "reconciled":
        rows.append(("reconciled", {
            "state": "reconciled", "owner": release_owner, "cid": CID,
            "proof": {} if lease_proof is None else lease_proof}))
    return prior, {digest: [(log.with_suffix(".json"), report)]}, \
        {"example": rows}


class SuccessReproofBindingTests(unittest.TestCase):
    def bind(self, *, probe=lambda cid: True, **fixture):
        with TemporaryDirectory() as td:
            root = Path(td).resolve()
            prior, reports, leases = launcher_fixture(root, **fixture)
            return attempts._bound_report(
                root, prior, reports, leases, allow_success=True,
                success_absence=probe)

    def test_missing_historical_fresh_check_is_reproved(self):
        probed = []
        cid, source = self.bind(probe=lambda value: probed.append(value) or True)
        self.assertEqual(cid, CID)
        self.assertEqual(probed, [CID])
        self.assertIs(source["success_absence_check"], True)

    def test_complete_historical_proof_is_preferred_without_a_substitution(self):
        def probe(_cid):
            self.fail("fresh absence must not replace a complete teardown proof")

        _, source = self.bind(
            probe=probe, teardown_row=teardown(fresh_absence_check=True))
        self.assertNotIn("success_absence_check", source)

    def test_without_the_explicit_reproof_success_still_refuses(self):
        with TemporaryDirectory() as td:
            root = Path(td).resolve()
            prior, reports, leases = launcher_fixture(root)
            with self.assertRaisesRegex(ValueError, "successful teardown"):
                attempts._bound_report(root, prior, reports, leases,
                                       allow_success=True)

    def test_false_fresh_absence_refuses(self):
        with self.assertRaisesRegex(ValueError, "fresh exact-CID absence"):
            self.bind(probe=lambda _cid: False)

    def test_teardown_cid_must_match_the_bound_cid(self):
        with self.assertRaisesRegex(ValueError, "successful teardown"):
            self.bind(teardown_row=teardown(cid=OTHER_CID))

    def test_container_removed_must_be_proven(self):
        with self.assertRaisesRegex(ValueError, "successful teardown"):
            self.bind(teardown_row=teardown(container_removed=False))

    def test_explicitly_failed_fresh_check_is_never_overridden(self):
        with self.assertRaisesRegex(ValueError, "successful teardown"):
            self.bind(teardown_row=teardown(fresh_absence_check=False))

    def test_missing_teardown_is_refused(self):
        with self.assertRaisesRegex(ValueError, "successful teardown"):
            self.bind(teardown_row={})

    def test_missing_pilot_cleanup_is_still_refused(self):
        with self.assertRaisesRegex(ValueError, "terminal CID"):
            self.bind(cleanup=False)

    def test_reconciled_close_proof_is_accepted(self):
        proof = {"cid": CID, "fresh_absence_check": True,
                 "absence_proof": {"observed_absent": True}}
        _, source = self.bind(lease_state="reconciled", lease_proof=proof)
        self.assertEqual(source["lease_state"], "reconciled")
        self.assertEqual(source["lease_absence"], "close-proof")

    def test_reconciled_lease_may_use_the_fresh_probe(self):
        _, source = self.bind(lease_state="reconciled")
        self.assertEqual(source["lease_absence"], "fresh")

    def test_reconciled_lease_without_proof_and_absent_probe_refuses(self):
        with self.assertRaisesRegex(ValueError, "lacks exact-CID proof"):
            self.bind(lease_state="reconciled", probe=lambda _cid: False)

    def test_unreleased_lease_is_refused(self):
        with self.assertRaisesRegex(ValueError, "not released"):
            self.bind(lease_state="active")

    def test_foreign_active_lease_owner_is_refused(self):
        with self.assertRaisesRegex(ValueError, "foreign or rebound"):
            self.bind(release_owner="another-owner")


class SuccessAdmissionTests(unittest.TestCase):
    def receipt(self, **over):
        row = {"terminal": True, "outcome": "success", "attempt": 2}
        row.update(over)
        return row

    def test_superseded_success_is_admitted(self):
        fresh_absence_admission(self.receipt(), False, superseded=True)

    def test_success_without_a_superseded_seal_is_refused(self):
        for superseded in (None, False):
            with self.subTest(superseded=superseded):
                with self.assertRaisesRegex(ValueError, "superseded"):
                    fresh_absence_admission(self.receipt(), False,
                                            superseded=superseded)

    def test_success_attempt_must_be_a_bounded_retry(self):
        for attempt in (1, 0, 4, True, "2", None):
            with self.subTest(attempt=attempt):
                with self.assertRaisesRegex(ValueError, "bounded attempt"):
                    fresh_absence_admission(self.receipt(attempt=attempt),
                                            False, superseded=True)

    def test_success_still_refuses_a_retry_preserved_attempt(self):
        with self.assertRaisesRegex(ValueError, "preserved for retry"):
            fresh_absence_admission(self.receipt(), True, superseded=True)

    def test_unterminal_success_is_refused(self):
        with self.assertRaisesRegex(ValueError, "terminal"):
            fresh_absence_admission(self.receipt(terminal=False), False,
                                    superseded=True)

    def test_ordinary_failure_path_is_unchanged(self):
        fresh_absence_admission(
            {"terminal": True, "outcome": "failure", "attempt": 1}, False)
        with self.assertRaisesRegex(ValueError, "bounded attempt"):
            fresh_absence_admission(
                {"terminal": True, "outcome": "failure", "attempt": 3}, False)


class SuccessUnsealedIdentityTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        (self.root / "state" / "parallel-arm-locks").mkdir(parents=True)
        (self.root / ".global-worker.lock").touch()
        self.folder = self.root / "outputs" / "minia-PX-R001"
        self.folder.mkdir(parents=True)
        (self.folder / "scratch").mkdir()
        (self.folder / "scratch" / "reads.fastq").write_text("read\n")
        final = self.folder / "conseq.csv"
        final.write_text("ACGT\n")
        self.output_sha = hashlib.sha256(final.read_bytes()).hexdigest()
        self.arm = {"tool_id": "minia", "cohort": "physical",
                    "alias": "PX-R001"}
        self.ident = "minia-physical-PX-R001"
        self.receipt = {"terminal": True, "outcome": "success", "attempt": 2,
                        "output_sha256": self.output_sha,
                        "runner_receipt_sha256": LOG}
        self.receipt_path = (self.root / "receipts"
                             / (self.ident + ".json"))
        self.receipt_path.parent.mkdir(parents=True)
        self.receipt_path.write_text(json.dumps(self.receipt))
        self.seal = self.folder / "terminal_evidence.json"
        self.seal.write_text('{"historical": "attempt-1"}\n')

    def identity(self, *, proof=None, superseded=True, active_fd=None,
                 lease=False, mutate=None):
        store = SharedStore(self.root)
        proof = proof if proof is not None else {
            "released_lease": "b" * 64, "success_absence_check": True}

        def launcher(*_args, **_kwargs):
            if mutate is not None:
                mutate()
            return CID, proof

        with mock.patch.object(clean_run.sched, "arm_from_receipt",
                               return_value=self.arm), \
             mock.patch.object(clean_run.px, "arm_output_dir",
                               return_value=self.folder), \
             mock.patch.object(clean_run.sched, "verify_receipt",
                               return_value=self.receipt), \
             mock.patch.object(clean_run, "_retry_preserved",
                               return_value=False), \
             mock.patch.object(clean_run, "superseded_terminal_seal",
                               return_value=superseded), \
             mock.patch.object(clean_run, "_active_fds",
                               return_value=active_fd), \
             mock.patch.object(clean_run.SharedStore, "launcher_proof",
                               side_effect=launcher) as bound, \
             mock.patch.object(clean_run.SharedStore, "lease_active",
                               return_value=lease), \
             mock.patch.object(clean_run.SharedStore, "dead",
                               return_value=True), \
             mock.patch.object(clean_run.px, "_verified_json",
                               side_effect=lambda path: (
                                   {"output_sha256": self.output_sha}
                                   if Path(path).parent.name == "diagnostics"
                                   else {"results": True})), \
             mock.patch.object(clean_run.px, "diagnostics_complete",
                               return_value=True):
            result = clean_run.unsealed_px_identity(
                self.folder, store, allow_fresh_absence=True)
        return result, bound

    def test_success_uses_the_explicit_reproof_and_records_the_seal(self):
        result, bound = self.identity()
        self.assertEqual(result[3], CID)
        self.assertIn("success_absence", bound.call_args.kwargs)
        self.assertNotIn("fresh_absence", bound.call_args.kwargs)
        self.assertEqual(result[4]["terminal_seal"],
                         r._hash(self.seal))

    def test_success_without_a_superseded_seal_is_refused(self):
        with self.assertRaisesRegex(ValueError, "superseded"):
            self.identity(superseded=False)

    def test_historical_proof_present_is_not_resealed_as_fresh(self):
        with self.assertRaisesRegex(ValueError, "not applicable"):
            self.identity(proof={"released_lease": "b" * 64})

    def test_active_writer_or_cwd_is_refused(self):
        with self.assertRaisesRegex(ValueError, "ownership unresolved"):
            self.identity(active_fd="12345")

    def test_active_lease_is_refused(self):
        with self.assertRaisesRegex(ValueError, "ownership unresolved"):
            self.identity(lease=True)

    def test_receipt_change_during_the_reproof_is_refused(self):
        def mutate():
            self.receipt_path.write_text(json.dumps({**self.receipt,
                                                    "attempt": 2,
                                                    "extra": True}))

        with self.assertRaisesRegex(ValueError, "changed during"):
            self.identity(mutate=mutate)

    def test_canonical_seal_change_during_the_reproof_is_refused(self):
        def mutate():
            self.seal.write_text('{"historical": "rewritten"}\n')

        with self.assertRaisesRegex(ValueError, "changed during"):
            self.identity(mutate=mutate)

    def test_store_forwards_the_success_probe_not_the_retry_probe(self):
        (self.root / ".worker-lease.jsonl").write_text("")
        probe = lambda _cid: True
        with mock.patch.object(attempts, "_bound_report",
                               return_value=(CID, {})) as bound:
            SharedStore(self.root).launcher_proof(
                self.receipt, success_absence=probe)
        self.assertIs(bound.call_args.kwargs["success_absence"], probe)
        self.assertIsNone(bound.call_args.kwargs["retry_absence"])


class SuccessCleanControlTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        (self.root / "state" / "parallel-arm-locks").mkdir(parents=True)
        (self.root / ".global-worker.lock").touch()
        self.folder = self.root / "outputs" / "minia-PX-R001"
        (self.folder / "scratch").mkdir(parents=True)
        (self.folder / "scratch" / "reads.fastq").write_text("read\n")
        self.seal = self.folder / "terminal_evidence.json"
        self.seal.write_text('{"historical": "attempt-1"}\n')
        self.proof = {"released_lease": "b" * 64,
                      "success_absence_check": True,
                      "terminal_seal": r._hash(self.seal)}

    def run_clean(self, *, apply, absent=True, retire_result=None,
                  mutate_on_probe=None):
        identity = ("minia-physical-PX-R001", {"alias": "PX-R001"},
                    {"terminal": True, "outcome": "success", "attempt": 2,
                     "runner_receipt_sha256": LOG},
                    CID, dict(self.proof), False)
        retired = retire_result or {"policy_verified": True,
                                    "removed_unlisted_allocated_bytes": 4096}

        def probe(_cid):
            if mutate_on_probe is not None:
                mutate_on_probe()
            return absent

        with mock.patch.object(clean_run, "arm_lock",
                               return_value=nullcontext()), \
             mock.patch.object(clean_run, "unsealed_px_identity",
                               return_value=identity), \
             mock.patch.object(clean_run.px, "retire_finished_arm",
                               return_value=retired) as retire, \
             mock.patch.object(clean_run.SharedStore, "fresh_absent",
                               side_effect=probe) as bound:
            store = SharedStore(self.root)
            result = clean_run.clean_unsealed_px(
                self.folder, store, apply, allow_fresh_absence=True)
        return result, retire, bound

    def test_apply_reproves_absence_under_the_arm_lock_before_retirement(self):
        result, retire, probe = self.run_clean(apply=True)
        self.assertEqual(result["status"], "cleaned")
        probe.assert_called_once_with(CID)
        self.assertEqual(
            retire.call_args.kwargs["launcher_binding"]["terminal_seal"],
            self.proof["terminal_seal"])

    def test_changed_absence_refuses_before_retention(self):
        with self.assertRaisesRegex(ValueError, "absence changed"):
            self.run_clean(apply=True, absent=False)

    def test_changed_canonical_seal_refuses_before_retention(self):
        with self.assertRaisesRegex(ValueError, "terminal seal changed"):
            self.run_clean(
                apply=True,
                mutate_on_probe=lambda: self.seal.write_text("changed\n"))

    def test_dry_run_never_probes_or_retires(self):
        result, retire, probe = self.run_clean(apply=False)
        self.assertEqual(result["status"], "planned")
        probe.assert_not_called()
        retire.assert_not_called()


if __name__ == "__main__":
    unittest.main()
