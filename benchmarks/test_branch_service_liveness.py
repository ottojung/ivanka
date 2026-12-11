"""Unattended publisher wake-up does not bypass verification or retry backoff."""
import os
import subprocess
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import neutral_bench_publish_branch_service as service


class BranchServiceLivenessTests(unittest.TestCase):
    def test_cache_change_wakes_after_minimum_gap(self):
        with tempfile.TemporaryDirectory() as root:
            root=Path(root)
            for kind in ("archive","archive-upgrades","px"):
                (root/kind).mkdir()
            before=service.cache_revision(root)
            (root/"px"/"proof.json").write_text("{}")
            # Directory timestamps may have coarser resolution than this test.
            os.utime(root/"px",ns=(before[2][2],before[2][2]+1_000_000_000))
            self.assertNotEqual(before,service.cache_revision(root))
            with patch.object(service.time,"monotonic",side_effect=[0,0,10,20,30]), \
                    patch.object(service.time,"sleep") as sleep, patch("builtins.print"):
                service.wait_after_cycle(root,before,0)
            self.assertEqual([c.args[0] for c in sleep.call_args_list],[10,10,10])

    def test_failure_and_unconfigured_preserve_retry_interval(self):
        with patch.object(service.time,"sleep") as sleep:
            service.wait_after_cycle(Path("/unused"),("old",),1)
            service.wait_after_cycle(None,None,0)
            self.assertEqual([c.args[0] for c in sleep.call_args_list],[300,300])

    def test_unchanged_cache_keeps_regular_publication_poll(self):
        with patch.object(service.time,"monotonic",side_effect=[0,0,290,300]), \
                patch.object(service.time,"sleep") as sleep, \
                patch.object(service,"cache_revision",return_value=("old",)):
            service.wait_after_cycle(Path("/unused"),("old",),0)
        self.assertEqual([c.args[0] for c in sleep.call_args_list],[10,10])

    def test_atomic_receipt_replacement_wakes_without_metric_cache(self):
        with tempfile.TemporaryDirectory() as directory:
            index=Path(directory)/"index.json"
            index.write_text('{"entries":{}}')
            before=service.receipt_revision(index)
            replacement=index.with_suffix(".next")
            replacement.write_text('{"entries":{"arm":"receipt"}}')
            replacement.replace(index)
            self.assertNotEqual(before,service.receipt_revision(index))
            with patch.object(service.time,"monotonic",side_effect=[0,0,10,20,30]), \
                    patch.object(service.time,"sleep") as sleep, patch("builtins.print") as log:
                service.wait_after_cycle(None,None,0,receipt_index=index,receipt_before=before)
            self.assertEqual([c.args[0] for c in sleep.call_args_list],[10,10,10])
            log.assert_called_once_with("NEUTRAL_PUBLICATION_RECEIPT_WAKE",flush=True)

    def test_failed_cycle_never_wakes_early_on_receipts(self):
        with patch.object(service.time,"sleep") as sleep, \
                patch.object(service,"receipt_revision") as revision:
            service.wait_after_cycle(None,None,1,receipt_index=Path("/unused"),
                                     receipt_before=("old",))
        revision.assert_not_called()
        sleep.assert_called_once_with(300)

    def test_receipt_revision_refuses_symlink_and_missing_file(self):
        with tempfile.TemporaryDirectory() as directory:
            index=Path(directory)/"index.json"
            self.assertIsNone(service.receipt_revision(index))
            target=Path(directory)/"target"
            target.write_text("{}")
            index.symlink_to(target)
            self.assertIsNone(service.receipt_revision(index))


class BranchServiceTransportTests(unittest.TestCase):
    def test_service_default_and_explicit_transport_configuration(self):
        script = Path(service.__file__).with_name("neutral_bench_publish_service.sh")
        for setting, expected in ((None, "0"), ("0", "0"), ("1", "1")):
            with self.subTest(setting=setting):
                env = {} if setting is None else {"IVANKA_SNAPSHOT_TRANSPORT_STAGE": setting}
                # The absent owned staging root stops the shell before any
                # filesystem access or publisher invocation; xtrace observes
                # the actual service's parsed setting.
                result = subprocess.run(["sh", "-x", str(script)], env=env,
                                        capture_output=True, text=True, timeout=10)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("SNAPSHOT_TRANSPORT_STAGE=" + expected, result.stderr)
                self.assertIn("missing owned per-cycle staging directory", result.stderr)
                self.assertNotIn("Unsupported benchmark snapshot transport stage", result.stderr)

    def test_service_refuses_unsupported_transport_before_staging(self):
        script = Path(service.__file__).with_name("neutral_bench_publish_service.sh")
        for setting in ("2", "-1", "01", "v2", "1 0"):
            with self.subTest(setting=setting):
                result = subprocess.run(["sh", str(script)],
                    env={"IVANKA_SNAPSHOT_TRANSPORT_STAGE": setting},
                    capture_output=True, text=True, timeout=10)
                self.assertEqual(result.returncode, 3)
                self.assertIn("Unsupported benchmark snapshot transport stage", result.stderr)
                self.assertNotIn("missing owned per-cycle staging directory", result.stderr)
