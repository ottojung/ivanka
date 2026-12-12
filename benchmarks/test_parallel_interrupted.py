"""Explicit recovery of interrupted legacy PX claims, preserving the failure."""
import json
import os
import signal
import tempfile
import time
import unittest
from dataclasses import asdict
from pathlib import Path
from unittest.mock import patch

from assembler_bench import px_cohort_scheduler as sched
from fail_closed_guard import heartbeat, lease, resource_pool
from fail_closed_guard import parallel_interrupted as recovery
from fail_closed_guard.errors import GuardExceeded
from fail_closed_guard.resource_budget import GIB, Budget, Request

from benchmarks.kernel_accounting.profile import ResourceProfile

IDENT = "unicycler-123456789"
ARM = "unicycler-physical-PX-R129"
GRAPHROOT = "/fixture/store"


class InterruptedClaimTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        conf = self.root / "storage.conf"
        conf.write_text('[storage]\ngraphroot = "/fixture/store"\n')
        resource_pool.initialize(self.root, Budget(30, 30*GIB, 5*GIB, 2, 10, 4*GIB))
        _, self.budget = resource_pool.read_budget(self.root)
        owner = {"pid": 101, "fingerprint": [200, 300], "cmdline_sha": "c"*64}
        request = Request("px:" + ARM, 3, ResourceProfile(10, 4*GIB, True))
        self.claim = resource_pool._path(self.root, request.key)
        resource_pool._create(self.claim, {
            "schema": resource_pool.SCHEMA, "budget_sha256": self.budget,
            "request": asdict(request), "token": "a"*32, "lease_id": IDENT,
            "lease_owner": IDENT, "controller": owner})
        self.cidfile = self.root / ("pilot-" + IDENT + ".cid")
        lease.acquire(self.root, IDENT, "pilot", cidfile=self.cidfile)
        heartbeat.path(self.root, IDENT).write_text(json.dumps(dict(
            schema=heartbeat.SCHEMA, lease=IDENT, cid=None, at_utc=time.time()-60,
            at_monotonic=900, **owner)))
        self.receipt = self.root / "receipts" / (ARM + ".json")
        self.receipt.parent.mkdir()
        self.receipt.write_text(json.dumps({
            "schema": sched.RECEIPT_SCHEMA, "terminal": True, "qualifying": False,
            "tool_id": "unicycler", "cohort": "physical", "alias": "PX-R129",
            "input_sha256": {"R1": "1"*64, "R2": "2"*64},
            "source_commit": "3"*40, "adapter_commit": "4"*40, "image_sha256": "5"*64,
            "attempt": 1, "outcome": "failure", "failure_reason": "binding_unavailable",
            "output_sha256": None, "peak_rss_bytes": None, "seconds": None}))
        self.receipt_sha = recovery.digest(self.receipt)
        sched._write_index(self.root, {ARM: self.receipt_sha})
        self.kw = {"ident": IDENT, "claim_sha": recovery.digest(self.claim),
                       "storage_sha": recovery.digest(conf), "graphroot": GRAPHROOT,
                       "receipt_sha": self.receipt_sha, "snapshot": dict,
                       "probe": lambda pid: True, "namespace": lambda env, root: root,
                       "list_containers": lambda env: [], "references": lambda needles: [],
                       "groups_empty": lambda: True}
        self.before = lease.path(self.root).read_bytes()
        self.original_claim = self.claim.read_bytes()

    def run_recovery(self, **kw):
        return recovery.retire(self.root, **(self.kw | kw))

    def refuse(self, **kw):
        with self.assertRaises((GuardExceeded, ValueError)):
            self.run_recovery(apply=True, **kw)
        self.assertTrue(self.claim.exists())
        self.assertEqual(lease.path(self.root).read_bytes(), self.before)

    def test_inspect_is_read_only(self):
        result = self.run_recovery()
        self.assertEqual(result["receipt"]["failure_reason"], "binding_unavailable")
        self.assertEqual(result["proof"]["historical_spawn"], "unknown")
        self.assertTrue(self.claim.is_file())
        self.assertEqual(lease.path(self.root).read_bytes(), self.before)
        self.assertFalse((self.root / "state/parallel-interrupted-retirement").exists())

    def test_retire_preserves_evidence(self):
        result = self.run_recovery(apply=True)
        archive = Path(result["archive"])
        self.assertEqual((archive / self.claim.name).read_bytes(), self.original_claim)
        self.assertFalse(self.claim.exists())
        self.assertTrue(lease.path(self.root).read_bytes().startswith(self.before))
        self.assertEqual(result["closed"]["reason"], recovery.REASON)
        self.assertEqual(result["closed"]["proof"]["historical_spawn"], "unknown")
        self.assertEqual(recovery.digest(self.receipt), self.receipt_sha)
        self.assertEqual(resource_pool.active_claims(self.root, self.budget,
                                                    snapshot=dict), [])

    def test_retry_after_append(self):
        with patch.object(recovery.os, "rename", side_effect=OSError("interruption")), \
                self.assertRaises(OSError):
            self.run_recovery(apply=True)
        self.assertTrue(self.claim.exists())
        closed_bytes = lease.path(self.root).read_bytes()
        self.run_recovery(apply=True)
        self.assertEqual(lease.path(self.root).read_bytes(), closed_bytes)
        self.assertFalse(self.claim.exists())

    def test_live_controller(self):
        self.refuse(snapshot=lambda: {101: {"starttime": 200, "pid_ns": 300}})

    def test_nonempty_store(self):
        self.refuse(list_containers=lambda env: ["6"*64])

    def test_live_accounting_group(self):
        self.refuse(groups_empty=lambda: False)

    def test_process_reference(self):
        self.refuse(references=lambda needles: [102])

    def test_cidfile_present(self):
        self.cidfile.write_text("6"*64)
        self.refuse()

    def test_claim_drift(self):
        self.refuse(claim_sha="7"*64)

    def test_wrong_receipt_digest(self):
        self.refuse(receipt_sha="7"*64)

    def test_missing_receipt_index(self):
        sched.index_path(self.root).unlink()
        self.refuse()

    def test_owner_stop(self):
        (self.root / "STOP.123").write_text(IDENT)
        self.refuse()

    def test_owner_stop_directory_refuses(self):
        (self.root / "STOP.123").mkdir()
        self.refuse()

    def test_owner_stop_dangling_symlink_refuses(self):
        (self.root / "STOP.123").symlink_to(self.root / "absent")
        self.refuse()

    def test_owner_stop_oversized_refuses(self):
        # A sentinel is an owner token, never an ordinary data file. An
        # oversized one cannot be classified by a bounded read, so it is
        # refused instead of ignored.
        (self.root / "STOP.123").write_text("x" * 5000)
        self.refuse()

    def test_owner_stop_fifo_never_blocks(self):
        # A FIFO STOP must be refused by its shape, never opened for a
        # blocking read while this transaction holds the exclusive worker
        # lock. The alarm turns a block into a deterministic test failure.
        os.mkfifo(self.root / "STOP.123")

        def timeout(_signum, _frame):
            raise AssertionError("recovery blocked on a FIFO STOP sentinel")

        previous = signal.signal(signal.SIGALRM, timeout)
        signal.alarm(10)
        try:
            self.refuse()
        finally:
            signal.alarm(0)
            signal.signal(signal.SIGALRM, previous)

    def test_other_active_lease(self):
        lease.acquire(self.root, "other", "build")
        self.before = lease.path(self.root).read_bytes()
        self.refuse()

    def test_bound_lease(self):
        lease.bind_cid(self.root, IDENT, "7"*64, pid=102, fingerprint=[201, 301])
        self.before = lease.path(self.root).read_bytes()
        self.refuse()

    def test_boundary_is_exclusive(self):
        with resource_pool.locked(self.root / ".global-worker.lock", shared=True):
            self.refuse()

    def test_receipt_predates_lease(self):
        self.refuse(terminal_receipt=lambda *args: {"mtime": 1})


if __name__ == "__main__":
    unittest.main()
