"""Operational progress signals are not qualification or worker controls."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

PATH = Path(__file__).resolve().parents[1] / "scripts/benchmark_liveness_observer.py"
SPEC = importlib.util.spec_from_file_location("observer", PATH)
observer = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(observer)


class ObserverTests(unittest.TestCase):
    def test_progress_and_stalls(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            index, publisher, worker = (root / name for name in ("index", "pub", "worker"))
            index.write_text(json.dumps({"entries": {"a": "digest"}}))
            publisher.write_text("VERIFIED_BENCHMARK_DATA_BRANCH " + "a" * 40
                                 + "\nNEUTRAL_DATA_BRANCH_VERIFIED 2026-12-04T00:00:00Z\n")
            worker.write_text('READ_METRICS_QUEUE_PROGRESS {"queued": 2, "pending_compute": 1, "cached_awaiting_publication": 1}\n')
            first = observer.collect(index, publisher, worker, {}, 0)
            self.assertEqual(first["warnings"], [])
            later = observer.collect(index, publisher, worker, first, 3601)
            self.assertEqual(set(later["warnings"]), {
                "px_no_observed_progress", "publication_no_observed_progress",
                "metrics_no_observed_progress"})
            index.write_text(json.dumps({"entries": {"a": "digest", "b": "other"}}))
            worker.write_text('READ_METRICS_QUEUE_PROGRESS {"queued": 2, "pending_compute": 0, "cached_awaiting_publication": 2}\n')
            final = observer.collect(index, publisher, worker, later, 3602)
            self.assertEqual(final["warnings"], ["publication_no_observed_progress"])
            self.assertEqual(final["px"]["observed_index_entries"], 2)
            self.assertFalse(final["qualification_claim"])
            self.assertTrue(final["backlog_attention_needed"])

    def test_backlog_attention_is_fail_visible(self):
        attention = observer.backlog_attention_needed
        self.assertTrue(attention({"queued": 11}))
        self.assertTrue(attention({"queued": 0, "cached_awaiting_publication": 2}))
        self.assertTrue(attention({}, ["worker_log: OSError"]))
        self.assertTrue(attention({}, ["worker_log: JSONDecodeError"]))
        self.assertTrue(attention({"queued": "11"}))
        self.assertTrue(attention({"queued": True}))
        self.assertTrue(attention(None))
        self.assertTrue(attention(["unexpected"]))
        self.assertFalse(attention({"queued": 0, "pending_compute": 0,
                                    "cached_awaiting_publication": 0}))
        self.assertFalse(attention({}))

    def test_malformed_worker_log_needs_attention(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            index, publisher, worker = (root / name for name in ("index", "pub", "worker"))
            index.write_text('{"entries": {}}')
            publisher.write_text("VERIFIED_BENCHMARK_DATA_BRANCH " + "a" * 40
                                 + "\nNEUTRAL_DATA_BRANCH_VERIFIED 2026-12-04T00:00:00Z\n")
            worker.write_text("READ_METRICS_QUEUE_PROGRESS {not json}\n")
            broken = observer.collect(index, publisher, worker, {}, 0)
            self.assertIn("worker_log: JSONDecodeError", broken["errors"])
            self.assertNotIn("metrics", broken)
            self.assertTrue(broken["backlog_attention_needed"])
            worker.write_text('READ_METRICS_QUEUE_PROGRESS {"queued": 0, '
                              '"pending_compute": 0, "cached_awaiting_publication": 0}\n')
            drained = observer.collect(index, publisher, worker, broken, 1)
            self.assertEqual(drained["errors"], [])
            self.assertFalse(drained["backlog_attention_needed"])

    def test_metric_coverage_tracks_completed_publication(self):
        def report(measured):
            return "READ_METRICS_PUBLICATION_PROGRESS " + json.dumps({
                k: {"successful": 9, "covered_measured": measured,
                    "uncovered_measured": measured, "unbound": 0}
                for k in ("archive", "px")})
        a = "VERIFIED_BENCHMARK_DATA_BRANCH " + "a" * 40
        b = "VERIFIED_BENCHMARK_DATA_BRANCH " + "b" * 40
        done = "NEUTRAL_DATA_BRANCH_VERIFIED 2026-12-04T00:00:00Z"
        old = observer.publication_observation([a, done, report(7), b])
        self.assertEqual(old["reported_verified_sha"], "a" * 40)
        self.assertEqual(old["reported_metric_coverage"]["px"]["covered_measured"], 7)
        new = observer.publication_observation([a, done, report(7), b, done])
        self.assertEqual(new["reported_verified_sha"], "b" * 40)
        self.assertNotIn("reported_metric_coverage", new)
        new = observer.publication_observation([a, done, report(7), b, done, report(8)])
        self.assertEqual(new["reported_metric_coverage"]["px"]["covered_measured"], 8)

    def test_individual_metric_counts_are_bound_to_stage_coverage(self):
        from benchmarks.assembler_bench.metric_catalog_read import catalog
        counts=dict.fromkeys(catalog(),4)
        counts["covered_read_kmer_precision"]=0
        rows={k:dict(successful=9,covered_measured=7,uncovered_measured=6,
                     unbound=1,defined_values=dict(counts)) for k in ("archive","px")}
        a="VERIFIED_BENCHMARK_DATA_BRANCH "+"a"*40
        done="NEUTRAL_DATA_BRANCH_VERIFIED 2026-12-04T00:00:00Z"
        def observe():
            return observer.publication_observation([a,done,
                "READ_METRICS_PUBLICATION_PROGRESS "+json.dumps(rows)])
        self.assertEqual(observe()["reported_metric_coverage"]["px"]["defined_values"],counts)
        rows["px"]["defined_values"]["uncovered_read_kmer_recall"]=7
        with self.assertRaisesRegex(ValueError,"defined-value"):
            observe()
        rows["px"]["defined_values"]=dict(counts)
        rows["archive"]["defined_values"].pop("covered_read_kmer_recall")
        with self.assertRaisesRegex(ValueError,"defined-value"):
            observe()

    def test_defined_value_progress_at_same_stage_count(self):
        from benchmarks.assembler_bench.metric_catalog_read import catalog
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            index,publisher,worker=(root/name for name in ("index","pub","worker"))
            index.write_text('{"entries":{}}')
            worker.write_text('READ_METRICS_QUEUE_PROGRESS {"queued":1,"pending_compute":0,"cached_awaiting_publication":1}\n')
            def publish(sha, value):
                counts=dict.fromkeys(catalog(),3)
                counts["covered_read_kmer_precision"]=value
                report={k:dict(successful=4,covered_measured=4,uncovered_measured=4,
                               unbound=0,defined_values=counts) for k in ("archive","px")}
                publisher.write_text("VERIFIED_BENCHMARK_DATA_BRANCH "+sha*40
                    +"\nNEUTRAL_DATA_BRANCH_VERIFIED 2026-12-04T00:00:00Z\n"
                    +"READ_METRICS_PUBLICATION_PROGRESS "+json.dumps(report)+"\n")
            publish("a",2)
            first=observer.collect(index,publisher,worker,{},0)
            publish("b",3)
            new=observer.collect(index,publisher,worker,first,2701)
            self.assertEqual(new["publication"]["metric_coverage_last_change_epoch"],2701)
            self.assertNotIn("metric_coverage_no_observed_progress",new["warnings"])

    def test_advancing_snapshots_with_stalled_metric_coverage(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            index, publisher, worker = (root / name for name in ("index", "pub", "worker"))
            index.write_text(json.dumps({"entries": {}}))
            worker.write_text('READ_METRICS_QUEUE_PROGRESS {"queued": 1, "pending_compute": 0, "cached_awaiting_publication": 1}\n')
            def publish(sha, measured):
                report = {k: {"successful": 9, "covered_measured": measured,
                              "uncovered_measured": measured, "unbound": 0}
                          for k in ("archive", "px")}
                publisher.write_text("VERIFIED_BENCHMARK_DATA_BRANCH " + sha * 40
                                     + "\nNEUTRAL_DATA_BRANCH_VERIFIED 2026-12-04T00:00:00Z\n"
                                     + "READ_METRICS_PUBLICATION_PROGRESS "
                                     + json.dumps(report) + "\n")
            publish("a", 7)
            first = observer.collect(index, publisher, worker, {}, 0)
            publish("b", 7)
            second = observer.collect(index, publisher, worker, first, 2701)
            self.assertIn("metric_coverage_no_observed_progress", second["warnings"])
            self.assertNotIn("publication_no_observed_progress", second["warnings"])
            publish("c", 8)
            third = observer.collect(index, publisher, worker, second, 2702)
            self.assertNotIn("metric_coverage_no_observed_progress", third["warnings"])

    def test_missing_metric_coverage_line_keeps_stall_tracking_fail_visible(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            index, publisher, worker = (root / name for name in ("index", "pub", "worker"))
            index.write_text(json.dumps({"entries": {}}))
            worker.write_text('READ_METRICS_QUEUE_PROGRESS {"queued": 1, "pending_compute": 0, "cached_awaiting_publication": 1}\n')
            report = {k: {"successful": 9, "covered_measured": 7,
                          "uncovered_measured": 7, "unbound": 0}
                      for k in ("archive", "px")}
            publisher.write_text("VERIFIED_BENCHMARK_DATA_BRANCH " + "a" * 40
                                 + "\nNEUTRAL_DATA_BRANCH_VERIFIED 2026-12-04T00:00:00Z\n"
                                 + "READ_METRICS_PUBLICATION_PROGRESS "
                                 + json.dumps(report) + "\n")
            first = observer.collect(index, publisher, worker, {}, 0)
            self.assertEqual(first["publication"]["metric_coverage_last_change_epoch"], 0)
            # Same verified snapshot but the metric-coverage line disappeared.
            publisher.write_text("VERIFIED_BENCHMARK_DATA_BRANCH " + "a" * 40
                                 + "\nNEUTRAL_DATA_BRANCH_VERIFIED 2026-12-04T00:00:00Z\n")
            second = observer.collect(index, publisher, worker, first, 3601)
            self.assertEqual(second["errors"], [])
            self.assertEqual(second["publication"]["metric_coverage_last_change_epoch"], 0)
            self.assertEqual(second["publication"]["metric_coverage_unchanged_seconds"], 3601)
            self.assertIn("metric_coverage_unavailable", second["warnings"])
            self.assertIn("metric_coverage_no_observed_progress", second["warnings"])
            self.assertTrue(second["backlog_attention_needed"])

    def test_queue_identity_progress_at_constant_counts(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            index, publisher, worker = (root / name for name in ("index", "pub", "worker"))
            index.write_text(json.dumps({"entries": {}}))
            publisher.write_text("VERIFIED_BENCHMARK_DATA_BRANCH " + "a" * 40
                                 + "\nNEUTRAL_DATA_BRANCH_VERIFIED 2026-12-04T00:00:00Z\n")
            def state(digest):
                worker.write_text("READ_METRICS_QUEUE_PROGRESS " + json.dumps({
                    "queued": 2, "pending_compute": 1, "cached_awaiting_publication": 1,
                    "queue_state_sha256": digest}) + "\n")
            state("a" * 64)
            first = observer.collect(index, publisher, worker, {}, 0)
            state("b" * 64)
            second = observer.collect(index, publisher, worker, first, 901)
            self.assertNotIn("metrics_no_observed_progress", second["warnings"])
            third = observer.collect(index, publisher, worker, second, 1802)
            self.assertIn("metrics_no_observed_progress", third["warnings"])
            state("invalid")
            self.assertIn("worker_log: ValueError",
                          observer.collect(index, publisher, worker, third, 1803)["errors"])

    def test_maintenance_status_does_not_hide_stalls(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            index, publisher, worker = (root / name for name in ("index", "pub", "worker"))
            index.write_text(json.dumps({"entries": {}}))
            publisher.write_text("VERIFIED_BENCHMARK_DATA_BRANCH " + "a" * 40
                                 + "\nNEUTRAL_DATA_BRANCH_VERIFIED 2026-12-04T00:00:00Z\n")
            worker.write_text('READ_METRICS_QUEUE_PROGRESS {"queued": 0, "pending_compute": 0, "cached_awaiting_publication": 0}\n')
            first = observer.collect(index,publisher,worker,{},0)
            report = observer.collect(index,publisher,worker,first,3601,boundary_root=root,
                boundary_probe=lambda *_:{"status":"expired_claim","controller_state":"absent"})
            self.assertIn("px_no_observed_progress",report["warnings"])
            self.assertIn("maintenance_claim_expired",report["warnings"])
            self.assertIn("maintenance_claim_owner_unavailable",report["warnings"])
            self.assertEqual(report["maintenance"]["status"],"expired_claim")

    def test_missing_sources_not_claimed_healthy(self):
        with tempfile.TemporaryDirectory() as directory:
            missing = Path(directory) / "missing"
            result = observer.collect(missing, missing, missing, {}, 0)
            self.assertEqual(len(result["errors"]), 3)
            self.assertNotIn("px", result)


if __name__ == "__main__":
    unittest.main()
