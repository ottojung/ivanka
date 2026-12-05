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

    def test_interrupted_verified_pair_resumes(self):
        logical = codec.logical_digest(self.table)
        codec.compress_table(self.table, keep_plain=True)
        self.assertTrue(self.table.exists())
        report = self.run_archive()
        self.assertEqual(report[-1]["state"], "archived")
        self.assertFalse(self.table.exists())
        self.assertEqual(codec.logical_digest(self.table), logical)

    def test_incomplete_or_conflicting_pair_preserves_plain(self):
        original = self.table.read_bytes()
        frame = self.table.with_name(self.table.name + codec.ZST_SUFFIX)
        frame.write_bytes(b"incomplete")
        with self.assertRaisesRegex(ValueError, "incomplete compression"):
            self.run_archive()
        self.assertEqual(self.table.read_bytes(), original)
        self.assertEqual(frame.read_bytes(), b"incomplete")
        frame.unlink()
        codec.compress_table(self.table, keep_plain=True)
        self.table.write_bytes(original + b"changed")
        with self.assertRaises(codec.ConflictingVariants):
            self.run_archive()
        self.assertEqual(self.table.read_bytes(), original + b"changed")

    def test_automatic_terminal_failure_and_nonfatal_refusal(self):
        from unittest.mock import MagicMock
        arm = archive._arm_from_receipt(self.record)
        emit = MagicMock()
        with patch.object(archive, "archive_receipt", emit):
            archive.after_parallel_terminal(self.root, arm)
            emit.assert_called_once()
            self.assertEqual(emit.call_args.args, (self.root, self.receipt))
            self.assertTrue(emit.call_args.kwargs["apply"])
            emit.side_effect = codec.InvalidProof("unexpected digest")
            with self.assertLogs(level="WARNING") as logs:
                archive.after_parallel_terminal(self.root, arm)
            self.assertIn("archive deferred", logs.output[0])
            self.assertEqual(emit.call_count, 2)
        self.assertTrue(self.table.is_file())

    def test_automatic_success_and_infra_failure_not_archived(self):
        arm = archive._arm_from_receipt(self.record)
        for receipt in (None, dict(self.record, outcome="success"),
                        dict(self.record, failure_reason="disk_stop")):
            with patch.object(archive.sched, "verify_receipt", return_value=receipt), \
                 patch.object(archive, "archive_receipt") as fn:
                archive.after_parallel_terminal(self.root, arm)
                fn.assert_not_called()

    def test_sweep_dry_run_then_apply_only_verified_terminal(self):
        emitted = []
        def emit(line):
            emitted.append(json.loads(line))
        dry = archive.sweep(self.root, apply=False, dead=lambda *_: True, emit=emit)
        self.assertEqual(dry["admitted"], 1)
        self.assertTrue(self.table.exists())
        self.assertEqual(emitted[0]["state"], "planned")
        done = archive.sweep(self.root, apply=True, dead=lambda *_: True, emit=emit)
        self.assertEqual(done["admitted"], 1)
        self.assertFalse(self.table.exists())
        self.assertEqual(archive.sweep(self.root, emit=emit)["candidates"], 0)

    def test_sweep_refusal_cannot_mutate_or_block_other_candidate(self):
        # A larger advisory candidate has no valid receipt/launcher binding.
        other = dict(self.record, alias="PX-H002")
        p = self.root/"receipts/penguin-synthetic-PX-H002.json"
        p.write_text(json.dumps(other))
        directory = self.root/"outputs/penguin-PX-H002"
        directory.mkdir()
        bad = directory/self.table.name
        bad.write_bytes(self.table.read_bytes()*2)
        emitted = []
        result = archive.sweep(self.root, limit=1, apply=True, dead=lambda *_: True,
                               emit=lambda line: emitted.append(json.loads(line)))
        self.assertEqual(result["admitted"], 1)
        self.assertEqual(result["refused"], 1)
        self.assertTrue(bad.exists())
        self.assertFalse(self.table.exists())
        self.assertTrue(any(e["state"] == "refused" for e in emitted))

    def test_protected_and_symlink_refused(self):
        with self.assertRaises(ValueError):
            archive.archive_one(self.protected, recheck=lambda: None)
        target = self.arm/"unstitched_nuc_details.csv"
        target.symlink_to(self.table)
        with self.assertRaises(ValueError):
            archive.archive_one(target, recheck=lambda: None)
        self.assertTrue(self.table.exists())


class ResourceStopProofTests(unittest.TestCase):
    def test_exact_resource_stop_and_legacy_scope(self):
        import hashlib
        from assembler_bench import px_attempt_retention as proof
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            cid = "1"*64
            log = root/"run-example.log"
            log.write_bytes(b"terminal launcher log")
            digest = hashlib.sha256(log.read_bytes()).hexdigest()
            obs = dict(method="host_micall_tree_sampled_rss_v1",
                       rss_bytes=3700000000, limit_bytes=4000000000,
                       soft_trip_bytes=3700000000, event_sha256="2"*64)
            record = dict(tool_id="penguin", outcome="failure",
                          failure_reason="observed_rss_limit",
                          resource_stop_observation=obs,
                          runner_receipt_sha256=digest)
            absence = dict(pilot_container_id=cid, fresh_absence_check=True)
            report = dict(tool="penguin", mode="pilot", status="failed",
                          reason="observed_rss_limit", bound_cid=cid,
                          resource_evidence_reason="observed_rss_limit",
                          resource_stop_observation=obs, pilot_cleanup=absence,
                          guard_result=dict(cid=cid, teardown=dict(
                              cid=cid, container_removed=True, fresh_absence_check=True)))
            path = log.with_suffix(".json")
            path.write_text(json.dumps(report))
            active = dict(state="active", owner="example", cid=cid)
            release = dict(state="released", owner="example", cid=cid, proof=absence)
            leases = {"example": [("active", active), ("released", release)]}
            reports = {digest: [(path, report)]}
            with self.assertRaisesRegex(ValueError, "terminal CID"):
                proof._bound_report(root, record, reports, leases)
            self.assertEqual(proof._bound_report(root, record, reports, leases,
                                                 allow_rss_stop=True)[0], cid)
            for key in ("resource_evidence_reason", "resource_stop_observation", "guard_result"):
                bad = dict(report)
                bad.pop(key)
                with self.assertRaisesRegex(ValueError, "terminal CID"):
                    proof._bound_report(root, record, {digest: [(path, bad)]},
                                        leases, allow_rss_stop=True)
            with self.assertRaisesRegex(ValueError, "not released"):
                proof._bound_report(root, record, reports, {"example": [("active", active)]},
                                    allow_rss_stop=True)


class SupersededParallelArchiveTests(unittest.TestCase):
    def setUp(self):
        import hashlib
        from assembler_bench import px_attempt_retention as proof
        self.proof = proof
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.name = "penguin-PX-H001.attempt-001"
        self.arch = self.root / "outputs" / "attempts" / self.name
        self.scratch = self.arch / "scratch"
        self.scratch.mkdir(parents=True)
        self.key = "px:penguin-synthetic-PX-H001"
        locks = self.root / "state/parallel-arm-locks"
        locks.mkdir(parents=True)
        (self.root / "state/parallel-claims").mkdir()
        self.lock = locks / (hashlib.sha256(self.key.encode()).hexdigest() + ".lock")
        self.barrier = self.root / ".global-worker.lock"
        self.barrier.touch()
        self.a = self.scratch / "a.fastq"
        self.b = self.scratch / "b.sam"
        self.a.write_bytes(b"ACGT" * 10000)
        self.b.write_bytes(b"SAM\t123\n" * 10000)
        self.protected = self.scratch / "conseq.csv"
        self.protected.write_bytes(b"consensus")
        for p in (patch.object(proof, "_reports", return_value={}),
                  patch.object(proof, "_leases", return_value={}),
                  patch.object(proof, "_bind", return_value=(
                      {"outcome": "failure"}, "1"*64, {"source": "2"*64}))):
            p.start()
            self.addCleanup(p.stop)

    def test_parallel_archive_uses_shared_barrier_and_exact_arm_lock(self):
        from fail_closed_guard.errors import GuardExceeded
        original = codec.logical_digest(self.a, format=codec.SCRATCH_FORMAT)
        other = self.root / "state/parallel-arm-locks/other.lock"
        # Another benchmark may hold its own lock and the shared barrier.
        with resource_pool.locked(other), resource_pool.locked(self.barrier, shared=True):
            def dead(*_):
                with self.assertRaises(GuardExceeded):
                    with resource_pool.locked(self.lock, blocking=False):
                        pass
                with self.assertRaises(GuardExceeded):
                    with resource_pool.locked(self.barrier, blocking=False):
                        pass
                return True
            result = self.proof.retire_parallel(self.root, only=self.name, dead=dead, mode=self.proof.ARCHIVE_MODE)
        self.assertGreater(result["reclaimed_bytes"], 0)
        self.assertFalse(self.a.exists())
        self.assertEqual(codec.logical_digest(self.a, format=codec.SCRATCH_FORMAT), original)
        self.assertEqual(self.protected.read_bytes(), b"consensus")

    def test_default_deletes_scratch_without_new_archive(self):
        result = self.proof.retire_parallel(self.root, only=self.name,
                                            dead=lambda *_: True)
        self.assertEqual(result["mode"], self.proof.DELETE_MODE)
        self.assertGreater(result["reclaimed_bytes"], 0)
        for path in (self.a, self.b):
            self.assertFalse(path.exists())
            self.assertFalse(path.with_name(path.name+codec.ZST_SUFFIX).exists())
            self.assertFalse(path.with_name(path.name+codec.META_SUFFIX).exists())
        self.assertEqual(self.protected.read_bytes(), b"consensus")
        self.assertEqual(self.proof.retire_parallel(
            self.root, only=self.name, dead=lambda *_: True)["reclaimed_bytes"], 0)

    def test_refuses_pending_build_and_same_arm_claim(self):
        from fail_closed_guard.errors import GuardExceeded
        marker = self.root / "P1_BOUNDARY_CLAIM"
        marker.touch()
        with self.assertRaisesRegex(ValueError, "maintenance"):
            self.proof.retire_parallel(self.root, only=self.name)
        marker.unlink()
        claim = resource_pool._path(self.root, self.key)
        claim.touch()
        with self.assertRaisesRegex(ValueError, "outstanding"):
            self.proof.retire_parallel(self.root, only=self.name)
        claim.unlink()
        with resource_pool.locked(self.lock):
            with self.assertRaises(GuardExceeded):
                self.proof.retire_parallel(self.root, only=self.name)
        with resource_pool.locked(self.barrier):
            with self.assertRaises(GuardExceeded):
                self.proof.retire_parallel(self.root, only=self.name)
        self.assertTrue(self.a.is_file())
        self.assertFalse((self.arch / self.proof.SEAL).exists())

    def test_yields_between_files_and_resumes_losslessly(self):
        marker = self.root / "P1_BOUNDARY_CLAIM"
        initial = {p: codec.logical_digest(p, format=codec.SCRATCH_FORMAT)
                   for p in (self.a, self.b)}
        archive_one = self.proof._archive_one
        def archive_and_request(*args):
            gained = archive_one(*args)
            marker.touch()
            return gained
        with patch.object(self.proof, "_archive_one", side_effect=archive_and_request):
            first = self.proof.retire_parallel(self.root, only=self.name, dead=lambda *_: True, mode=self.proof.ARCHIVE_MODE)
        self.assertTrue(first["deferred"])
        self.assertGreater(first["reclaimed_bytes"], 0)
        self.assertFalse(self.a.exists())
        self.assertTrue(self.b.exists())
        marker.unlink()
        second = self.proof.retire_parallel(self.root, only=self.name, dead=lambda *_: True, mode=self.proof.ARCHIVE_MODE)
        self.assertGreater(second["reclaimed_bytes"], 0)
        for p, expected in initial.items():
            self.assertFalse(p.exists())
            self.assertEqual(codec.logical_digest(p, format=codec.SCRATCH_FORMAT), expected)
