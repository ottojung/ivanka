"""Exact watchdog terminal identity for unsealed PX storage retirement."""
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from benchmarks import auto_terminal_retire as auto
from benchmarks import clean_run
from benchmarks.assembler_bench import px_attempt_retention as attempts


def absence(cid):
    return {"pilot_container_id": cid, "fresh_absence_check": True}


def teardown(cid):
    return {"cid": cid, "container_removed": True, "fresh_absence_check": True}


def watchdog_root(root, *, cid="1" * 64, attempt=1):
    """A launcher report and lease pair shaped like the real watchdog failure."""
    log = root / "run-example.log"
    log.write_bytes(b"terminal launcher log")
    digest = hashlib.sha256(log.read_bytes()).hexdigest()
    report = {"tool": "skesa", "mode": "pilot", "status": "failed",
              "reason": "watchdog_evidence_unreadable", "bound_cid": cid,
              "watchdog_error": "journal_unreadable",
              "pilot_cleanup": absence(cid),
              "guard_result": {"cid": cid, "teardown": teardown(cid)}}
    log.with_suffix(".json").write_text(json.dumps(report))
    prior = {"tool_id": "skesa", "outcome": "failure",
             "failure_reason": "watchdog_evidence_unreadable", "attempt": attempt,
             "runner_receipt_sha256": digest}
    active = {"state": "active", "owner": "example", "cid": cid}
    release = {"state": "released", "owner": "example", "cid": cid,
               "proof": absence(cid)}
    return prior, {digest: [(log.with_suffix(".json"), report)]}, \
        {"example": [("active", active), ("released", release)]}


class WatchdogTerminalBindingTests(unittest.TestCase):
    def test_exact_watchdog_report_binds_only_for_terminal_retirement(self):
        with TemporaryDirectory() as td:
            root = Path(td).resolve()
            prior, reports, leases = watchdog_root(root)
            with self.assertRaisesRegex(ValueError, "terminal CID"):
                attempts._bound_report(root, prior, reports, leases)
            cid, binding = attempts._bound_report(
                root, prior, reports, leases, allow_watchdog_terminal=True)
            self.assertEqual(cid, "1" * 64)
            self.assertIn("released_lease", binding)

    def test_missing_teardown_is_refused(self):
        with TemporaryDirectory() as td:
            root = Path(td).resolve()
            prior, reports, leases = watchdog_root(root)
            path, report = reports[prior["runner_receipt_sha256"]][0]
            bad = {key: value for key, value in report.items() if key != "guard_result"}
            with self.assertRaisesRegex(ValueError, "terminal CID"):
                attempts._bound_report(root, prior, {prior["runner_receipt_sha256"]:
                                                    [(path, bad)]}, leases,
                                        allow_watchdog_terminal=True)

    def test_wrong_cid_is_refused(self):
        with TemporaryDirectory() as td:
            root = Path(td).resolve()
            prior, reports, leases = watchdog_root(root)
            path, report = reports[prior["runner_receipt_sha256"]][0]
            for change in ({"bound_cid": "2" * 64},
                           {"guard_result": {"cid": "1" * 64,
                                             "teardown": teardown("2" * 64)}}):
                with self.assertRaisesRegex(ValueError, "terminal CID"):
                    attempts._bound_report(
                        root, prior, {prior["runner_receipt_sha256"]:
                                      [(path, dict(report, **change))]},
                        leases, allow_watchdog_terminal=True)

    def test_missing_watchdog_error_is_refused(self):
        with TemporaryDirectory() as td:
            root = Path(td).resolve()
            prior, reports, leases = watchdog_root(root)
            path, report = reports[prior["runner_receipt_sha256"]][0]
            bad = dict(report, watchdog_error="")
            with self.assertRaisesRegex(ValueError, "terminal CID"):
                attempts._bound_report(root, prior, {prior["runner_receipt_sha256"]:
                                                    [(path, bad)]}, leases,
                                        allow_watchdog_terminal=True)

    def test_attempt_outside_ordinary_budget_is_refused(self):
        with TemporaryDirectory() as td:
            root = Path(td).resolve()
            prior, reports, leases = watchdog_root(root, attempt=3)
            with self.assertRaisesRegex(ValueError, "terminal CID"):
                attempts._bound_report(root, prior, reports, leases,
                                       allow_watchdog_terminal=True)

    def test_mismatched_lease_is_refused(self):
        with TemporaryDirectory() as td:
            root = Path(td).resolve()
            prior, reports, leases = watchdog_root(root)
            release = leases["example"][-1][1]
            leases["example"][-1] = ("released", dict(release, cid="2" * 64))
            with self.assertRaisesRegex(ValueError, "not released"):
                attempts._bound_report(root, prior, reports, leases,
                                       allow_watchdog_terminal=True)

    def test_legacy_success_without_teardown_is_still_refused(self):
        with TemporaryDirectory() as td:
            root = Path(td).resolve()
            log = root / "run-legacy.log"
            log.write_bytes(b"legacy launcher log")
            digest = hashlib.sha256(log.read_bytes()).hexdigest()
            report = {"tool": "skesa", "mode": "pilot", "status": "finished",
                      "exit_code": 0, "bound_cid": "3" * 64}
            log.with_suffix(".json").write_text(json.dumps(report))
            prior = {"tool_id": "skesa", "outcome": "success",
                     "failure_reason": None, "attempt": 1,
                     "runner_receipt_sha256": digest}
            with self.assertRaisesRegex(ValueError, "successful teardown"):
                attempts._bound_report(
                    root, prior, {digest: [(log.with_suffix(".json"), report)]},
                    {}, allow_rss_stop=True, allow_success=True)


class CleanUnsealedPxTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.root.mkdir(exist_ok=True)
        (self.root / "state" / "parallel-arm-locks").mkdir(parents=True)
        (self.root / ".global-worker.lock").write_text("")
        self.folder = self.root / "outputs" / "skesa-PX-H001"
        (self.folder / "scratch").mkdir(parents=True)
        (self.folder / "scratch" / "reads.fastq").write_text("read\n")
        (self.folder / "conseq.csv").write_text("ACGT\n")
        self.arm = {"tool_id": "skesa", "cohort": "synthetic", "alias": "PX-H001"}
        self.cid = "4" * 64
        self.receipt = {"outcome": "failure",
                        "failure_reason": "watchdog_evidence_unreadable",
                        "attempt": 1}

    def store(self, proof=None):
        calls = []

        def launcher(receipt, *, allow_watchdog_terminal=False):
            calls.append((receipt, allow_watchdog_terminal))
            if proof is not None:
                raise proof
            return self.cid, {"released_lease": "a" * 64}

        store = SimpleNamespace(
            root=self.root,
            launcher_proof=launcher,
            lease_active=lambda cid: False,
            dead=lambda cid: True,
            calls=calls)
        return store

    def run_clean(self, store, *, active_fd=None):
        with patch.object(clean_run.sched, "arm_from_receipt",
                          return_value=self.arm), \
             patch.object(clean_run.px, "arm_output_dir",
                          return_value=self.folder), \
             patch.object(clean_run.sched, "verify_receipt",
                          return_value=self.receipt), \
             patch.object(clean_run.sched, "receipt_id",
                          return_value="skesa-synthetic-PX-H001"), \
             patch.object(clean_run, "_active_fds", return_value=active_fd):
            return clean_run.clean_unsealed_px(self.folder, store, apply=False)

    def test_exact_watchdog_arm_is_planned(self):
        store = self.store()
        plan = self.run_clean(store)
        self.assertEqual(plan["status"], "planned")
        self.assertGreater(plan["planned_files"], 0)
        self.assertTrue(plan["planned_bytes"] > 0)
        self.assertEqual(store.calls[0][1], True)
        # Dry run never deletes.
        self.assertTrue((self.folder / "scratch" / "reads.fastq").exists())

    def test_live_fd_or_cwd_is_refused(self):
        with self.assertRaisesRegex(ValueError, "ownership unresolved"):
            self.run_clean(self.store(), active_fd="12345")

    def test_unsealed_arm_without_terminal_proof_is_refused(self):
        store = self.store(proof=ValueError("launcher lacks matching terminal CID proof"))
        with self.assertRaisesRegex(ValueError, "terminal CID"):
            self.run_clean(store)

    def test_preserved_retry_is_refused_before_binding(self):
        marker = (self.root / "state" / "parallel-retry-preservation"
                  / (hashlib.sha256(b"px:skesa-synthetic-PX-H001").hexdigest()
                     + ".attempt-001.json"))
        marker.parent.mkdir(parents=True)
        marker.write_text("{}")
        store = self.store()
        with self.assertRaisesRegex(ValueError, "preserved for retry"):
            self.run_clean(store)
        self.assertEqual(store.calls, [])


class AutoWatchdogAuditTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = Path(self.temp.name).resolve() / "store"
        self.root = self.store / "outputs"
        self.arm = self.root / "skesa-PX-H001"
        (self.arm / "scratch").mkdir(parents=True)
        (self.arm / "scratch" / "reads.fastq").write_text("read\n")

    def test_audit_attributes_bound_watchdog_arm_but_never_applies_it(self):
        def binding(folder, _store):
            self.assertEqual(folder, self.arm)
            return {"status": auto.WATCHDOG_ELIGIBLE,
                    "launcher_container_id": "a" * 64}

        rows = auto.audit(self.root, shared_root=self.store,
                          watchdog_binding=binding)
        row = next(x for x in rows if x["path"] == str(self.arm))
        self.assertEqual(row["status"], auto.WATCHDOG_ELIGIBLE)
        self.assertEqual(row["launcher_container_id"], "a" * 64)
        # The audit-only status never reaches the sealed-only apply path.
        result = auto.apply_rows(
            rows, root=self.root, shared_root=self.store,
            manifest_path=Path(self.temp.name) / "manifest.json",
            audit_log_path=Path(self.temp.name) / "audit.jsonl",
            retire=lambda *_: self.fail("audit-only arm must not be retired"))
        self.assertEqual(result["results"], {})

    def test_unproven_unsealed_arm_stays_unattributed(self):
        for outcome in (None, ValueError("launcher lacks matching terminal CID proof")):
            def binding(_folder, _store, outcome=outcome):
                if outcome is not None:
                    raise outcome
                return None

            rows = auto.audit(self.root, shared_root=self.store,
                              watchdog_binding=binding)
            row = next(x for x in rows if x["path"] == str(self.arm))
            self.assertEqual(row["status"], "missing_terminal_evidence")
            if outcome is not None:
                self.assertEqual(row["binding_refusal"], str(outcome))

    def test_watchdog_binding_requires_exact_identity(self):
        arm = {"tool_id": "skesa", "alias": "PX-H001"}
        bound = ("skesa-synthetic-PX-H001", arm, {"outcome": "failure"},
                 "b" * 64, {"released_lease": "c" * 64}, True)
        with patch.object(auto, "unsealed_px_identity", return_value=bound):
            record = auto._watchdog_binding(self.arm, SimpleNamespace(root=self.store))
        self.assertEqual(record["status"], auto.WATCHDOG_ELIGIBLE)
        self.assertEqual(record["launcher_container_id"], "b" * 64)
        with patch.object(auto, "unsealed_px_identity", return_value=None):
            self.assertIsNone(auto._watchdog_binding(
                self.arm, SimpleNamespace(root=self.store)))


if __name__ == "__main__":
    unittest.main()
