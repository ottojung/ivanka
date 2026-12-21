import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from benchmarks import clean_run
from benchmarks.assembler_bench import px_closed_failure_gc as gc
from benchmarks.assembler_bench import px_cohort_scheduler as sched
from benchmarks.test_px_watchdog_terminal_retire import watchdog_root


class ClosedFailureTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        (self.root/"state/parallel-arm-locks").mkdir(parents=True)
        self.arm = {"tool_id": "skesa", "cohort": "physical", "alias": "PX-R001",
                    "source_commit": "a"*40, "adapter_commit": "b"*40,
                    "image_sha256": "c"*64,
                    "input_sha256": {"R1": "d"*64, "R2": "e"*64}}
        self.prior, reports, leases = watchdog_root(self.root)
        self.cid = "1"*64
        report_path, report = reports[self.prior["runner_receipt_sha256"]][0]
        report.pop("pilot_cleanup")
        report["pilot_cleanup_error"] = "store unavailable"
        report["guard_result"].pop("teardown")
        report_path.write_text(json.dumps(report))
        leases["example"][-1] = ("reconciled", {
            "state": "reconciled", "owner": "example", "cid": self.cid})
        self.receipt = sched.record_outcome(self.root, self.arm, None, "failure",
            failure_reason="watchdog_evidence_unreadable",
            runner_receipt_sha256=self.prior["runner_receipt_sha256"])
        self.folder = self.root/"outputs/attempts/skesa-PX-R001.attempt-001"
        self.scratch = self.folder/"scratch"
        self.native = self.scratch/"assembly_abcd/ray-out"
        self.native.mkdir(parents=True)
        (self.native/"graph").write_bytes(b"garbage")
        self.store = clean_run.SharedStore(self.root)
        self.store.reports, self.store.lease_rows = reports, leases
        self.store.lease_active = lambda cid: False
        self.store.dead = lambda cid: cid == self.cid
        self.store.fresh_absent = lambda cid: cid == self.cid

    def test_direct_discovery_and_exact_closed_failure(self):
        self.assertEqual(list(clean_run.discover(self.folder,self.root)), [self.folder])
        before = sched.receipt_path(self.root,self.arm).read_bytes()
        with patch("benchmarks.migrate_scratch_archives._active_fds", return_value=None):
            result = clean_run.clean_one(self.folder,self.store,False)
            self.assertEqual(result["status"],"planned")
            self.assertTrue(self.native.exists())
            result = clean_run.clean_one(self.folder,self.store,True)
        self.assertEqual(result["status"],"cleaned")
        self.assertFalse(self.scratch.exists())
        self.assertTrue(self.folder.is_dir())
        self.assertEqual(sched.receipt_path(self.root,self.arm).read_bytes(),before)

    def test_live_or_unproven_container_refused(self):
        self.store.fresh_absent = lambda cid: False
        with self.assertRaises(ValueError):
            gc.closed_failure(self.folder,self.store,apply=True)
        self.assertTrue(self.native.exists())

    def test_ambiguous_recreated_output_refused(self):
        canonical = self.root/"outputs/skesa-PX-R001"
        canonical.mkdir()
        (canonical/"payload").write_text("unknown attempt")
        with self.assertRaisesRegex(ValueError,"ambiguous output"):
            gc.closed_failure(self.folder,self.store,apply=True)
        self.assertTrue(self.native.exists())

    def test_scratch_symlink_is_unlinked_without_following_its_target(self):
        outside = self.root/"outside-evidence"
        outside.write_text("shared evidence")
        link = self.scratch/"assembly_abcd"/"latest"
        link.symlink_to(outside)
        expected = (self.native/"graph").stat().st_blocks*512
        with patch("benchmarks.migrate_scratch_archives._active_fds", return_value=None):
            plan = gc.closed_failure(self.folder,self.store,apply=False)
            self.assertEqual((plan["planned_files"],plan["planned_bytes"]),
                             (1,expected))
            result = gc.closed_failure(self.folder,self.store,apply=True)
        self.assertEqual(result["status"],"cleaned")
        self.assertFalse(self.scratch.exists())
        self.assertEqual(outside.read_text(),"shared evidence")

    def test_success_output_not_deleted(self):
        final=self.root/"outputs/skesa-PX-R001/conseq.csv"
        final.parent.mkdir()
        final.write_text("ACGT")
        sched.record_outcome(self.root,self.arm,final,"success",seconds=1,
                             runner_receipt_sha256="f"*64)
        # A successful canonical receipt never authorizes failed-output GC.
        (final.parent/"scratch").mkdir()
        with self.assertRaisesRegex(ValueError,"not a failed execution"):
            gc.closed_failure(final.parent,self.store,apply=True)
        self.assertTrue(final.exists())


if __name__ == "__main__":
    unittest.main()
