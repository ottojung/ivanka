"""Operational progress signals are not qualification or worker controls."""
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest

PATH = Path(__file__).resolve().parents[1] / "scripts/benchmark_liveness_observer.py"
SPEC = importlib.util.spec_from_file_location("observer", PATH)
observer = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(observer)


class ObserverTests(unittest.TestCase):
    def test_peer_mount_view_match_mismatch_and_invalid_pidfile(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            workspace = root / "workspace"
            workspace.mkdir()
            proc = root / "proc"
            peer = proc / "42"
            (peer / "ns").mkdir(parents=True)
            (peer / "ns/mnt").touch()
            pidfile = root / "pause.pid"
            pidfile.write_text("42")
            (peer / "root").symlink_to("/")
            result = observer.mount_view_observation(workspace, pidfile, 10,
                                                      proc_root=proc)
            self.assertEqual(result["status"], "match")
            self.assertEqual(result["host_identity"], result["peer_identity"])
            self.assertEqual(result["pid"], 42)
            (peer / "root").unlink()
            (peer / "root" / workspace.relative_to("/")).mkdir(parents=True)
            result = observer.mount_view_observation(workspace, pidfile, 11,
                                                      proc_root=proc)
            self.assertEqual(result["status"], "mismatch")
            self.assertNotEqual(result["host_identity"], result["peer_identity"])
            pidfile.write_text("1")
            with self.assertRaises(ValueError):
                observer.mount_view_observation(workspace, pidfile, 12, proc_root=proc)
            pidfile.write_text("42 malformed")
            with self.assertRaises(ValueError):
                observer.mount_view_observation(workspace, pidfile, 12, proc_root=proc)
            pidfile.unlink()
            pidfile.symlink_to(peer / "ns/mnt")
            with self.assertRaises(OSError):
                observer.mount_view_observation(workspace, pidfile, 13, proc_root=proc)
            pidfile.unlink()
            os.mkfifo(pidfile)
            with self.assertRaises(ValueError):
                observer.mount_view_observation(workspace, pidfile, 14, proc_root=proc)

    def test_peer_mount_view_telemetry_does_not_control_workers(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            index, publisher, worker = (root / name for name in ("index", "pub", "worker"))
            index.write_text('{"entries": {}}')
            publisher.write_text("VERIFIED_BENCHMARK_DATA_BRANCH " + "a" * 40
                                 + "\nNEUTRAL_DATA_BRANCH_VERIFIED 2026-12-04T00:00:00Z\n")
            worker.write_text('READ_METRICS_QUEUE_PROGRESS {"queued": 0, '
                              '"pending_compute": 0, "cached_awaiting_publication": 0}\n')
            for status in ("match", "mismatch", "unavailable"):
                with self.subTest(status=status):
                    with patch.object(observer, "mount_view_observation",
                                      return_value={"status": status},
                                      side_effect=OSError("missing") if status == "unavailable" else None):
                        result = observer.collect(index, publisher, worker, {}, 0,
                                                  storage_path=root, mount_view_pidfile=root/"pid")
                    self.assertEqual(result["mount_view"]["status"], status)
                    self.assertEqual(result["warnings"],
                                     [] if status == "match" else ["peer_mount_view_" + status])
                    self.assertFalse(result["qualification_claim"])
                    self.assertFalse(result["backlog_attention_needed"])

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

    def test_px_cohort_clocks_do_not_hide_stalls_or_count_rewrites_as_new(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            index, publisher, worker = (root / name for name in ("index", "pub", "worker"))
            doc = {"schema": "ivanka.px.case.receipt-index.v1", "entries": {
                "ray-physical-PX-R001": "a" * 64,
                "ray-synthetic-PX-H001": "b" * 64,
            }}
            def write_index():
                index.write_text(json.dumps(doc))
            write_index()
            publisher.write_text("VERIFIED_BENCHMARK_DATA_BRANCH " + "a" * 40
                                 + "\nNEUTRAL_DATA_BRANCH_VERIFIED 2026-12-04T00:00:00Z\n")
            worker.write_text('READ_METRICS_QUEUE_PROGRESS {"queued": 0, '
                              '"pending_compute": 0, "cached_awaiting_publication": 0}\n')
            first = observer.collect(index, publisher, worker, {}, 0)
            physical = first["px"]["cohorts"]["physical"]
            self.assertEqual((physical["indexed_arms"], physical["expected_arms"]), (1, 1980))
            self.assertEqual(first["px"]["cohorts"]["synthetic"]["expected_arms"], 4640)
            doc["entries"]["ray-physical-PX-R002"] = "c" * 64
            write_index()
            later = observer.collect(index, publisher, worker, first, 3601)
            self.assertIn("px_synthetic_no_new_indexed_arm", later["warnings"])
            self.assertNotIn("px_physical_no_new_indexed_arm", later["warnings"])
            self.assertNotIn("px_no_observed_progress", later["warnings"])
            # A retry may change the receipt; it does not fill another arm.
            doc["entries"]["ray-synthetic-PX-H001"] = "d" * 64
            write_index()
            retry = observer.collect(index, publisher, worker, later, 3602)
            synthetic = retry["px"]["cohorts"]["synthetic"]
            self.assertEqual(synthetic["last_new_arm_epoch"], 0)
            self.assertEqual(synthetic["last_receipt_change_epoch"], 3602)
            self.assertIn("px_synthetic_no_new_indexed_arm", retry["warnings"])
            # An index regression followed by restoration is not new coverage.
            # It is also not progress: the stall clock keeps its last real
            # advance and the loss is surfaced instead of closing a gap.
            clock = retry["px"]["last_change_epoch"]
            del doc["entries"]["ray-physical-PX-R002"]
            write_index()
            regressed = observer.collect(index, publisher, worker, retry, 3603)
            self.assertIn("px_receipt_index_regressed", regressed["warnings"])
            self.assertEqual(regressed["px"]["receipt_index_regressed_from"], 3)
            self.assertEqual(regressed["px"]["last_change_epoch"], clock)
            self.assertEqual(regressed["px"]["progress_gaps"],
                             retry["px"]["progress_gaps"])
            # The loss stays durable while the index is still below its
            # high-water, not just until the next successful read.
            partially = observer.collect(index, publisher, worker, regressed, 3604)
            self.assertIn("px_receipt_index_regressed", partially["warnings"])
            self.assertEqual(partially["px"]["receipt_index_regressed_from"], 3)
            self.assertEqual(partially["px"]["index_high_water"], 3)
            doc["entries"]["ray-physical-PX-R002"] = "c" * 64
            write_index()
            restored = observer.collect(index, publisher, worker, partially, 3605)
            self.assertNotIn("px_receipt_index_regressed", restored["warnings"])
            self.assertNotIn("receipt_index_regressed_from", restored["px"])
            self.assertEqual(restored["px"]["index_high_water"], 3)
            self.assertEqual(restored["px"]["cohorts"]["physical"]["last_new_arm_epoch"], 3601)
            # A malformed cohort alias is not counted or silently accepted.
            doc["entries"]["ray-synthetic-PX-R003"] = "e" * 64
            write_index()
            invalid = observer.collect(index, publisher, worker, restored, 3606)
            self.assertIn("receipt_index: ValueError", invalid["errors"])
            self.assertTrue(invalid["px"]["unavailable"])
            self.assertEqual(invalid["px"]["cohorts"]["physical"]["high_water"], 2)

    def test_receipt_index_regression_survives_a_status_without_high_water(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            index, publisher, worker = (root / name for name in ("index", "pub", "worker"))
            doc = {"entries": {"a": "digest", "b": "other"}}
            index.write_text(json.dumps(doc))
            publisher.write_text("VERIFIED_BENCHMARK_DATA_BRANCH " + "a" * 40
                                 + "\nNEUTRAL_DATA_BRANCH_VERIFIED 2026-12-04T00:00:00Z\n")
            worker.write_text('READ_METRICS_QUEUE_PROGRESS {"queued": 0, '
                              '"pending_compute": 0, "cached_awaiting_publication": 0}\n')
            # A status written before index_high_water existed already records
            # the loss in its gap history: the index was 4 and fell to 2. The
            # regression is still unrestored, so a fresh deployment must not
            # forget it just because the old status has no high-water field.
            prior = {"px": {"observed_index_entries": 2,
                            "progress_gaps": [
                                {"entries_before": True, "entries_after": "5"},
                                {"entries_before": 4, "entries_after": 2,
                                 "seconds": 30, "started_epoch": 1,
                                 "ended_epoch": 31}]}}
            regressed = observer.collect(index, publisher, worker, prior, 32)
            self.assertIn("px_receipt_index_regressed", regressed["warnings"])
            self.assertEqual(regressed["px"]["receipt_index_regressed_from"], 4)
            self.assertEqual(regressed["px"]["index_high_water"], 4)
            doc["entries"]["c"] = "third"
            doc["entries"]["d"] = "fourth"
            index.write_text(json.dumps(doc))
            restored = observer.collect(index, publisher, worker, regressed, 33)
            self.assertNotIn("px_receipt_index_regressed", restored["warnings"])
            self.assertEqual(restored["px"]["index_high_water"], 4)

    def test_px_supervisor_backlog_explains_an_unchanged_index(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            index, publisher, worker = (root / name for name in ("index", "pub", "worker"))
            index.write_text(json.dumps({"entries": {"a": "digest"}}))
            publisher.write_text("VERIFIED_BENCHMARK_DATA_BRANCH " + "a" * 40
                                 + "\nNEUTRAL_DATA_BRANCH_VERIFIED 2026-12-04T00:00:00Z\n")
            worker.write_text('READ_METRICS_QUEUE_PROGRESS {"queued": 0, '
                              '"pending_compute": 0, "cached_awaiting_publication": 0}\n')
            first = observer.collect(index, publisher, worker, {}, 0)
            path = root / "supervisor-status.json"
            path.write_text(json.dumps({
                "schema": observer.PX_SUPERVISOR_SCHEMA,
                "observed_epoch": 3601, "mode": "parallel",
                "cycle_status": "deferred", "remaining": 22, "completed": 0,
                "deferred": [{"arm": "ray-physical-PX-R001",
                              "reason": "retry preservation needs exact arm proof or idle boundary"}],
                "blocked": [{"arm": "savage-denovo-physical-PX-R040",
                             "reason": "missing_retry_history", "missing_attempt": 1}],
                "safety_gates": [{"gate": "startup_recovery", "state": "refused",
                                  "stop": "STOP.abc",
                                  "reason": "stale_stop_lease_ambiguous"}]}))
            report = observer.collect(index, publisher, worker, first, 3601,
                                      px_supervisor_status_path=path)
            self.assertIn("px_safety_deferred_backlog", report["warnings"])
            self.assertNotIn("px_no_observed_progress", report["warnings"])
            supervisor = report["px_supervisor"]
            self.assertEqual(supervisor["deferred_reasons"],
                             ["retry preservation needs exact arm proof or idle boundary"])
            self.assertEqual(supervisor["blocked_reasons"], ["missing_retry_history"])
            self.assertEqual(supervisor["safety_gate_reasons"],
                             ["stale_stop_lease_ambiguous"])

    def test_unusable_px_supervisor_status_keeps_the_generic_stall(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            index, publisher, worker = (root / name for name in ("index", "pub", "worker"))
            index.write_text(json.dumps({"entries": {"a": "digest"}}))
            publisher.write_text("VERIFIED_BENCHMARK_DATA_BRANCH " + "a" * 40
                                 + "\nNEUTRAL_DATA_BRANCH_VERIFIED 2026-12-04T00:00:00Z\n")
            worker.write_text('READ_METRICS_QUEUE_PROGRESS {"queued": 0, '
                              '"pending_compute": 0, "cached_awaiting_publication": 0}\n')
            first = observer.collect(index, publisher, worker, {}, 0)
            path = root / "supervisor-status.json"
            valid = {"schema": observer.PX_SUPERVISOR_SCHEMA, "observed_epoch": 3601,
                     "mode": "parallel", "cycle_status": "deferred", "remaining": 1,
                     "completed": 0, "deferred": [], "blocked": [], "safety_gates": []}
            malformed = ('{"schema": "wrong"}', "[]",
                         json.dumps({**valid, "deferred": [{}] * 257}),
                         json.dumps({**valid, "observed_epoch": "3601"}),
                         json.dumps({**valid, "observed_epoch":
                                     3601 + observer.PX_SUPERVISOR_SKEW + 1}))
            for document in malformed:
                with self.subTest(document=document[:40]):
                    path.write_text(document)
                    report = observer.collect(
                        index, publisher, worker, first, 3601,
                        px_supervisor_status_path=path)
                    self.assertIn("px_supervisor_status_unavailable",
                                  report["warnings"])
                    self.assertIn("px_no_observed_progress", report["warnings"])
                    self.assertNotIn("px_safety_deferred_backlog",
                                     report["warnings"])
            from unittest.mock import patch
            with patch.object(observer, "PX_SUPERVISOR_BYTES", 10):
                path.write_text(json.dumps(valid))
                report = observer.collect(index, publisher, worker, first,
                                          3601, px_supervisor_status_path=path)
                self.assertIn("px_supervisor_status_unavailable",
                              report["warnings"])

    def test_empty_supervisor_rows_are_not_backlog_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            index, publisher, worker = (root / name for name in ("index", "pub", "worker"))
            index.write_text(json.dumps({"entries": {"a": "digest"}}))
            publisher.write_text("VERIFIED_BENCHMARK_DATA_BRANCH " + "a" * 40
                                 + "\nNEUTRAL_DATA_BRANCH_VERIFIED 2026-12-04T00:00:00Z\n")
            worker.write_text('READ_METRICS_QUEUE_PROGRESS {"queued": 0, '
                              '"pending_compute": 0, "cached_awaiting_publication": 0}\n')
            first = observer.collect(index, publisher, worker, {}, 0)
            path = root / "supervisor-status.json"
            path.write_text(json.dumps({
                "schema": observer.PX_SUPERVISOR_SCHEMA, "observed_epoch": 3601,
                "mode": "parallel", "cycle_status": "deferred", "remaining": 1,
                "completed": 0, "deferred": [{}], "blocked": [{}],
                "safety_gates": [{}]}))
            report = observer.collect(index, publisher, worker, first, 3601,
                                      px_supervisor_status_path=path)
            self.assertNotIn("px_safety_deferred_backlog", report["warnings"])
            self.assertIn("px_no_observed_progress", report["warnings"])
            self.assertEqual(report["px_supervisor"]["deferred"], [])

    def test_complete_roster_idle_is_not_a_stall(self):
        from benchmarks.assembler_bench import (exploratory_policy,
                                                px_cohort_scheduler as sched)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            index, publisher, worker = (root / name for name in ("index", "pub", "worker"))
            entries = {}
            for tool in sorted(exploratory_policy.EXPERIMENTAL):
                for number in range(1, sched.EXPECTED_COUNTS["physical"] + 1):
                    entries[f"{tool}-physical-PX-R{number:03d}"] = "a" * 64
                for number in range(1, sched.EXPECTED_COUNTS["synthetic"] + 1):
                    entries[f"{tool}-synthetic-PX-H{number:03d}"] = "b" * 64
            index.write_text(json.dumps({
                "schema": sched.INDEX_SCHEMA, "entries": entries}))
            publisher.write_text("VERIFIED_BENCHMARK_DATA_BRANCH " + "a" * 40
                                 + "\nNEUTRAL_DATA_BRANCH_VERIFIED 2026-12-04T00:00:00Z\n")
            worker.write_text('READ_METRICS_QUEUE_PROGRESS {"queued": 0, '
                              '"pending_compute": 0, "cached_awaiting_publication": 0}\n')
            first = observer.collect(index, publisher, worker, {}, 0)
            path = root / "supervisor-status.json"
            path.write_text(json.dumps({
                "schema": observer.PX_SUPERVISOR_SCHEMA, "observed_epoch": 3601,
                "mode": "parallel", "cycle_status": "idle", "remaining": 0,
                "completed": 0, "deferred": [], "blocked": [],
                "safety_gates": []}))
            report = observer.collect(index, publisher, worker, first, 3601,
                                      px_supervisor_status_path=path)
            self.assertIn("px_complete_roster_idle", report["warnings"])
            self.assertNotIn("px_no_observed_progress", report["warnings"])
            self.assertNotIn("px_physical_no_new_indexed_arm", report["warnings"])
            self.assertNotIn("px_synthetic_no_new_indexed_arm", report["warnings"])

    def test_stale_px_supervisor_status_cannot_explain_progress(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            index, publisher, worker = (root / name for name in ("index", "pub", "worker"))
            index.write_text(json.dumps({"entries": {"a": "digest"}}))
            publisher.write_text("VERIFIED_BENCHMARK_DATA_BRANCH " + "a" * 40
                                 + "\nNEUTRAL_DATA_BRANCH_VERIFIED 2026-12-04T00:00:00Z\n")
            worker.write_text('READ_METRICS_QUEUE_PROGRESS {"queued": 0, '
                              '"pending_compute": 0, "cached_awaiting_publication": 0}\n')
            first = observer.collect(index, publisher, worker, {}, 0)
            path = root / "supervisor-status.json"
            path.write_text(json.dumps({
                "schema": observer.PX_SUPERVISOR_SCHEMA, "observed_epoch": 0,
                "mode": "parallel", "cycle_status": "deferred", "remaining": 1,
                "completed": 0,
                "deferred": [{"arm": "ray-physical-PX-R001",
                              "reason": "retry preservation needs exact arm proof or idle boundary"}],
                "blocked": [], "safety_gates": []}))
            report = observer.collect(index, publisher, worker, first, 3601,
                                      px_supervisor_status_path=path)
            self.assertIn("px_supervisor_status_stale", report["warnings"])
            self.assertIn("px_no_observed_progress", report["warnings"])
            self.assertNotIn("px_safety_deferred_backlog", report["warnings"])

    def test_px_progress_classification_distinguishes_idle_from_backlog(self):
        complete = {"physical": {"indexed_arms": 1980, "expected_arms": 1980},
                    "synthetic": {"indexed_arms": 4640, "expected_arms": 4640}}
        idle = {"status": "observed", "age_seconds": 1, "cycle_status": "idle",
                "deferred": [], "blocked": []}
        self.assertEqual(
            observer.px_progress_classification(idle, {"cohorts": complete}),
            "px_complete_roster_idle")
        backlog = {**idle, "cycle_status": "deferred",
                   "deferred": [{"arm": "x"}]}
        self.assertEqual(
            observer.px_progress_classification(backlog, {"cohorts": complete}),
            "px_safety_deferred_backlog")
        self.assertIsNone(observer.px_progress_classification(
            idle, {"cohorts": {"physical": {"indexed_arms": 1979,
                                            "expected_arms": 1980}}}))
        self.assertIsNone(observer.px_progress_classification(
            {**idle, "age_seconds": observer.PX_SUPERVISOR_STALE},
            {"cohorts": complete}))
        # A safety gate alone does not turn healthy idleness into a backlog.
        self.assertEqual(observer.px_progress_classification(
            {**idle, "safety_gates": [{"reason": "stale_stop_lease_active"}]},
            {"cohorts": complete}), "px_complete_roster_idle")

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

    def test_metric_retry_backlog_is_reported_and_fail_visible(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            index, publisher, worker = (root / name for name in ("index", "pub", "worker"))
            index.write_text('{"entries": {}}')
            publisher.write_text("VERIFIED_BENCHMARK_DATA_BRANCH " + "a" * 40
                                 + "\nNEUTRAL_DATA_BRANCH_VERIFIED 2026-12-04T00:00:00Z\n")
            prefix = ('READ_METRICS_QUEUE_PROGRESS {"queued": 3, "pending_compute": 3, '
                      '"cached_awaiting_publication": 0, ')
            worker.write_text(prefix + '"unavailable": 3, "unavailable_reasons": '
                              '{"ValueError:unsealed": 2, "OSError:gone": 1}, '
                              '"next_retry_seconds": 240}\n')
            result = observer.collect(index, publisher, worker, {}, 0)
            self.assertEqual(result["errors"], [])
            self.assertEqual(result["metrics"]["unavailable"], 3)
            self.assertEqual(result["metrics"]["unavailable_reasons"],
                             {"OSError:gone": 1, "ValueError:unsealed": 2})
            self.assertEqual(result["metrics"]["next_retry_seconds"], 240)
            for broken in ('"unavailable": true', '"unavailable": -1',
                           '"unavailable_reasons": {"x": true}',
                           '"unavailable_reasons": []',
                           '"unavailable": 2, "unavailable_reasons": {"x": 1}',
                           '"next_retry_seconds": "240"'):
                worker.write_text(prefix + broken + "}\n")
                bad = observer.collect(index, publisher, worker, {}, 0)
                self.assertIn("worker_log: ValueError", bad["errors"])
                self.assertTrue(bad["backlog_attention_needed"])

    def test_carried_metrics_keeps_the_retry_count(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            index, publisher, worker = (root / name for name in ("index", "pub", "worker"))
            index.write_text('{"entries": {}}')
            publisher.write_text("VERIFIED_BENCHMARK_DATA_BRANCH " + "a" * 40
                                 + "\nNEUTRAL_DATA_BRANCH_VERIFIED 2026-12-04T00:00:00Z\n")
            worker.write_text("READ_METRICS_QUEUE_PROGRESS {not json}\n")
            prior = {"metrics": {"last_change_epoch": 5, "unavailable": 2,
                                 "unavailable_reasons": {"ValueError:x": 2}}}
            result = observer.collect(index, publisher, worker, prior, 10)
            self.assertEqual(result["metrics"]["unavailable"], 2)
            self.assertEqual(result["metrics"]["unavailable_reasons"],
                             {"ValueError:x": 2})
            self.assertTrue(result["metrics"]["carried"])
            self.assertIn("worker_log: JSONDecodeError", result["errors"])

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

    def test_cycle_boundaries_never_attach_incomplete_or_stale_markers(self):
        def report(measured):
            return "READ_METRICS_PUBLICATION_PROGRESS " + json.dumps({
                k: {"successful": 9, "covered_measured": measured,
                    "uncovered_measured": measured, "unbound": 0}
                for k in ("archive", "px")})
        a = "VERIFIED_BENCHMARK_DATA_BRANCH " + "a" * 40
        b = "VERIFIED_BENCHMARK_DATA_BRANCH " + "b" * 40
        done = "NEUTRAL_DATA_BRANCH_VERIFIED 2026-12-04T00:00:00Z"
        boundaries = ["NEUTRAL_PUBLICATION_RETRY rc=1 2026-12-04T00:01:00Z",
                      "NEUTRAL_PUBLICATION_BEGIN 2026-12-04T00:02:00Z"]
        for boundary in boundaries:
            with self.subTest(boundary=boundary):
                old = [a, done, report(7)]
                for extra in ([b, boundary, done, report(9)],
                              [boundary, report(9)]):
                    observed = observer.publication_observation(old + extra)
                    self.assertEqual(observed["reported_verified_sha"], "a" * 40)
                    self.assertEqual(
                        observed["reported_metric_coverage"]["px"]["covered_measured"], 7)
                observed = observer.publication_observation(
                    old + [b, boundary, b, done, report(8)])
                self.assertEqual(observed["reported_verified_sha"], "b" * 40)
                self.assertEqual(
                    observed["reported_metric_coverage"]["px"]["covered_measured"], 8)
                with self.assertRaisesRegex(ValueError, "marker unavailable"):
                    observer.publication_observation([b, boundary, done])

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

    @staticmethod
    def likelihood_marker(sha, fixed=2, fitted=1, cross=1, eligible=5, retries=0, recovery=False):
        from benchmarks.assembler_bench.likelihood_coverage import empty
        signed = empty()
        row = signed["real"]["covered"]
        row["eligible"] = eligible
        row["fixed"].update(measured=fixed, missing=eligible-fixed)
        row["fitted"].update(measured=fitted, missing=eligible-fitted)
        row["cross_fitted_measured"] = cross
        row["fixed_retry_proofs"] = retries
        if recovery:
            row["cross_fitted_missing"] = fitted-cross
        else:
            for stages in signed.values():
                for bucket in stages.values():
                    for key in observer.RECOVERY_COUNTS:
                        bucket.pop(key)
        return "VERIFIED_LIKELIHOOD_COVERAGE " + json.dumps({
            "snapshot_commit": sha, "denominator": "source-bound prior read-metric stages",
            "signed": signed})

    def test_likelihood_marker_only_attaches_to_its_completed_snapshot(self):
        a, b = "a"*40, "b"*40
        branch = lambda sha: "VERIFIED_BENCHMARK_DATA_BRANCH " + sha
        done = "NEUTRAL_DATA_BRANCH_VERIFIED 2026-12-08T00:00:00Z"
        marker = self.likelihood_marker(a)
        old = observer.publication_observation([branch(a), marker, done, branch(b)])
        self.assertEqual(old["reported_verified_sha"], a)
        self.assertEqual(old["reported_likelihood_coverage"]["real"]["covered"]["eligible"], 5)
        no_marker = observer.publication_observation([branch(a), marker, done, branch(b), done])
        self.assertNotIn("reported_likelihood_coverage", no_marker)
        for invalid in ([branch(b), marker, done], [branch(a), marker, marker, done],
                        [branch(a), "VERIFIED_LIKELIHOOD_COVERAGE {", done]):
            observation = observer.publication_observation(invalid)
            self.assertTrue(observation["likelihood_coverage_invalid"])
            self.assertNotIn("reported_likelihood_coverage", observation)

    def test_likelihood_marker_rejects_invalid_partitions_and_subsets(self):
        sha = "a"*40
        raw = self.likelihood_marker(sha).split(" ", 1)[1]
        for field, value in (("eligible", 4), ("eligible", True),
                             ("cross_fitted_measured", 2), ("fixed_retry_proofs", 3)):
            report = json.loads(raw)
            report["signed"]["real"]["covered"][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                observer.likelihood_counts(json.dumps(report), sha)
        for field, value in (("snapshot_commit", "b"*40), ("denominator", "all potential arms")):
            report = json.loads(raw)
            report[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                observer.likelihood_counts(json.dumps(report), sha)
        report = json.loads(raw)
        report["signed"]["synthetic"].pop("covered")
        with self.assertRaises(ValueError):
            observer.likelihood_counts(json.dumps(report), sha)

    def test_likelihood_stalls_are_independent_of_snapshot_and_eligibility_growth(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            index, publisher, worker = (root/name for name in ("index","pub","worker"))
            index.write_text('{"entries":{}}')
            worker.write_text('READ_METRICS_QUEUE_PROGRESS {"queued":0,"pending_compute":0,"cached_awaiting_publication":0}\n')
            def publish(sha, **kwargs):
                publisher.write_text("VERIFIED_BENCHMARK_DATA_BRANCH "+sha+"\n"
                                     + self.likelihood_marker(sha, **kwargs)+"\n"
                                     + "NEUTRAL_DATA_BRANCH_VERIFIED 2026-12-08T00:00:00Z\n")
            publish("a"*40)
            first = observer.collect(index,publisher,worker,{},0)
            publish("b"*40, fixed=3, eligible=6)
            next_report = observer.collect(index,publisher,worker,first,2701)
            self.assertIn("fitted_likelihood_no_observed_progress", next_report["warnings"])
            self.assertNotIn("fixed_likelihood_no_observed_progress", next_report["warnings"])
            self.assertNotIn("publication_no_observed_progress", next_report["warnings"])
            # Loss and subsequent recovery of existing counts is not new work.
            publish("c"*40, fixed=2, eligible=7)
            lost = observer.collect(index,publisher,worker,next_report,2800)
            publish("d"*40, fixed=3, eligible=8)
            stalled = observer.collect(index,publisher,worker,lost,5502)
            self.assertIn("fixed_likelihood_no_observed_progress", stalled["warnings"])
            # A retry proof cannot hide a stalled primary family.
            publish("e"*40, fixed=3, fitted=2, cross=2, eligible=8, retries=1)
            secondary = observer.collect(index,publisher,worker,stalled,5503)
            self.assertNotIn("fitted_likelihood_no_observed_progress", secondary["warnings"])
            self.assertIn("fixed_likelihood_no_observed_progress", secondary["warnings"])
            self.assertEqual(secondary["publication"]["likelihood_progress"]["fixed"]["secondary_last_change_epoch"],5503)
            publish("0"*40, fixed=4, fitted=2, cross=2, eligible=8, retries=1)
            recovered = observer.collect(index,publisher,worker,secondary,5504)
            self.assertNotIn("fixed_likelihood_no_observed_progress", recovered["warnings"])
            publisher.write_text("VERIFIED_BENCHMARK_DATA_BRANCH "+"f"*40
                                 +"\nNEUTRAL_DATA_BRANCH_VERIFIED 2026-12-08T00:00:00Z\n")
            absent = observer.collect(index,publisher,worker,recovered,5505)
            self.assertIn("likelihood_coverage_unavailable", absent["warnings"])
            self.assertNotIn("reported_likelihood_coverage", absent["publication"])
            self.assertEqual(absent["publication"]["likelihood_progress"]["fixed"]["last_change_epoch"],5504)
            publish("1"*40, fixed=4, fitted=2, cross=2, eligible=8, retries=1)
            again = observer.collect(index,publisher,worker,absent,5506)
            self.assertEqual(again["publication"]["likelihood_progress"]["fixed"]["last_change_epoch"],5504)
            self.assertNotIn("likelihood_coverage_unavailable", again["warnings"])
            self.assertFalse(again["qualification_claim"])

    def test_required_marker_is_fail_visible_on_first_observation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            index, publisher, worker = (root/name for name in ("index","pub","worker"))
            index.write_text('{"entries":{}}')
            worker.write_text('READ_METRICS_QUEUE_PROGRESS {"queued":0,"pending_compute":0,"cached_awaiting_publication":0}\n')
            sha = "a"*40
            branch = "VERIFIED_BENCHMARK_DATA_BRANCH "+sha+"\n"
            done = "NEUTRAL_DATA_BRANCH_VERIFIED 2026-12-08T00:00:00Z\n"
            publisher.write_text(branch+done)
            optional = observer.collect(index,publisher,worker,{},0)
            self.assertNotIn("likelihood_coverage_unavailable", optional["warnings"])
            required = observer.collect(index,publisher,worker,{},0,require_likelihood_coverage=True)
            self.assertIn("likelihood_coverage_unavailable", required["warnings"])
            publisher.write_text(branch+self.likelihood_marker(sha)+"\n"+done)
            first = observer.collect(index,publisher,worker,{},1,require_likelihood_coverage=True)
            prior_copy = json.loads(json.dumps(first))
            publisher.write_text(branch+"VERIFIED_LIKELIHOOD_COVERAGE {\n"+done)
            invalid = observer.collect(index,publisher,worker,first,2,require_likelihood_coverage=True)
            self.assertIn("likelihood_coverage_invalid", invalid["warnings"])
            self.assertNotIn("likelihood_coverage_unavailable", invalid["warnings"])
            self.assertEqual(first, prior_copy)
            self.assertEqual(invalid["publication"]["likelihood_progress"]["fixed"]["last_change_epoch"],1)

    def test_optional_recovery_telemetry_partitions_and_old_marker_compatibility(self):
        sha = "a"*40
        old = observer.likelihood_counts(self.likelihood_marker(sha).split(" ",1)[1],sha)
        self.assertNotIn("recovery",observer.likelihood_progress(old,{},0)["fitted"])
        raw = self.likelihood_marker(sha,fitted=3,cross=2,recovery=True).split(" ",1)[1]
        coverage = observer.likelihood_counts(raw,sha)
        state = observer.likelihood_progress(coverage,{},0)["fitted"]["recovery"]
        self.assertEqual(state["cross_fitted_missing"],1)
        self.assertEqual(state["fit_completion_proofs"],0)
        for field,value in (("cross_fitted_missing",2),("recoverable_older_fit",1),
                            ("recoverable_older_crossfit",2),("crossfit_completion_proofs",3),
                            ("fit_completion_proofs",4),("cross_fitted_not_applicable",True)):
            data=json.loads(raw)
            data["signed"]["real"]["covered"][field]=value
            with self.subTest(field=field),self.assertRaises(ValueError):
                observer.likelihood_counts(json.dumps(data),sha)
        data=json.loads(raw)
        for key in observer.RECOVERY_COUNTS:
            data["signed"]["synthetic"]["covered"].pop(key)
        with self.assertRaisesRegex(ValueError,"partial"):
            observer.likelihood_counts(json.dumps(data),sha)

    def test_completed_likelihood_backlog_does_not_warn(self):
        coverage = observer.likelihood_counts(
            self.likelihood_marker("a"*40, fixed=5, fitted=5, cross=4).split(" ",1)[1], "a"*40)
        state = observer.likelihood_progress(coverage, {}, 0)
        self.assertEqual(state["fixed"]["counts"]["missing"], 0)
        self.assertEqual(state["fitted"]["counts"]["missing"], 0)
        self.assertEqual(state["fitted"]["cross_fitted_measured"], 4)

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

    def test_malformed_source_documents_are_reported_not_fatal(self):
        """Unattended observation outlives corrupt durable inputs."""
        malformed = ("[]", "null", "5", "true", '"x"', "{}")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            index, publisher, worker = (root / name for name in ("index", "pub", "worker"))
            publisher.write_text("VERIFIED_BENCHMARK_DATA_BRANCH " + "a" * 40
                                 + "\nNEUTRAL_DATA_BRANCH_VERIFIED 2026-12-04T00:00:00Z\n")
            for shape in malformed:
                with self.subTest(shape=shape):
                    index.write_text(shape)
                    worker.write_text("READ_METRICS_QUEUE_PROGRESS " + shape + "\n")
                    report = observer.collect(index, publisher, worker, {}, 0)
                    self.assertEqual(report["errors"], [
                        "receipt_index: ValueError", "worker_log: ValueError"])
                    self.assertNotIn("px", report)
                    self.assertNotIn("metrics", report)
            # A non-mapping entries field is a document error, not progress.
            index.write_text('{"entries": []}')
            worker.write_text('READ_METRICS_QUEUE_PROGRESS {"queued": 0, '
                              '"pending_compute": 0, "cached_awaiting_publication": 0}\n')
            self.assertEqual(observer.collect(index, publisher, worker, {}, 0)["errors"],
                             ["receipt_index: ValueError"])
            # Corrupted prior sections are ignored, never indexed as mappings.
            prior = {"px": [], "publication": 5, "metrics": "x"}
            report = observer.collect(index, publisher, worker, prior, 0)
            self.assertEqual(report["errors"], ["receipt_index: ValueError"])
            self.assertEqual(report["metrics"]["queued"], 0)
            self.assertEqual(report["publication"]["reported_verified_sha"], "a" * 40)
            # Object sections with corrupt fields are readable, not trusted.
            prior = {"px": {"index_sha256": None, "last_change_epoch": "bad"},
                     "publication": {"last_change_epoch": "bad",
                                     "metric_coverage_last_change_epoch": [],
                                     "reported_metric_coverage": [],
                                     "likelihood_progress": {"fixed": []},
                                     "support_progress": "x"},
                     "metrics": {"last_change_epoch": []}}
            index.write_text('{"entries": {}}')
            report = observer.collect(index, publisher, worker, prior, 0)
            self.assertEqual(report["errors"], [])
            self.assertEqual(report["px"]["last_change_epoch"], 0)
            self.assertEqual(report["publication"]["last_change_epoch"], 0)
            self.assertEqual(report["metrics"]["last_change_epoch"], 0)
            # A matching prior count must not smuggle a non-integer clock.
            prior = {"metrics": {"queued": 0, "pending_compute": 0,
                                 "cached_awaiting_publication": 0,
                                 "last_change_epoch": []}}
            report = observer.collect(index, publisher, worker, prior, 0)
            self.assertEqual(report["errors"], [])
            self.assertEqual(report["metrics"]["last_change_epoch"], 0)
            # The prior document itself is durable input.
            self.assertEqual(observer.collect(index, publisher, worker, [], 0)["errors"], [])

    def test_completed_progress_gaps_are_recorded_once_and_bounded(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            index, publisher, worker = (root / name for name in ("index", "pub", "worker"))
            index.write_text(json.dumps({"entries": {"a": "digest"}}))
            publisher.write_text("VERIFIED_BENCHMARK_DATA_BRANCH " + "a" * 40
                                 + "\nNEUTRAL_DATA_BRANCH_VERIFIED 2026-12-04T00:00:00Z\n")
            worker.write_text('READ_METRICS_QUEUE_PROGRESS {"queued": 0, '
                              '"pending_compute": 0, "cached_awaiting_publication": 0}\n')
            first = observer.collect(index, publisher, worker, {}, 0)
            stalled = observer.collect(index, publisher, worker, first, 7200)
            self.assertEqual(stalled["px"]["progress_gaps"], [])
            index.write_text(json.dumps({"entries": {"a": "digest", "b": "other"}}))
            recovered = observer.collect(index, publisher, worker, stalled, 7300)
            self.assertEqual(recovered["px"]["progress_gaps"], [{
                "started_epoch": 0, "ended_epoch": 7300, "seconds": 7300,
                "entries_before": 1, "entries_after": 2}])
            self.assertEqual(recovered["px"]["last_gap_seconds"], 7300)
            again = observer.collect(index, publisher, worker, recovered, 7400)
            self.assertEqual(again["px"]["progress_gaps"],
                             recovered["px"]["progress_gaps"])
            for count in range(3, 13):
                index.write_text(json.dumps(
                    {"entries": {str(n): "digest" for n in range(count)}}))
                again = observer.collect(index, publisher, worker, again,
                                         7400 + (count - 2) * 3601)
            self.assertEqual(len(again["px"]["progress_gaps"]), observer.GAP_HISTORY)
            self.assertEqual(again["px"]["last_gap_seconds"], 3601)

    def test_completed_publication_gap_is_recorded_once(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            index, publisher, worker = (root / name for name in ("index", "pub", "worker"))
            index.write_text('{"entries": {}}')
            worker.write_text('READ_METRICS_QUEUE_PROGRESS {"queued": 0, '
                              '"pending_compute": 0, "cached_awaiting_publication": 0}\n')
            def publish(sha):
                publisher.write_text("VERIFIED_BENCHMARK_DATA_BRANCH " + sha * 40
                                     + "\nNEUTRAL_DATA_BRANCH_VERIFIED 2026-12-04T00:00:00Z\n")
            publish("a")
            first = observer.collect(index, publisher, worker, {}, 0)
            self.assertEqual(first["publication"]["progress_gaps"], [])
            publish("b")
            second = observer.collect(index, publisher, worker, first,
                                      observer.PUBLICATION_STALE)
            self.assertEqual(second["publication"]["progress_gaps"], [{
                "started_epoch": 0, "ended_epoch": observer.PUBLICATION_STALE,
                "seconds": observer.PUBLICATION_STALE,
                "snapshot_before": "a" * 40, "snapshot_after": "b" * 40}])
            self.assertEqual(second["publication"]["last_change_epoch"],
                             observer.PUBLICATION_STALE)
            publish("c")
            third = observer.collect(index, publisher, worker, second,
                                     observer.PUBLICATION_STALE + 1)
            self.assertEqual(len(third["publication"]["progress_gaps"]), 1)

    def test_short_progress_pause_is_not_a_gap(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            index, publisher, worker = (root / name for name in ("index", "pub", "worker"))
            index.write_text(json.dumps({"entries": {"a": "digest"}}))
            publisher.write_text("VERIFIED_BENCHMARK_DATA_BRANCH " + "a" * 40
                                 + "\nNEUTRAL_DATA_BRANCH_VERIFIED 2026-12-04T00:00:00Z\n")
            worker.write_text('READ_METRICS_QUEUE_PROGRESS {"queued": 0, '
                              '"pending_compute": 0, "cached_awaiting_publication": 0}\n')
            first = observer.collect(index, publisher, worker, {}, 0)
            index.write_text(json.dumps({"entries": {"a": "digest", "b": "other"}}))
            short = observer.collect(index, publisher, worker, first, observer.PX_STALE - 1)
            self.assertEqual(short["px"]["progress_gaps"], [])
            self.assertEqual(short["px"]["last_gap_seconds"], 0)


    def test_transient_collection_error_preserves_stall_clocks_and_gaps(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            index, publisher, worker = (root / name for name in ("index", "pub", "worker"))
            index.write_text(json.dumps({"entries": {"a": "digest"}}))
            publisher.write_text("VERIFIED_BENCHMARK_DATA_BRANCH " + "a" * 40
                                 + "\nNEUTRAL_DATA_BRANCH_VERIFIED 2026-12-04T00:00:00Z\n")
            worker.write_text('READ_METRICS_QUEUE_PROGRESS {"queued": 1, '
                              '"pending_compute": 1, "cached_awaiting_publication": 0}\n')
            first = observer.collect(index, publisher, worker, {}, 0)
            self.assertEqual(first["errors"], [])
            # One torn read of every source: the error is reported, but the
            # last validated section and its stall clock survive.
            index.write_text("[]")
            publisher.write_text("")
            worker.write_text("READ_METRICS_QUEUE_PROGRESS {not json}\n")
            interim = observer.collect(index, publisher, worker, first, 1800)
            self.assertEqual(set(interim["errors"]), {
                "receipt_index: ValueError", "publisher_log: ValueError",
                "worker_log: JSONDecodeError"})
            for section in ("px", "publication", "metrics"):
                self.assertTrue(interim[section]["unavailable"], section)
                self.assertEqual(interim[section]["last_change_epoch"], 0, section)
            self.assertTrue(interim["backlog_attention_needed"])
            # Progress resumes after the stale threshold: gaps are recorded
            # from the original clock, not reset by the transient error.
            index.write_text(json.dumps({"entries": {"a": "digest", "b": "other"}}))
            publisher.write_text("VERIFIED_BENCHMARK_DATA_BRANCH " + "b" * 40
                                 + "\nNEUTRAL_DATA_BRANCH_VERIFIED 2026-12-04T00:00:00Z\n")
            worker.write_text('READ_METRICS_QUEUE_PROGRESS {"queued": 1, '
                              '"pending_compute": 1, "cached_awaiting_publication": 0}\n')
            resumed = observer.collect(index, publisher, worker, interim, 3601)
            self.assertEqual(resumed["errors"], [])
            for section in ("px", "publication", "metrics"):
                self.assertNotIn("unavailable", resumed[section], section)
            self.assertEqual(resumed["px"]["progress_gaps"], [{
                "started_epoch": 0, "ended_epoch": 3601, "seconds": 3601,
                "entries_before": 1, "entries_after": 2}])
            self.assertEqual(resumed["publication"]["progress_gaps"], [{
                "started_epoch": 0, "ended_epoch": 3601, "seconds": 3601,
                "snapshot_before": "a" * 40, "snapshot_after": "b" * 40}])
            self.assertEqual(resumed["metrics"]["last_change_epoch"], 0)
            self.assertIn("metrics_no_observed_progress", resumed["warnings"])

    def test_carried_section_survives_corrupt_secondary_prior_fields(self):
        # A prior section with a usable clock but corrupt secondary fields
        # must not crash the carried path; observation outlives torn reads.
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            index, publisher, worker = (root / name for name in ("index", "pub", "worker"))
            index.write_text("[]")
            publisher.write_text("")
            worker.write_text("READ_METRICS_QUEUE_PROGRESS {not json}\n")
            prior = {
                "px": {"last_change_epoch": 0, "progress_gaps": [{"foo": 1}]},
                "publication": {"last_change_epoch": 0,
                                "metric_coverage_last_change_epoch": [],
                                "likelihood_progress": [],
                                "support_progress": "x"},
                "metrics": {"last_change_epoch": 0},
            }
            carried = observer.collect(index, publisher, worker, prior, 3601)
            self.assertEqual(len(carried["errors"]), 3)
            for section in ("px", "publication", "metrics"):
                self.assertTrue(carried[section]["unavailable"], section)
                self.assertEqual(carried[section]["last_change_epoch"], 0, section)
            self.assertEqual(carried["px"]["progress_gaps"], [])
            self.assertIn("px_no_observed_progress", carried["warnings"])
            self.assertIn("publication_no_observed_progress", carried["warnings"])

    def test_capacity_observation_distinguishes_available_free_and_allocated(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        stat = SimpleNamespace(st_dev=7)
        fs = SimpleNamespace(f_frsize=4096, f_blocks=100, f_bfree=25,
                             f_bavail=15, f_files=1000, f_ffree=300, f_favail=250)
        with patch.object(observer.os,"stat",return_value=stat), \
             patch.object(observer.os,"statvfs",return_value=fs):
            first=observer.storage_observation(Path("/workspace"),{},10)
            self.assertEqual(first["total_bytes"],409600)
            self.assertEqual(first["allocated_bytes"],307200)
            self.assertEqual(first["available_bytes"],61440)
            self.assertEqual(first["free_not_available_bytes"],40960)
            self.assertEqual(first["available_inodes"],250)
            self.assertIsNone(first["available_change_bytes"])
            fs.f_bavail=10
            later=observer.storage_observation(Path("/workspace"),first,20)
            self.assertEqual(later["available_change_bytes"],-20480)
            self.assertEqual(later["elapsed_seconds"],10)
            self.assertIsNone(observer.storage_observation(Path("/workspace"),later,20)
                              ["available_change_bytes"])
            fs.f_blocks=120
            self.assertIsNone(observer.storage_observation(Path("/workspace"),later,30)
                              ["available_change_bytes"])
            fs.f_files=0
            self.assertIsNone(observer.storage_observation(Path("/workspace"),{},40)
                              ["available_inodes"])

    def test_capacity_telemetry_is_opt_in_not_progress_or_admission(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            index,publisher,worker=(root/name for name in ("index","pub","worker"))
            index.write_text('{"entries":{}}')
            publisher.write_text("VERIFIED_BENCHMARK_DATA_BRANCH "+"a"*40
                                 +"\nNEUTRAL_DATA_BRANCH_VERIFIED 2026-12-04T00:00:00Z\n")
            worker.write_text('READ_METRICS_QUEUE_PROGRESS {"queued":0,"pending_compute":0,"cached_awaiting_publication":0}\n')
            with patch.object(observer.os,"statvfs",side_effect=AssertionError("unexpected query")):
                plain=observer.collect(index,publisher,worker,{},0)
            with_capacity=observer.collect(index,publisher,worker,{},0,storage_path=root,
                storage_probe=lambda *args: {"status":"observed","available_bytes":0})
            self.assertEqual(with_capacity.pop("storage")["available_bytes"],0)
            self.assertEqual(with_capacity,plain)
            def fail(*args):
                raise OSError("unavailable")
            bad=observer.collect(index,publisher,worker,plain,1,storage_path=root,storage_probe=fail)
            self.assertEqual(bad["storage"]["status"],"unavailable")
            self.assertEqual(bad["warnings"],["storage_observation_unavailable"])
            self.assertEqual(bad["errors"],[])
            self.assertFalse(bad["backlog_attention_needed"])

    def test_invalid_capacity_counts_or_device_change_are_unavailable(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        fs=SimpleNamespace(f_frsize=4096,f_blocks=100,f_bfree=25,f_bavail=26,
                           f_files=0,f_ffree=0,f_favail=0)
        a,b=SimpleNamespace(st_dev=7),SimpleNamespace(st_dev=8)
        with patch.object(observer.os,"stat",return_value=a), \
             patch.object(observer.os,"statvfs",return_value=fs):
            with self.assertRaisesRegex(ValueError,"block counts"):
                observer.storage_observation(Path("/workspace"),{},0)
        with patch.object(observer.os,"stat",side_effect=[a,b]), \
             patch.object(observer.os,"statvfs",return_value=fs):
            with self.assertRaisesRegex(ValueError,"filesystem changed"):
                observer.storage_observation(Path("/workspace"),{},0)

    def test_memory_cgroup_deltas_and_resets(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "memory.current").write_text("100\n")
            (root / "memory.max").write_text("max\n")

            def events(kills):
                (root / "memory.events").write_text(
                    f"low 0\nhigh 0\nmax 10\noom 8\noom_kill {kills}\n")

            events(2)
            first = observer.memory_observation(root, {}, 10)
            self.assertIsNone(first["limit_bytes"])
            self.assertIsNone(first["event_deltas"])
            (root / "memory.max").write_text("90")
            events(5)
            second = observer.memory_observation(root, first, 20)
            self.assertEqual(second["current_bytes"], 100)
            self.assertEqual(second["limit_bytes"], 90)
            self.assertEqual(second["event_deltas"]["oom_kill"], 3)
            self.assertEqual(second["elapsed_seconds"], 10)
            self.assertIsNone(observer.memory_observation(root, second, 20)["event_deltas"])
            self.assertIsNone(observer.memory_observation(
                root, dict(second, inode=-1), 30)["event_deltas"])
            events(1)
            self.assertIsNone(observer.memory_observation(root, second, 30)["event_deltas"])
            (root / "memory.events").write_text("oom_kill 1\noom_kill 2\n")
            with self.assertRaisesRegex(ValueError, "duplicate"):
                observer.memory_observation(root, {}, 40)

    def test_memory_observation_is_optional_and_noncontrolling(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            index, publisher, worker = (root / name for name in ("index", "pub", "worker"))
            index.write_text('{"entries":{}}')
            publisher.write_text("VERIFIED_BENCHMARK_DATA_BRANCH " + "a" * 40
                                 + "\nNEUTRAL_DATA_BRANCH_VERIFIED 2026-12-04T00:00:00Z\n")
            worker.write_text('READ_METRICS_QUEUE_PROGRESS {"queued":0,"pending_compute":0,'
                              '"cached_awaiting_publication":0}\n')
            with patch.object(observer, "memory_observation",
                              side_effect=AssertionError("unexpected read")):
                plain = observer.collect(index, publisher, worker, {}, 0)
            with patch.object(observer, "memory_observation", return_value={
                    "status": "observed", "event_deltas": {"oom_kill": 2}}):
                result = observer.collect(index, publisher, worker, plain, 0,
                                          memory_cgroup=root)
            self.assertEqual(result["memory"]["event_deltas"]["oom_kill"], 2)
            self.assertEqual(result["warnings"], ["cgroup_oom_kills_observed"])
            self.assertEqual(result["backlog_attention_needed"], plain["backlog_attention_needed"])
            missing = observer.collect(index, publisher, worker, plain, 0, memory_cgroup=root)
            self.assertEqual(missing["memory"]["status"], "unavailable")
            self.assertEqual(missing["warnings"], ["memory_observation_unavailable"])
            self.assertEqual(missing["errors"], [])

    def test_version_collection_is_optional_and_distinguishes_blocked_from_retained(self):
        import os
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            index, publisher, worker, status = (root / name for name in
                                                ("index", "pub", "worker", "collection"))
            index.write_text('{"entries":{}}')
            publisher.write_text("VERIFIED_BENCHMARK_DATA_BRANCH " + "a" * 40
                                 + "\nNEUTRAL_DATA_BRANCH_VERIFIED 2026-12-04T00:00:00Z\n")
            worker.write_text('READ_METRICS_QUEUE_PROGRESS {"queued":0,"pending_compute":0,"cached_awaiting_publication":0}\n')
            plain = observer.collect(index, publisher, worker, {}, 1000)
            self.assertNotIn("version_collection", plain)
            status.write_text(json.dumps({"schema": "ivanka.assembler-bench.version-collection-status.v1",
                                          "requests": 176, "verified": 108,
                                          "error_total": 68, "blocked": 1, "errors": {}}))
            os.utime(status, (1000, 1000))
            observed = observer.collect(index, publisher, worker, plain, 1001,
                                        version_collection_path=status)
            self.assertEqual(observed["version_collection"], {
                "status": "observed", "updated_epoch": 1000, "age_seconds": 1,
                "requests": 176, "verified": 108, "error_total": 68, "blocked": 1,
                "retained_ready_errors": 67, "ready_requests": 175,
                "ready_high_water": 175,
                "registry_identity": [root.stat().st_dev, root.stat().st_ino],
                "last_new_ready_epoch": 1001, "no_new_ready_seconds": 0,
                "blocked_high_water": 1, "last_blocked_growth_epoch": 1001,
                "blocked_grew": False})
            self.assertEqual(observed["warnings"], ["version_collection_blocked"])
            self.assertFalse(observed["backlog_attention_needed"])
            self.assertFalse(observed["qualification_claim"])
            doc = json.loads(status.read_text())
            doc["blocked"] = 0
            status.write_text(json.dumps(doc))
            os.utime(status, (1000, 1000))
            retained = observer.collect(index, publisher, worker, plain, 1002,
                                        version_collection_path=status)
            self.assertEqual(retained["warnings"], [])
            stale = observer.collect(index, publisher, worker, plain, 1900,
                                     version_collection_path=status)
            self.assertEqual(stale["warnings"], ["version_collection_stale"])
            doc["verified"] = 107
            status.write_text(json.dumps(doc))
            invalid = observer.collect(index, publisher, worker, plain, 1003,
                                       version_collection_path=status)
            self.assertEqual(invalid["warnings"], ["version_collection_unavailable"])
            self.assertEqual(invalid["version_collection"]["status"], "unavailable")
            status.unlink()
            absent = observer.collect(index, publisher, worker, plain, 1004,
                                      version_collection_path=status)
            self.assertEqual(absent["warnings"], ["version_collection_unavailable"])
            self.assertEqual(absent["errors"], [])

    def test_collection_stage_totals_are_checked_without_copying_private_details(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            index,publisher,worker,status=(root/name for name in ("index","pub","worker","collection"))
            index.write_text('{"entries":{}}')
            publisher.write_text("VERIFIED_BENCHMARK_DATA_BRANCH " + "a"*40
                                 + "\nNEUTRAL_DATA_BRANCH_VERIFIED 2026-12-04T00:00:00Z\n")
            worker.write_text('READ_METRICS_QUEUE_PROGRESS {"queued":0,"pending_compute":0,'
                              '"cached_awaiting_publication":0}\n')
            stages={name:{"blocked":0,"retained_ready":0} for name in (
                "request","source_manifest","adapter","validation","ready_read","merge","ready_write")}
            stages["adapter"]={"blocked":1,"retained_ready":3}
            doc={"schema":"ivanka.assembler-bench.version-collection-status.v1",
                 "requests":5,"verified":1,"error_total":4,"blocked":1,
                 "error_stages":stages,"blocked_errors":{"private-request":{"reason":"private-path"}}}
            status.write_text(json.dumps(doc))
            result=observer.collect(index,publisher,worker,{},1000,version_collection_path=status)
            self.assertEqual(result["version_collection"]["error_stages"],stages)
            self.assertNotIn("private-request",json.dumps(result))
            self.assertNotIn("private-path",json.dumps(result))
            stages["adapter"]["retained_ready"]=2
            status.write_text(json.dumps(doc))
            invalid=observer.collect(index,publisher,worker,result,1001,version_collection_path=status)
            self.assertEqual(invalid["version_collection"]["status"],"observed")
            self.assertEqual(invalid["version_collection"]["error_stage_status"],"invalid")
            self.assertNotIn("error_stages",invalid["version_collection"])
            self.assertIn("version_collection_error_stages_invalid",invalid["warnings"])

    def test_collection_progress_clock_survives_fresh_but_blocked_cycles(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            index, publisher, worker, status = (root / name for name in
                                                ("index", "pub", "worker", "collection"))
            index.write_text('{"entries":{}}')
            publisher.write_text("VERIFIED_BENCHMARK_DATA_BRANCH " + "a" * 40
                                 + "\nNEUTRAL_DATA_BRANCH_VERIFIED 2026-12-04T00:00:00Z\n")
            worker.write_text('READ_METRICS_QUEUE_PROGRESS {"queued":0,"pending_compute":0,'
                              '"cached_awaiting_publication":0}\n')
            doc = {"schema": "ivanka.assembler-bench.version-collection-status.v1",
                   "requests": 10, "verified": 5, "error_total": 5, "blocked": 2}
            def observe(prior, now):
                status.write_text(json.dumps(doc))
                os.utime(status, (now, now))
                return observer.collect(index, publisher, worker, prior, now,
                                        version_collection_path=status)
            first = observe({}, 1000)
            self.assertEqual(first["version_collection"]["ready_requests"], 8)
            doc.update(requests=11, error_total=6, blocked=3)  # only new blocked request
            later = observe(first, 1901)
            self.assertIn("version_collection_no_new_ready_request", later["warnings"])
            self.assertNotIn("version_collection_stale", later["warnings"])
            status.unlink()
            unavailable = observer.collect(index, publisher, worker, later, 1902,
                                              version_collection_path=status)
            self.assertEqual(unavailable["version_collection"]["status"], "unavailable")
            restored = observe(unavailable, 1903)
            self.assertEqual(restored["version_collection"]["last_new_ready_epoch"], 1000)
            doc.update(verified=6, error_total=5, blocked=2)
            advanced = observe(restored, 1904)
            self.assertEqual(advanced["version_collection"]["ready_requests"], 9)
            self.assertEqual(advanced["version_collection"]["last_new_ready_epoch"], 1904)
            self.assertNotIn("version_collection_no_new_ready_request", advanced["warnings"])

    def test_new_blocked_request_is_distinct_from_a_steady_blocked_state(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            index, publisher, worker, status = (root / name for name in
                                                ("index", "pub", "worker", "collection"))
            index.write_text('{"entries":{}}')
            publisher.write_text("VERIFIED_BENCHMARK_DATA_BRANCH " + "a" * 40
                                 + "\nNEUTRAL_DATA_BRANCH_VERIFIED 2026-12-04T00:00:00Z\n")
            worker.write_text('READ_METRICS_QUEUE_PROGRESS {"queued":0,"pending_compute":0,'
                              '"cached_awaiting_publication":0}\n')
            doc = {"schema": "ivanka.assembler-bench.version-collection-status.v1",
                   "requests": 10, "verified": 5, "error_total": 5, "blocked": 2}
            def observe(prior, now):
                status.write_text(json.dumps(doc))
                os.utime(status, (now, now))
                return observer.collect(index, publisher, worker, prior, now,
                                        version_collection_path=status)
            # The first cycle establishes a baseline: an already blocked
            # request is visible through version_collection_blocked only.
            first = observe({}, 1000)
            self.assertEqual(first["version_collection"]["blocked_high_water"], 2)
            self.assertFalse(first["version_collection"]["blocked_grew"])
            self.assertEqual(first["warnings"], ["version_collection_blocked"])
            steady = observe(first, 1001)
            self.assertFalse(steady["version_collection"]["blocked_grew"])
            self.assertNotIn("version_collection_blocked_grew", steady["warnings"])
            # A request that newly becomes blocked must not be hidden behind
            # the permanently present warning for the documented block.
            doc.update(requests=11, error_total=6, blocked=3)
            grew = observe(steady, 1002)
            self.assertTrue(grew["version_collection"]["blocked_grew"])
            self.assertEqual(grew["version_collection"]["blocked_high_water"], 3)
            self.assertEqual(grew["version_collection"]["last_blocked_growth_epoch"], 1002)
            self.assertIn("version_collection_blocked_grew", grew["warnings"])
            # Recovery keeps the high-water mark; re-blocking the same count
            # is not new evidence, and a fresh count above it is.
            doc.update(blocked=1)
            recovered = observe(grew, 1003)
            self.assertFalse(recovered["version_collection"]["blocked_grew"])
            self.assertEqual(recovered["version_collection"]["blocked_high_water"], 3)
            doc.update(blocked=3)
            again = observe(recovered, 1004)
            self.assertFalse(again["version_collection"]["blocked_grew"])
            doc.update(requests=12, error_total=7, blocked=4)
            regrown = observe(again, 1005)
            self.assertTrue(regrown["version_collection"]["blocked_grew"])
            self.assertEqual(regrown["version_collection"]["blocked_high_water"], 4)
            # A transient unreadable cycle must not discard the baseline and
            # silently re-baseline the next larger count.
            status.unlink()
            unavailable = observer.collect(index, publisher, worker, regrown, 1006,
                                           version_collection_path=status)
            self.assertEqual(unavailable["version_collection"]["status"], "unavailable")
            doc.update(requests=13, error_total=8, blocked=5)
            restored = observe(unavailable, 1007)
            self.assertTrue(restored["version_collection"]["blocked_grew"])
            self.assertEqual(restored["version_collection"]["blocked_high_water"], 5)
            # A corrupt negative prior cannot fabricate growth.
            corrupt = observer.version_collection_observation(
                status, 1008,
                {"registry_identity": restored["version_collection"]["registry_identity"],
                 "blocked_high_water": -1})
            self.assertFalse(corrupt["blocked_grew"])
            self.assertEqual(corrupt["blocked_high_water"], 5)

    def test_status_write_is_atomic_and_failed_flush_preserves_prior(self):
        import errno
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            path=root/"status.json"
            path.write_text('{"prior":true}\n')
            path.chmod(0o640)
            before=path.read_bytes()
            with patch.object(observer.os,"fsync",side_effect=OSError(errno.ENOSPC,"full")):
                with self.assertRaises(OSError):
                    observer.write_status(path,{"new":True})
            self.assertEqual(path.read_bytes(),before)
            self.assertEqual(list(root.iterdir()),[path])
            with patch.object(observer.os,"replace",side_effect=OSError(errno.EDQUOT,"quota")):
                with self.assertRaises(OSError):
                    observer.write_status(path,{"new":True})
            self.assertEqual(path.read_bytes(),before)
            self.assertEqual(list(root.iterdir()),[path])
            observer.write_status(path,{"new":True})
            self.assertEqual(json.loads(path.read_bytes()),{"new":True})
            self.assertEqual(path.stat().st_mode&0o777,0o640)
            self.assertEqual(list(root.iterdir()),[path])

    def test_status_write_refuses_symlink_and_nonfinite_json(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            target=root/"target"
            target.write_text("unchanged")
            link=root/"status"
            link.symlink_to(target)
            with self.assertRaisesRegex(ValueError,"not a regular file"):
                observer.write_status(link,{"new":True})
            self.assertEqual(target.read_text(),"unchanged")
            link.unlink()
            with self.assertRaises(ValueError):
                observer.write_status(link,{"bad":float("nan")})
            self.assertFalse(link.exists())

    def test_once_reports_actual_write_error_and_exits_unsuccessfully(self):
        import contextlib
        import errno
        import io
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            args=["observer","--index",str(root/"index"),"--publisher",str(root/"pub"),
                  "--worker",str(root/"worker"),"--status",str(root/"status"),"--once"]
            output=io.StringIO()
            with patch.object(observer.sys,"argv",args), \
                 patch.object(observer,"collect",return_value={"observed_epoch":1}), \
                 patch.object(observer,"write_status",side_effect=OSError(errno.ENOSPC,"full")), \
                 contextlib.redirect_stdout(output):
                with self.assertRaises(OSError):
                    observer.main()
            self.assertEqual(output.getvalue().split(" ",1)[0],"OBSERVER_STATUS_WRITE_FAILED")
            self.assertEqual(json.loads(output.getvalue().split(" ",1)[1]),{
                "observed_epoch":1,"error_type":"OSError","errno":errno.ENOSPC})
            self.assertFalse((root/"status").exists())

    @staticmethod
    def cycle_record(**changes):
        record = {
            "finished_at_utc": "2026-12-12T17:20:03Z", "returncode": 0,
            "signal": None, "signal_name": None, "elapsed_seconds": 12.5,
            "outcome": "success", "last_log_marker": "NEUTRAL_DATA_BRANCH_VERIFIED",
            "memory_before": {"events": {"oom_kill": 4}},
            "memory_after": {"events": {"oom_kill": 4}},
            "oom_kill_delta": 0,
        }
        record.update(changes)
        return record

    def cycle_status(self, path, cycles, updated):
        path.write_text(json.dumps({
            "schema": "ivanka.publisher-cycle-status.v1",
            "updated_at_utc": "2026-12-12T17:20:03Z", "cycles": cycles}))
        os.utime(path, (updated, updated))

    def test_publisher_cycle_oom_is_durable_and_attributed(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            index, publisher, worker = (root / name for name in ("index", "pub", "worker"))
            status = root / "publisher-cycle-status.json"
            index.write_text('{"entries":{}}')
            publisher.write_text("VERIFIED_BENCHMARK_DATA_BRANCH " + "a" * 40
                                 + "\nNEUTRAL_DATA_BRANCH_VERIFIED 2026-12-04T00:00:00Z\n")
            worker.write_text('READ_METRICS_QUEUE_PROGRESS {"queued":0,"pending_compute":0,'
                              '"cached_awaiting_publication":0}\n')
            self.cycle_status(status, [self.cycle_record()], 1000)
            first = observer.collect(index, publisher, worker, {}, 1000,
                                     publisher_cycle_status_path=status)
            self.assertEqual(first["publisher_cycles"]["last"]["outcome"], "success")
            self.assertEqual(first["warnings"], [])
            self.assertFalse(first["backlog_attention_needed"])
            self.cycle_status(status, [
                self.cycle_record(),
                self.cycle_record(returncode=137, signal=9, signal_name="SIGKILL",
                                  outcome="killed", oom_kill_delta=3,
                                  last_log_marker="PX_COHORT_INGEST")], 1100)
            killed = observer.collect(index, publisher, worker, first, 1101,
                                      publisher_cycle_status_path=status)
            cycles = killed["publisher_cycles"]
            self.assertEqual((cycles["last"]["signal_name"],
                              cycles["last"]["oom_kill_delta"],
                              cycles["last"]["last_log_marker"]),
                             ("SIGKILL", 3, "PX_COHORT_INGEST"))
            self.assertEqual((cycles["consecutive_failures"],
                              cycles["consecutive_kills"],
                              cycles["oom_kills_in_history"]), (1, 1, 3))
            self.assertIn("publisher_cycle_oom_killed", killed["warnings"])
            self.assertTrue(killed["backlog_attention_needed"])
            # A kill without readable cgroup attribution is still a kill.
            self.cycle_status(status, [self.cycle_record(
                returncode=137, signal=9, signal_name="SIGKILL",
                outcome="killed", oom_kill_delta=None)], 1200)
            unattributed = observer.collect(index, publisher, worker, killed, 1201,
                                            publisher_cycle_status_path=status)
            self.assertIn("publisher_cycle_killed", unattributed["warnings"])
            self.assertNotIn("publisher_cycle_oom_killed", unattributed["warnings"])
            # A plain failure is distinct from a signal.
            self.cycle_status(status, [self.cycle_record(
                returncode=1, outcome="failure")], 1300)
            failed = observer.collect(index, publisher, worker, unattributed, 1301,
                                      publisher_cycle_status_path=status)
            self.assertIn("publisher_cycle_failed", failed["warnings"])
            # A later success clears the warning; the history stays readable.
            self.cycle_status(status, [self.cycle_record(
                returncode=137, signal=9, signal_name="SIGKILL",
                outcome="killed", oom_kill_delta=2), self.cycle_record()], 1400)
            recovered = observer.collect(index, publisher, worker, failed, 1401,
                                         publisher_cycle_status_path=status)
            self.assertEqual(recovered["publisher_cycles"]["consecutive_failures"], 0)
            self.assertEqual(recovered["publisher_cycles"]["oom_kills_in_history"], 2)
            self.assertNotIn("publisher_cycle_oom_killed", recovered["warnings"])
            self.assertFalse(recovered["backlog_attention_needed"])
            # The status is atomically replaced; a stale one names its age.
            stale = observer.collect(index, publisher, worker, recovered,
                                     1401 + observer.PUBLICATION_STALE,
                                     publisher_cycle_status_path=status)
            self.assertIn("publisher_cycle_status_stale", stale["warnings"])
            self.assertTrue(stale["backlog_attention_needed"])

    def test_publisher_cycle_status_validation_is_bounded_and_fail_visible(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            index, publisher, worker, status = (root / name for name in
                                                ("index", "pub", "worker", "status"))
            index.write_text('{"entries":{}}')
            publisher.write_text("VERIFIED_BENCHMARK_DATA_BRANCH " + "a" * 40
                                 + "\nNEUTRAL_DATA_BRANCH_VERIFIED 2026-12-04T00:00:00Z\n")
            worker.write_text('READ_METRICS_QUEUE_PROGRESS {"queued":0,"pending_compute":0,'
                              '"cached_awaiting_publication":0}\n')
            schema = "ivanka.publisher-cycle-status.v1"
            for document in ([], {}, {"schema": "other", "cycles": [self.cycle_record()]},
                             {"schema": schema, "cycles": []},
                             {"schema": schema, "cycles": ["row"]},
                             {"schema": schema, "cycles": [{}]}):
                status.write_text(json.dumps(document))
                with self.subTest(document=document), self.assertRaises(ValueError):
                    observer.publisher_cycles(status, 0)
            for field, value in (
                    ("returncode", True), ("signal", "9"), ("signal_name", 9),
                    ("outcome", "unknown"), ("elapsed_seconds", -1),
                    ("elapsed_seconds", float("nan")), ("oom_kill_delta", -1),
                    ("oom_kill_delta", True), ("last_log_marker", 5)):
                status.write_text(json.dumps({"schema": schema,
                    "cycles": [self.cycle_record(**{field: value})]}))
                with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                    observer.publisher_cycles(status, 0)
            # The durable status itself stays bounded: marker and history.
            status.write_text(json.dumps({"schema": schema, "cycles": [
                self.cycle_record(last_log_marker="x" * 500)
                for _ in range(30)]}))
            observed = observer.publisher_cycles(status, 0)
            self.assertEqual(observed["cycles_recorded"],
                             observer.PUBLISHER_CYCLE_HISTORY)
            self.assertEqual(observed["last"]["last_log_marker"],
                             "x" * observer.CYCLE_MARKER_CHARS)
            self.assertEqual(set(observed["last"]), {
                "finished_at_utc", "returncode", "signal", "signal_name", "outcome",
                "elapsed_seconds", "oom_kill_delta", "last_log_marker"})
            # A missing or corrupt document is an explicit unavailable
            # observation, never a silently healthy publisher.
            status.write_text("[]")
            report = observer.collect(index, publisher, worker, {}, 0,
                                      publisher_cycle_status_path=status)
            self.assertEqual(report["publisher_cycles"]["status"], "unavailable")
            self.assertIn("publisher_cycle_status_unavailable", report["warnings"])
            self.assertTrue(report["backlog_attention_needed"])
            status.unlink()
            absent = observer.collect(index, publisher, worker, report, 1,
                                      publisher_cycle_status_path=status)
            self.assertIn("publisher_cycle_status_unavailable", absent["warnings"])
            self.assertEqual(absent["errors"], [])


if __name__ == "__main__":
    unittest.main()
