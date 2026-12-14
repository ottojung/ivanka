"""Recover a failed PX attempt from the pinned store's exact arm mount.

A launcher report, terminal seal or interrupted-retirement archive can be
missing even though the attempt is provably gone. The runner mounts the
canonical per-arm output at /results, so the container inventory itself names
every container that could still belong to the arm.
"""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from assembler_bench import px_cohort_scheduler as sched
from assembler_bench import px_parallel_supervisor as parallel
from assembler_bench import px_retention
from fail_closed_guard import resource_pool
from fail_closed_guard.resource_budget import PX, Request
from benchmarks.kernel_accounting.profile import ResourceProfile

ARM = {"tool_id": "opaque", "cohort": "physical", "alias": "PX-R001",
       "input_sha256": {"R1": "a" * 64, "R2": "b" * 64},
       "source_commit": "c" * 40, "adapter_commit": "d" * 40,
       "image_sha256": "e" * 64}
CID = "1" * 64
OTHER = "2" * 64


def request():
    return Request(parallel.request_key(ARM), PX,
                   ResourceProfile(10, 4_000_000_000, True))


class ArmStoreInventoryTests(unittest.TestCase):
    def inventory(self, entries):
        return patch.multiple(
            "benchmarks.clean_run",
            SharedStore=MagicMock(
                return_value=MagicMock(_fresh_listing=lambda: set(entries))))

    def inspect(self, items):
        return subprocess.CompletedProcess(
            ["podman", "inspect"], 0, json.dumps(items), "")

    def test_exact_output_mount_is_the_arm_identity(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            output = root / "outputs" / "opaque-PX-R001"
            items = [
                {"Id": CID, "Mounts": [{"Source": str(output),
                                       "Destination": "/results"}]},
                {"Id": OTHER, "Mounts": [{"Source": str(root / "outputs" / "opaque-PX-R002"),
                                         "Destination": "/results"}]},
            ]
            with self.inventory([CID, OTHER]), patch(
                    "assembler_bench.px_retention.subprocess.run",
                    return_value=self.inspect(items)):
                self.assertEqual(
                    px_retention.arm_store_containers(root, ARM), [CID])

    def test_empty_inventory_is_an_exact_absence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            with self.inventory([]), patch(
                    "assembler_bench.px_retention.subprocess.run") as run:
                self.assertEqual(px_retention.arm_store_containers(root, ARM), [])
                run.assert_not_called()

    def test_ambiguous_or_malformed_inspection_refuses(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            with self.inventory([CID]), patch(
                    "assembler_bench.px_retention.subprocess.run",
                    return_value=self.inspect([{"Id": OTHER, "Mounts": []}])):
                self.assertIsNone(px_retention.arm_store_containers(root, ARM))
            with self.inventory([CID]), patch(
                    "assembler_bench.px_retention.subprocess.run",
                    return_value=self.inspect(["not-a-container"])):
                self.assertIsNone(px_retention.arm_store_containers(root, ARM))
            with self.inventory([CID]), patch(
                    "assembler_bench.px_retention.subprocess.run",
                    side_effect=subprocess.SubprocessError("podman failed")):
                self.assertIsNone(px_retention.arm_store_containers(root, ARM))


class StorePreservationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        (self.root / "receipts").mkdir()
        (self.root / "state" / "parallel-claims").mkdir(parents=True)
        (self.root / ".worker-lease.jsonl").touch()
        sched.record_outcome(self.root, ARM, None, "failure",
                             failure_reason="identity_lost",
                             runner_receipt_sha256="e3b0c44298fc1c149"
                             "afbf4c8996fb92427ae41e4649b934ca495991b7852b855")
        self.prior = sched.verify_receipt(self.root, ARM)
        self.supervisor = MagicMock(root=self.root,
                                    registry=self.root / "registry.json")
        self.supervisor._stopped.return_value = False

    def prepare(self, matches, dead=True):
        sequence = (isinstance(matches, list) and matches
                    and isinstance(matches[0], list))
        with patch.object(parallel.sup, "eligibility_fingerprint",
                          return_value="pin"), \
             patch.object(parallel, "_terminal_evidence_proof",
                          side_effect=ValueError("no seal")), \
             patch.object(parallel, "_legacy_reconciled_proof",
                          side_effect=ValueError("no archive")), \
             patch("assembler_bench.px_attempt_retention._bound_report",
                   side_effect=ValueError("no report")), \
             patch.object(px_retention, "_observed_dead", return_value=dead), \
             patch.object(px_retention, "arm_store_containers",
                          **({"side_effect": matches} if sequence
                             else {"return_value": matches})), \
             patch("benchmarks.migrate_scratch_archives._active_fds",
                   return_value=None), \
             resource_pool.locked(self.root / ".global-worker.lock",
                                  shared=True):
            return parallel.prepare_parallel_retry(
                self.supervisor, ARM, self.prior, request(), "pin")

    def marker(self):
        import hashlib
        key = hashlib.sha256(parallel.request_key(ARM).encode()).hexdigest()
        return (self.root / "state" / "parallel-retry-preservation"
                / (key + ".attempt-001.json"))

    def test_store_absence_admits_the_retry(self):
        self.assertTrue(self.prepare([]))
        audit = json.loads(self.marker().read_bytes())
        self.assertIsNone(audit["container_id"])
        self.assertEqual(audit["store_arm_absence"],
                         "no-container-mounts-arm-output")
        self.supervisor._preserve_attempt.assert_called_once_with(ARM, 1)

    def test_store_match_binds_the_exact_container(self):
        self.assertTrue(self.prepare([CID]))
        self.assertEqual(json.loads(self.marker().read_bytes())["container_id"],
                         CID)

    def test_present_or_ambiguous_container_refuses(self):
        self.assertFalse(self.prepare([CID], dead=False))
        self.assertFalse(self.prepare([CID, OTHER]))
        self.assertFalse(self.prepare(None))
        self.supervisor._preserve_attempt.assert_not_called()

    def test_container_reappearing_before_the_marker_refuses(self):
        self.assertFalse(self.prepare([[], [CID]]))
        self.supervisor._preserve_attempt.assert_not_called()


if __name__ == "__main__":
    unittest.main()
