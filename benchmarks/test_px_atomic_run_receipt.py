"""The launcher's terminal receipt must be published atomically."""
from contextlib import ExitStack, contextmanager
import errno
import hashlib
import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from benchmarks.assembler_bench.exploratory_runtime import launch


CID = "a" * 64


@contextmanager
def completed_pilot(root):
    argv = ["podman", "run", "--name", "pilot", "image"]
    cleanup = {"pilot_container_id": CID, "fresh_absence_check": True}
    observation = {"cid": CID, "teardown": cleanup, "peak_rss": 1024}
    with ExitStack() as stack:
        stack.enter_context(patch.dict(os.environ, {"WATCHDOG_ARMED": "0"}))
        stack.enter_context(patch.object(launch, "prepare", return_value=(
            root, {"image_store": str(root / "images")}, {}, {})))
        stack.enter_context(patch.object(launch.lease, "require_clear"))
        stack.enter_context(patch.object(launch, "bind_pilot", return_value=(
            argv, root / "pilot.cid")))
        stack.enter_context(patch.object(launch.job_temp, "job_temp_dir",
                                         return_value=root / "tmp"))
        stack.enter_context(patch.object(launch.heartbeat, "Emitter"))
        stack.enter_context(patch.object(launch.lease, "acquire"))
        released = stack.enter_context(patch.object(launch.lease, "release"))
        stack.enter_context(patch.object(launch, "measured_spawn",
                                         return_value=SimpleNamespace(returncode=0)))
        stack.enter_context(patch.object(launch, "watch", return_value=observation))
        stack.enter_context(patch.object(launch, "attest", return_value={"peak_rss_bytes": 1024}))
        stack.enter_context(patch.object(launch, "group", return_value=0))
        stack.enter_context(patch.object(launch, "prove_pilot_absent", return_value=cleanup))
        stack.enter_context(patch.object(launch, "finish_spawn", return_value=None))
        stack.enter_context(patch.object(launch.job_temp, "clean_job_temp",
                                         return_value={"removed": True}))
        stack.enter_context(patch.object(launch.watchdog_contract,
                                         "downgrade_on_watchdog_teardown",
                                         side_effect=lambda root, ident, state: state))
        stack.enter_context(patch.object(launch.legacy_resource,
                                         "attributed_resource_event", return_value=None))
        stack.enter_context(patch.object(launch.time, "time_ns", return_value=123))
        yield lambda: launch.operate(None, None, "test", "pilot", argv, 0), released


class AtomicPXReceiptTests(unittest.TestCase):
    def test_success_preserves_contents_and_log_digest(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with completed_pilot(root) as (run, released):
                state = run()
                released.assert_called_once()
            receipt = root / "run-test-123.json"
            self.assertEqual(json.loads(receipt.read_bytes()), state)
            self.assertEqual(state["status"], "finished")
            self.assertEqual(state["log_sha256"],
                             hashlib.sha256((root / "run-test-123.log").read_bytes()).hexdigest())
            self.assertFalse(list(root.glob("*.pending")))

    def test_failed_publication_leaves_no_partial_receipt(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with completed_pilot(root) as (run, released), \
                    patch.object(launch.resource_pool.os, "link",
                                 side_effect=OSError(errno.ENOSPC, "full")):
                with self.assertRaises(OSError) as error:
                    run()
                self.assertEqual(error.exception.errno, errno.ENOSPC)
                released.assert_called_once()
            self.assertFalse(list(root.glob("run-*.json")))
            self.assertFalse(list(root.glob("*.pending")))
            self.assertTrue((root / "run-test-123.log").is_file())

    def test_existing_receipt_cannot_be_replaced(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            receipt = root / "run-test-123.json"
            receipt.write_bytes(b'{"prior":true}\n')
            with completed_pilot(root) as (run, released):
                with self.assertRaises(FileExistsError):
                    run()
                released.assert_called_once()
            self.assertEqual(receipt.read_bytes(), b'{"prior":true}\n')
            self.assertFalse(list(root.glob("*.pending")))
