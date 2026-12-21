"""Remap dispatch recovers when canonical receipt already exists identically.

Failure mode: a service restart/crash after immutable canonical receipt publish
but before scheduler state recording left a valid identical receipt on disk.
The next dispatch attempt must accept that exact receipt (idempotent recovery)
instead of blocking the arm forever as "precreated output". A different or
invalid existing receipt must still fail closed.
"""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from assembler_bench import px_remap_dispatch, remap_pilot_cli as cli
from assembler_bench import px_cohort_scheduler as sched


def _dispatch(root):
    config = cli.ReadinessConfig(
        storage_conf=root / "storage.conf",
        lock_path=root / ".global-worker.lock",
        stop_path=root / ".remap-pilot.STOP",
        watchdog_path=root / "watchdog.json",
        guard_root=root,
    )
    probes = mock.Mock()
    probes.lock_free.return_value = True
    probes.watchdog.return_value = {"ready": True}
    probes.stop.return_value = {"armed": True, "owner": "owner-A"}
    return px_remap_dispatch.RemapDispatch(
        root, grant_path=root / "remap-grant.json", config=config,
        probes=probes, execute=lambda *a, **k: {"executed": True},
        clock=lambda: 1_700_000_000.0,
    )


class RemapDispatchReceiptRecoveryTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / sched.REMAP_RECEIPT_DIR).mkdir(parents=True)
        self.arm = {"alias": "R001", "tool_id": sched.REMAP_TOOL_ID}
        self.attempt = self.root / "attempt"
        self.attempt.mkdir()
        self.receipt = {"schema": "remap", "alias": "R001", "ok": True}
        self.blob = json.dumps(self.receipt, sort_keys=True,
                               separators=(",", ":")).encode() + b"\n"
        (self.attempt / "receipt.json").write_bytes(self.blob)

    def _publish(self):
        dispatch = _dispatch(self.root)
        with mock.patch.object(sched, "verify_remap_receipt_data",
                               return_value=self.receipt), \
             mock.patch.object(sched, "verify_remap_receipt",
                               return_value=self.receipt):
            return dispatch._publish_receipt(self.arm, self.attempt)

    def test_identical_existing_receipt_is_recovered(self):
        target = sched.remap_receipt_path(self.root, "R001")
        target.write_bytes(self.blob)
        result = self._publish()
        self.assertEqual(result, self.receipt)
        self.assertEqual(target.read_bytes(), self.blob)

    def test_different_existing_receipt_fails_closed(self):
        target = sched.remap_receipt_path(self.root, "R001")
        target.write_bytes(b'{"different":true}\n')
        with self.assertRaises(ValueError) as ctx:
            self._publish()
        self.assertIn("already exists", str(ctx.exception))
        self.assertEqual(target.read_bytes(), b'{"different":true}\n')

    def test_invalid_identical_bytes_fail_closed(self):
        target = sched.remap_receipt_path(self.root, "R001")
        target.write_bytes(self.blob)
        dispatch = _dispatch(self.root)
        with mock.patch.object(sched, "verify_remap_receipt_data",
                               return_value=None):
            with self.assertRaises(ValueError):
                dispatch._publish_receipt(self.arm, self.attempt)
        self.assertEqual(target.read_bytes(), self.blob)

    def test_missing_source_receipt_still_fails(self):
        (self.attempt / "receipt.json").unlink()
        with self.assertRaises((ValueError, OSError)):
            self._publish()


if __name__ == "__main__":
    unittest.main()
