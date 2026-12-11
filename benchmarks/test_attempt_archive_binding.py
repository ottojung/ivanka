"""Group A attempt-archive seals bind to their own attempt proof.

A preserved PX attempt under ``outputs/attempts`` is not a canonical arm
output.  Its terminal seal may only authorize retention when it names the
exact attempt receipt, that receipt belongs to the canonical retry history,
and the launcher report plus released worker lease prove the same exact CID.
An archive preserved for a retry is never retired.
"""
import hashlib
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from benchmarks import clean_run
from benchmarks import retained_artifacts as r
from benchmarks.assembler_bench import px_cohort_scheduler as sched

CID = "1" * 64
OTHER_CID = "2" * 64
LEASE_SCHEMA = "ivanka.worker-lease.v1"


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class AttemptArchiveFixture:
    """One sealed preserved attempt under a canonical PX root."""

    def __init__(self, root, *, attempt=1, current_attempt=2, marker=False,
                 seal_payload=None, receipt_digest=None, seal_cid=CID,
                 launcher=True, seal_shape="launcher", tool="skesa",
                 alias="PX-R001", current_outcome="success"):
        root = Path(root).resolve()
        self.root = root
        self.folder = (root / "outputs" / "attempts"
                       / f"{tool}-{alias}.attempt-{attempt:03d}")
        self.folder.mkdir(parents=True)
        self.tool, self.alias, self.attempt = tool, alias, attempt
        self.cohort = "physical" if alias.startswith("PX-R") else "synthetic"
        self.ident = f"{tool}-{self.cohort}-{alias}"
        self.arm = {
            "tool_id": tool, "cohort": self.cohort, "alias": alias,
            "input_sha256": {"R1": "a" * 64, "R2": "b" * 64},
            "source_commit": "c" * 64, "adapter_commit": "d" * 64,
            "image_sha256": "e" * 64}
        log = root / f"run-lease-{attempt}.log"
        log.write_text("terminal launcher log\n")
        self.runner = digest(log)
        self.report = {
            "tool": tool, "mode": "pilot", "status": "killed",
            "reason": "disk_limit", "bound_cid": CID, "log_sha256": self.runner,
            "pilot_cleanup": {"container_removed": True,
                              "fresh_absence_check": True,
                              "pilot_container_id": CID},
            "guard_result": {"cid": CID}}
        if launcher:
            (root / f"run-lease-{attempt}.json").write_text(
                json.dumps(self.report))
        owner = f"owner-{attempt}"
        rows = [
            {"schema": LEASE_SCHEMA, "lease": f"lease-{attempt}",
             "owner": owner, "state": "active", "mode": "pilot", "cid": CID,
             "at_utc": 1},
            {"schema": LEASE_SCHEMA, "lease": f"lease-{attempt}",
             "owner": owner, "state": "released", "cid": CID,
             "proof": {"pilot_container_id": CID,
                       "fresh_absence_check": True},
             "at_utc": 2},
        ]
        (root / ".worker-lease.jsonl").write_text(
            "".join(json.dumps(row) + "\n" for row in rows))
        receipts = root / "receipts" / "attempts"
        receipts.mkdir(parents=True)
        for number in sorted(set(
                range(1, max(attempt, current_attempt - 1) + 1)) | {attempt}):
            self._attempt_receipt(receipts, number)
        self.receipt_path = (receipts
                             / f"{self.ident}.attempt-{attempt:03d}.json")
        self.receipt = json.loads(self.receipt_path.read_text())
        current = {**self.arm, "schema": sched.RECEIPT_SCHEMA,
                   "attempt": current_attempt, "outcome": current_outcome,
                   "terminal": True, "qualifying": False,
                   "output_sha256": ("f" * 64
                                     if current_outcome == "success" else None),
                   "failure_reason": (None if current_outcome == "success"
                                      else "disk_stop"),
                   "runner_receipt_sha256": "9" * 64}
        current_path = root / "receipts" / (self.ident + ".json")
        current_path.write_text(json.dumps(current, sort_keys=True))
        (root / "receipts" / "index.json").write_text(json.dumps({
            "schema": sched.INDEX_SCHEMA,
            "entries": {self.ident: digest(current_path)}}))
        (self.folder / "g2p_aligned.csv").write_text("read-level mapping\n")
        (self.folder / "conseq.csv").write_text("ACGT\n")
        source = {}
        if seal_shape == "launcher":
            source = {"receipt": receipt_digest or digest(self.receipt_path),
                      "launcher_log": self.runner,
                      "launcher_container_id": seal_cid}
        else:
            source = {"attempt_receipt": receipt_digest or digest(self.receipt_path),
                      "runner_receipt": self.runner,
                      "image": self.arm["image_sha256"],
                      "input_R1": self.arm["input_sha256"]["R1"],
                      "input_R2": self.arm["input_sha256"]["R2"],
                      "source_commit": self.arm["source_commit"]}
        payload = (seal_payload if seal_payload is not None
                   else {"failure": self.receipt})
        r.seal_terminal_evidence(self.folder, payload, source)
        self.source = source
        (root / "state" / "parallel-arm-locks").mkdir(parents=True)
        (root / ".global-worker.lock").touch()
        if marker:
            markers = root / "state" / "parallel-retry-preservation"
            markers.mkdir(parents=True)
            (markers / (hashlib.sha256(
                ("px:" + self.ident).encode()).hexdigest()
                + f".attempt-{attempt:03d}.json")).write_text("{}")

    def _attempt_receipt(self, receipts, number):
        path = receipts / f"{self.ident}.attempt-{number:03d}.json"
        if path.exists():
            return
        path.write_text(json.dumps({
            **self.arm, "schema": sched.RECEIPT_SCHEMA, "attempt": number,
            "outcome": "failure", "failure_reason": "disk_stop",
            "terminal": True, "qualifying": False, "output_sha256": None,
            "peak_rss_bytes": None, "seconds": None,
            "runner_receipt_sha256": self.runner}, sort_keys=True))


class AttemptArchiveBindingTests(unittest.TestCase):
    def test_launcher_shaped_seal_binds_its_attempt_receipt_and_cid(self):
        with TemporaryDirectory() as td:
            root = Path(td).resolve()
            fixture = AttemptArchiveFixture(root)
            evidence, source, cid, key = clean_run.sealed_binding(
                fixture.folder, clean_run.SharedStore(root))
            self.assertEqual(cid, CID)
            self.assertEqual(key, "px:" + fixture.ident)
            self.assertEqual(source, fixture.source)
            self.assertEqual(evidence["failure"], fixture.receipt)

    def test_attempt_shaped_seal_binds_its_attempt_receipt(self):
        with TemporaryDirectory() as td:
            root = Path(td).resolve()
            fixture = AttemptArchiveFixture(root, seal_shape="attempt")
            _, source, cid, key = clean_run.sealed_binding(
                fixture.folder, clean_run.SharedStore(root))
            self.assertEqual(cid, CID)
            self.assertEqual(key, "px:" + fixture.ident)
            self.assertEqual(source, fixture.source)

    def test_retry_preserved_archive_is_refused(self):
        with TemporaryDirectory() as td:
            root = Path(td).resolve()
            fixture = AttemptArchiveFixture(root, marker=True)
            with self.assertRaisesRegex(ValueError, "preserved for retry"):
                clean_run.sealed_binding(
                    fixture.folder, clean_run.SharedStore(root))

    def test_final_attempt_archive_is_refused_while_still_current(self):
        with TemporaryDirectory() as td:
            root = Path(td).resolve()
            fixture = AttemptArchiveFixture(root, attempt=2, current_attempt=2,
                                            current_outcome="failure")
            with self.assertRaisesRegex(ValueError, "not superseded"):
                clean_run.sealed_binding(
                    fixture.folder, clean_run.SharedStore(root))

    def test_seal_must_name_the_exact_attempt_receipt(self):
        with TemporaryDirectory() as td:
            root = Path(td).resolve()
            fixture = AttemptArchiveFixture(root, receipt_digest="0" * 64)
            with self.assertRaisesRegex(ValueError,
                                        "differs from its attempt receipt"):
                clean_run.sealed_binding(
                    fixture.folder, clean_run.SharedStore(root))

    def test_seal_payload_must_be_that_attempt_receipt(self):
        with TemporaryDirectory() as td:
            root = Path(td).resolve()
            fixture = AttemptArchiveFixture(
                root, seal_payload={"failure": {"attempt": 1}})
            with self.assertRaisesRegex(ValueError, "payload differs"):
                clean_run.sealed_binding(
                    fixture.folder, clean_run.SharedStore(root))

    def test_missing_launcher_report_is_refused(self):
        with TemporaryDirectory() as td:
            root = Path(td).resolve()
            fixture = AttemptArchiveFixture(root, launcher=False)
            with self.assertRaisesRegex(ValueError,
                                        "ambiguous or missing launcher"):
                clean_run.sealed_binding(
                    fixture.folder, clean_run.SharedStore(root))

    def test_seal_cid_must_match_the_launcher_proof(self):
        with TemporaryDirectory() as td:
            root = Path(td).resolve()
            fixture = AttemptArchiveFixture(root, seal_cid=OTHER_CID)
            with self.assertRaisesRegex(ValueError, "CID differs"):
                clean_run.sealed_binding(
                    fixture.folder, clean_run.SharedStore(root))

    def test_unbounded_attempt_name_is_refused(self):
        with TemporaryDirectory() as td:
            root = Path(td).resolve()
            fixture = AttemptArchiveFixture(root, attempt=0)
            with self.assertRaisesRegex(ValueError, "bounded attempt"):
                clean_run.sealed_binding(
                    fixture.folder, clean_run.SharedStore(root))

    def test_dry_run_plans_without_deleting(self):
        with TemporaryDirectory() as td:
            root = Path(td).resolve()
            fixture = AttemptArchiveFixture(root)
            with mock.patch.object(clean_run.SharedStore, "dead",
                                   return_value=True):
                result = clean_run.clean_sealed(
                    fixture.folder, clean_run.SharedStore(root), False)
            self.assertEqual(result["status"], "planned")
            self.assertGreater(result["planned_bytes"], 0)
            self.assertTrue((fixture.folder / "g2p_aligned.csv").exists())

    def test_apply_holds_the_attempt_arm_lock_and_retires_disposables(self):
        with TemporaryDirectory() as td:
            root = Path(td).resolve()
            fixture = AttemptArchiveFixture(root)
            store = clean_run.SharedStore(root)
            with mock.patch.object(clean_run.SharedStore, "dead",
                                   return_value=True), \
                 mock.patch.object(clean_run, "_active_fds",
                                   return_value=None), \
                 mock.patch.object(clean_run, "arm_lock",
                                   wraps=clean_run.arm_lock) as lock:
                result = clean_run.clean_sealed(fixture.folder, store, True)
            self.assertEqual(result["status"], "cleaned")
            self.assertTrue(result["policy_verified"])
            self.assertEqual(lock.call_args.args,
                             (root, "px:" + fixture.ident))
            self.assertFalse((fixture.folder / "g2p_aligned.csv").exists())
            self.assertTrue((fixture.folder / "conseq.csv").exists())
            self.assertTrue(
                (fixture.folder / "terminal_evidence.json").exists())


if __name__ == "__main__":
    unittest.main()
