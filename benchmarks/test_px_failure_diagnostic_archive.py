"""Failure-table maintenance preserves exact logical bytes and terminal proof."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks import compressed_tables as codec
from benchmarks.retained_artifacts import seal_terminal_evidence
from fail_closed_guard import resource_pool
from assembler_bench import px_failure_diagnostic_archive as archive


class FailureDiagnosticArchiveTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.record = dict(tool_id="penguin", cohort="synthetic", alias="PX-H001",
                           source_commit="a"*40, adapter_commit="b"*40,
                           image_sha256="c"*64, input_sha256={"R1": "d"*64, "R2": "e"*64},
                           outcome="failure", failure_reason="wall_limit",
                           runner_receipt_sha256="f"*64)
        self.receipt = self.root/"receipts/penguin-synthetic-PX-H001.json"
        self.receipt.parent.mkdir()
        self.receipt.write_text(json.dumps(self.record))
        self.arm = self.root/"outputs/penguin-PX-H001"
        self.arm.mkdir(parents=True)
        self.cid = "1"*64
        source = dict(receipt=archive.digest(self.receipt),
                      launcher_log="f"*64, launcher_container_id=self.cid)
        seal_terminal_evidence(self.arm, {"failure": self.record,
                               "launcher_container_id": self.cid}, source)
        self.table = self.arm/"unstitched_genome_coverage.csv"
        self.table.write_bytes(b"position,depth\n" + b"1,12345\n"*200000)
        self.protected = self.arm/"unstitched_conseq_all.csv"
        self.protected.write_bytes(b"protected")
        self.lockdir = self.root/"state/parallel-arm-locks"
        self.lockdir.mkdir(parents=True)
        (self.root/"state/parallel-claims").mkdir()
        self.patches = [
            patch.object(archive.sched, "verify_receipt", return_value=self.record),
            patch.object(archive.proof, "_bound_report", return_value=(
                self.cid, {"released_lease": "2"*64, "launcher_report": "3"*64,
                           "launcher_log": "f"*64})),
            patch.object(archive.proof, "_reports", return_value={}),
            patch.object(archive.proof, "_leases", return_value={}),
        ]
        for p in self.patches:
            p.start()
            self.addCleanup(p.stop)

    def run_archive(self, *, apply=True, dead=lambda *_: True):
        emitted = []
        archive.run(self.root, [self.receipt.name], apply=apply,
                    emit=lambda line: emitted.append(json.loads(line)), dead=dead)
        return emitted

    def test_dry_run_then_shrink_exact_logical_bytes(self):
        logical = codec.logical_digest(self.table)
        seal = self.arm/"terminal_evidence.json"
        before = [p.read_bytes() for p in (self.receipt, seal, self.protected)]
        dry = self.run_archive(apply=False)
        self.assertEqual(len(dry), 1)
        self.assertEqual(dry[0]["state"], "planned")
        self.assertTrue(self.table.is_file())
        report = self.run_archive()
        self.assertEqual(report[-1]["state"], "archived")
        self.assertGreater(report[-1]["bytes_saved"], 0)
        self.assertFalse(self.table.exists())
        self.assertEqual(codec.logical_digest(self.table), logical)
        self.assertEqual(before, [p.read_bytes() for p in (self.receipt, seal, self.protected)])
        self.assertEqual(self.run_archive(), [])

    def test_live_cid_refuses(self):
        with self.assertRaisesRegex(ValueError, "dead-container"):
            self.run_archive(dead=lambda *_: False)
        self.assertTrue(self.table.exists())

    def test_changed_receipt_and_infrastructure_refuse(self):
        self.receipt.write_text(json.dumps(dict(self.record, failure_reason="disk_stop")))
        with self.assertRaises(ValueError):
            self.run_archive()
        self.assertTrue(self.table.exists())

    def test_claim_and_arm_lock_refuse(self):
        key = "px:" + self.receipt.stem
        claim = resource_pool._path(self.root, key)
        claim.write_text("{}")
        with self.assertRaisesRegex(ValueError, "outstanding resource claim"):
            self.run_archive()
        claim.unlink()
        import hashlib
        lock = self.lockdir/(hashlib.sha256(key.encode()).hexdigest()+".lock")
        with resource_pool.locked(lock):
            from fail_closed_guard.errors import GuardExceeded
            with self.assertRaises(GuardExceeded):
                self.run_archive()
        self.assertTrue(self.table.exists())

    def test_proof_change_preserves_plain_original(self):
        original = self.table.read_bytes()
        def refuse():
            raise ValueError("proof changed")
        with self.assertRaisesRegex(ValueError, "proof changed"):
            archive.archive_one(self.table, recheck=refuse)
        self.assertEqual(self.table.read_bytes(), original)
        self.assertEqual(codec.logical_digest(self.table)[1], len(original))

    def test_protected_and_symlink_refused(self):
        with self.assertRaises(ValueError):
            archive.archive_one(self.protected, recheck=lambda: None)
        target = self.arm/"unstitched_nuc_details.csv"
        target.symlink_to(self.table)
        with self.assertRaises(ValueError):
            archive.archive_one(target, recheck=lambda: None)
        self.assertTrue(self.table.exists())
