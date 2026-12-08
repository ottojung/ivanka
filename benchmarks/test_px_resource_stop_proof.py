"""The host stop reading must not silently replace the container peak."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from assembler_bench import px_cohort_scheduler as sched, px_ram_semantics as ram
from fail_closed_guard import legacy_resource as legacy


def accounting(peak, max_events=0, oom_kill=0):
    """One kernel cgroup record in the shape the launcher persists."""
    return {"cgroup": {
        "memory.peak": str(peak),
        "memory.current": "0",
        "memory.events": ("low 0\nhigh 0\nmax %d\noom 0\noom_kill %d\n"
                          "oom_group_kill 0" % (max_events, oom_kill))}}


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
            kernel = accounting(3_999_997_952, max_events=611)
            with patch.object(legacy.lease, "events", return_value=journal):
                bound = legacy.attributed_resource_event(
                    root, "run", log, path=log, argv=argv,
                    kernel_accounting=kernel)
                self.assertEqual(bound, event)
                self.assertIsNone(legacy.attributed_resource_event(
                    root, "other", log, path=log, argv=argv,
                    kernel_accounting=kernel))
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


    def _host_event(self, root):
        argv = ["micall", "analyze", "sample", "/reads/R1.fastq.gz",
                "/reads/R2.fastq.gz", "/results", "--denovo",
                "--keep_scratch", "--all_projects"]
        event = {"schema": legacy.SCHEMA,
                 "command_sha256": next(iter(legacy.command_hashes_from_argv(argv))),
                 "action": "SIGTERM", "observed_utc": 12,
                 "rss_tree_bytes": 3_704_631_296,
                 "memory_max_bytes": legacy.LIMIT,
                 "soft_trip_bytes": legacy.TRIP}
        log = root / "events.jsonl"
        log.write_text(json.dumps(event) + "\n")
        journal = [{"lease": "run", "at_utc": 10, "state": "active"},
                   {"lease": "run", "at_utc": 13, "state": "released"}]
        return argv, event, log, journal

    def test_host_tree_event_needs_exact_cgroup_corroboration(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            argv, event, log, journal = self._host_event(root)
            with patch.object(legacy.lease, "events", return_value=journal):
                # No kernel record at all is no proof, not a default success.
                self.assertIsNone(legacy.attributed_resource_event(
                    root, "run", log, path=log, argv=argv))
                # The actual container peaked far below the guard's trip and
                # never hit its ceiling: the host-tree sum overcounted it.
                self.assertIsNone(legacy.attributed_resource_event(
                    root, "run", log, path=log, argv=argv,
                    kernel_accounting=accounting(583_446_528)))
                # A real cgroup limit hit is preserved.
                self.assertEqual(legacy.attributed_resource_event(
                    root, "run", log, path=log, argv=argv,
                    kernel_accounting=accounting(
                        3_999_997_952, max_events=611)), event)

    def test_stale_guard_journal_never_classifies(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            argv, event, log, journal = self._host_event(root)
            # An append-only journal written for this lease cannot be older
            # than the lease itself.
            os.utime(log, (0, 0))
            with patch.object(legacy.lease, "events", return_value=journal):
                self.assertIsNone(legacy.attributed_resource_event(
                    root, "run", log, path=log, argv=argv,
                    kernel_accounting=accounting(
                        3_999_997_952, max_events=611)))

    def test_case_modal_explains_stop_without_comparing_failed_peak(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node unavailable")
        views = Path(__file__).resolve().parents[1] / "site/bench/compare_views.js"
        script = """
const assert=require('node:assert/strict');
const V=require(process.argv[1]),R=require(process.argv[2]);
const arm={resource_stop_observation:{
 method:'host_micall_tree_sampled_rss_v1',rss_bytes:3935105024,
 soft_trip_bytes:3700000000,limit_bytes:4000000000},
 peak_ram_observed_mib:967.003906};
const run={cohort:'real',tools:['ivanka','savage-denovo'],samples:[
 {alias:'R003',failures:['savage-denovo'],
  score:{ivanka:10,'savage-denovo':null},
  diagnostics:{'savage-denovo':arm}},
 {alias:'R004',failures:[],diagnostics:{'savage-denovo':arm}}]};
const snapshot={metric_catalog:{peak_ram_observed_mib:{
 label:'Peak RAM',unit:'MiB',stage:'Resources',description:'Container peak',
 denominator:'Container',suggested_direction:'lower'}}};
const html=V.sampleTable(run,snapshot,'R003','ivanka','savage-denovo');
assert(html.includes('3,935,105,024 bytes'));
assert(html.includes('soft threshold 3,700,000,000 bytes; limit 4,000,000,000 bytes'));
assert(html.includes('not a comparable container peak'));
assert(!V.sampleTable(run,snapshot,'R003','ivanka',null).includes('host RSS guard'));
assert(!V.sampleTable(run,snapshot,'R004','savage-denovo',null).includes('host RSS guard'));
assert.deepEqual(R.measurements(run,snapshot,'peak_ram_observed_mib',
 'savage-denovo').map(x=>x.id),['R004']);
"""
        result = subprocess.run(
            [node, "-e", script, str(views), str(views.with_name("rankings.js"))],
            capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 0, result.stderr)
