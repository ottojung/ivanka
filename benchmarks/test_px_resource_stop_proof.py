"""The host stop reading must not silently replace the container peak."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from assembler_bench import px_cohort_scheduler as sched, px_ram_semantics as ram
from fail_closed_guard import legacy_resource as legacy


class ResourceStopTests(unittest.TestCase):
    def test_bound_observation_survives_receipt_without_changing_peak(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            argv = ["micall", "analyze", "sample", "/reads/R1.fastq.gz",
                    "/reads/R2.fastq.gz", "/results", "--denovo",
                    "--keep_scratch", "--all_projects"]
            digest = next(iter(legacy.command_hashes_from_argv(argv)))
            event = {"schema": legacy.SCHEMA, "command_sha256": digest,
                     "action": "SIGTERM", "observed_utc": 12,
                     "rss_tree_bytes": 4_076_683_264,
                     "memory_max_bytes": legacy.LIMIT,
                     "soft_trip_bytes": legacy.TRIP}
            log = root / "events.jsonl"
            log.write_text(json.dumps(event) + "\n")
            journal = [{"lease": "run", "at_utc": 10, "state": "active"},
                       {"lease": "run", "at_utc": 13, "state": "released"}]
            with patch.object(legacy.lease, "events", return_value=journal):
                bound = legacy.attributed_resource_event(
                    root, "run", log, path=log, argv=argv)
                self.assertEqual(bound, event)
                self.assertIsNone(legacy.attributed_resource_event(
                    root, "other", log, path=log, argv=argv))
            proof = legacy.resource_stop_proof(bound)
            self.assertEqual(proof["rss_bytes"], event["rss_tree_bytes"])
            arm = {"tool_id": "savage-denovo", "cohort": "physical",
                   "alias": "PX-R001", "source_commit": "a" * 40,
                   "adapter_commit": "b" * 40, "image_sha256": "c" * 64,
                   "input_sha256": "d" * 64}
            attestation = {ram.METHOD_KEY: ram.COMPARABLE_METHOD,
                           ram.VERSION_KEY: ram.COMPARABLE_METHOD_VERSION,
                           ram.SCOPE_KEY: ram.COMPARABLE_SCOPE,
                           "resource_stop_observation": proof}
            receipt = sched.record_outcome(
                root, arm, None, "failure", peak_rss=2_286_030_848,
                failure_reason="observed_rss_limit",
                runner_attestation=attestation)
            self.assertEqual(sched.verify_receipt(root, arm), receipt)
            path, _ = sched.write_resource(root, arm, receipt)
            record = json.loads(path.read_bytes())
            self.assertEqual(record["resource_stop_observation"], proof)
            self.assertEqual(record["peak_rss_bytes"], 2_286_030_848)
            self.assertEqual(record["peak_ram_observed_mib"], 2180.128906)
            with self.assertRaisesRegex(ValueError, "invalid resource-stop"):
                ram.stop_observation(dict(receipt, failure_reason="error"))
