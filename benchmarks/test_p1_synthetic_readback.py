"""Resumption uses exact source/image receipts, never a cross-version union."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from benchmarks.expanded import p1_synthetic_readback as r
from benchmarks.expanded.p1_full464_controller import input_fingerprint

SOURCE = "a"*40
IMAGE = "b"*64
FROZEN = "c"*64
CASE = "clonal-s000"


def write(path, value):
    path.write_text(json.dumps(value) + "\n")


def hash_file(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class ReadbackTests(unittest.TestCase):
    def test_non_evaluating_summary_preserves_sealed_legacy_revision(self):
        # Lane receipts are exact documents, not just score matrices.
        # Deriving hybrid metrics later must not change their legacy identity.
        roster = [{"id": f"case-{i}", "sha256": {}} for i in range(464)]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with (patch.object(r, "sha256", return_value=r.PINS["cohort.json"]),
                  patch.object(r, "read", return_value={"cases": roster}),
                  patch.object(r, "load_frozen", return_value=({}, FROZEN)),
                  patch.object(r, "sample_progress", return_value={}) as progress):
                _, old = r.collect([], SOURCE, IMAGE, data=root, evaluate=False)
                self.assertEqual(old["alignment_revision"], "covered_unweighted_p1_v1")
                self.assertFalse(progress.call_args.kwargs["project"])
                _, historical = r.collect([], SOURCE, IMAGE, data=root,
                                          evaluate=False, historical_covered=True)
                self.assertEqual(historical["alignment_revision"], "historical_covered")
                _, active = r.collect([], SOURCE, IMAGE, data=root)
                self.assertEqual(active["alignment_revision"], "hybrid_raw_multitruth_final_v1")
                self.assertTrue(progress.call_args.kwargs["project"])

    def test_exact_prefix_mixed_image_and_summary_drift(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = {"candidate_source_commit": SOURCE, "candidate_image": IMAGE,
                        "candidate_image_contract": {"image_digest": IMAGE},
                        "truth_used_at_assembly_time": False,
                        "shared_px_boundary": {"shared": True},
                        "explicit_case_list": [CASE, "clonal-s001"]}
            write(root / "prepared_manifest.json", manifest)
            row = {"case_id": CASE}
            write(root / "results.jsonl", row)
            self.assertEqual(r.validate_batch(root, SOURCE, IMAGE,
                             manifest["explicit_case_list"], FROZEN), [row])
            with self.assertRaises(ValueError):
                r.validate_batch(root, SOURCE, "d"*64,
                                 manifest["explicit_case_list"], FROZEN)
            write(root / "summary.json", {
                "prepared_manifest_sha256": hash_file(root / "prepared_manifest.json"),
                "frozen_results_sha256": FROZEN, "cases_completed": [CASE]})
            self.assertEqual(len(r.validate_batch(root, SOURCE, IMAGE,
                             manifest["explicit_case_list"], FROZEN)), 1)
            write(root / "results.jsonl", {"case_id": "clonal-s001"})
            with self.assertRaises(ValueError):
                r.validate_batch(root, SOURCE, IMAGE,
                                 manifest["explicit_case_list"], FROZEN)

    def test_qualification_requires_completed_batch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            manifest = {"candidate_source_commit": SOURCE, "candidate_image": IMAGE,
                        "candidate_image_contract": {"image_digest": IMAGE},
                        "truth_used_at_assembly_time": False,
                        "shared_px_boundary": {"shared": True},
                        "explicit_case_list": [CASE]}
            write(root / "prepared_manifest.json", manifest)
            row = {"case_id": CASE}
            write(root / "results.jsonl", row)
            args = (root, SOURCE, IMAGE, [CASE], FROZEN)
            self.assertEqual(r.validate_batch(*args), [row])
            with self.assertRaisesRegex(ValueError, "sealed batch"):
                r.validate_batch(*args, require_sealed=True)
            summary = {"prepared_manifest_sha256": hash_file(root / "prepared_manifest.json"),
                       "frozen_results_sha256": FROZEN, "cases_completed": [CASE],
                       "cases_selected": [CASE], "spawned": True}
            write(root / "summary.json", summary)
            self.assertEqual(r.validate_batch(*args, require_sealed=True), [row])
            for changes in ({"spawned": False}, {"cases_selected": []}):
                write(root / "summary.json", {**summary, **changes})
                with self.assertRaisesRegex(ValueError, "completed batch"):
                    r.validate_batch(*args, require_sealed=True)

    def test_qualification_command_binds_mounts(self):
        from benchmarks.expanded.p1_bounded_pilot_runner import build_command
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            timer = root / "timer.py"
            timer.write_text("# fixture timer")
            name = "ivanka-p1-pilot-test"
            args = build_command(root / "case", root / "result", IMAGE, timer, name,
                                 root / "cidfile", threads=10)
            result = {"argv": args, "container_name": name}
            pins = {**r.PINS, "inside_container_timing.py": hash_file(timer)}
            with patch.object(r, "DEFAULT_TIMER", str(timer)), patch.object(r, "PINS", pins):
                r.verify_terminal_command(result, root / "case", root / "result", IMAGE)
                for suffix in (":/reads:ro", ":/results:rw"):
                    altered = [str(root / "other") + suffix if x.endswith(suffix) else x
                               for x in args]
                    with self.assertRaisesRegex(ValueError, "bound integrated invocation"):
                        r.verify_terminal_command({**result, "argv": altered}, root / "case",
                                                  root / "result", IMAGE)

    def test_terminal_score_and_ram_bound_to_actual_guard(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = root / "data"
            folder = root / CASE
            folder.mkdir()
            case = data / CASE
            (case / "reads").mkdir(parents=True)
            for n in ("R1", "R2"):
                (case / "reads" / (n+".fastq.gz")).write_bytes(n.encode())
            (case / "hidden-truth").mkdir()
            (case / "hidden-truth/haplotypes.fasta").write_text(">t\nACGT\n")
            hashes = {p: hash_file(case / p) for p in
                      ("reads/R1.fastq.gz", "reads/R2.fastq.gz",
                       "hidden-truth/haplotypes.fasta")}
            write(case / "manifest.json", {"sha256": hashes,
                  "hidden_truth_file": "hidden-truth/haplotypes.fasta"})
            argv = ["podman", "-v", "/in:/reads:ro", "-v", "/out:/results:rw",
                    "-v", "/timer:/ivanka-timer.py:ro", IMAGE,
                    "/reads/R1.fastq.gz", "/reads/R2.fastq.gz"]
            write(folder / "argv.json", argv)
            (folder / "podman.log").write_text("fixture")
            measurement = {"score": 10000, "source": {"per_truth": {"truth_0": {}},
                           "conseq_csv_sha256": "d"*64}}
            result = {"sha256": IMAGE, "truth_used_at_assembly_time": False,
                      "source_hashes": {**hashes, "image_id": IMAGE,
                          "argv.json": hash_file(folder / "argv.json"),
                          "podman.log": hash_file(folder / "podman.log")},
                      "argv": argv, "status": "success", "score": 10000,
                      "score_origin": r.MULTITRUTH_SCORE_ORIGIN, "container_dead": True,
                      "per_truth": measurement["source"]["per_truth"],
                      "final_dominant": measurement["source"],
                      "peak_sampled_rss_bytes": 100,
                      "rss_sample_scope": "whole_container_process_tree"}
            row = {"case_id": CASE, "candidate_source_commit": SOURCE,
                   "candidate_image": IMAGE, "case_hashes": hashes,
                   "input_sha256": input_fingerprint(hashes), "result": result,
                   "guard": {"status": "completed", "peak_rss": 100,
                             "rss_sample_scope": "whole_container_process_tree",
                             "teardown": {"cid": "e"*64, "fresh_absence_check": True,
                                          "container_removed": True}}}
            write(folder / "case.json", row)
            with patch.object(r, "evaluate_final_alignment", return_value=measurement):
                self.assertEqual(r.verify_row(root, row, SOURCE, IMAGE, data, hashes)
                                 ["ram_origin"], r.RAM_ORIGIN)
                from benchmarks.retained_artifacts import seal_terminal_evidence
                with patch.object(r, "verify_terminal_command"):
                    with self.assertRaisesRegex(ValueError, "not sealed"):
                        r.verify_row(root, row, SOURCE, IMAGE, data, hashes, require_sealed=True)
                    evidence = {"candidate": result, "guard": row["guard"],
                                "case_sha256": hash_file(folder / "case.json"),
                                "metrics": {"outputs": {"conseq.csv": {"sha256": "d"*64}}}}
                    target, sidecar = seal_terminal_evidence(folder, evidence, result["source_hashes"])
                    self.assertEqual(r.verify_row(root, row, SOURCE, IMAGE, data, hashes,
                                                 require_sealed=True)["ram_origin"], r.RAM_ORIGIN)
                    seal = json.loads(target.read_text())
                    for changed in ({**seal, "sealed": False},
                                    {**seal, "source_hashes": {"image_id": "f"*64}},
                                    {**seal, "metrics": {"outputs": {"conseq.csv": {"sha256": "f"*64}}}}):
                        write(target, changed)
                        sidecar.write_text(hash_file(target) + "\n")
                        with self.assertRaises(ValueError):
                            r.verify_row(root, row, SOURCE, IMAGE, data, hashes, require_sealed=True)
                    target.unlink()
                    sidecar.unlink()
                result["ram_origin"] = r.RAM_ORIGIN
                row["guard"]["peak_rss"] = 99
                write(folder / "case.json", row)
                with self.assertRaises(ValueError):
                    r.verify_row(root, row, SOURCE, IMAGE, data, hashes)
                row["guard"]["peak_rss"] = 100
                result["score"] = 9999
                write(folder / "case.json", row)
                with self.assertRaises(ValueError):
                    r.verify_row(root, row, SOURCE, IMAGE, data, hashes)
            result.update(status="failed", score=None, error="no assembly")
            write(folder / "case.json", row)
            self.assertEqual(r.verify_row(root, row, SOURCE, IMAGE, data, hashes)["status"], "failed")
            result.pop("ram_origin", None)
            # A genuine post-spawn watchdog withdrawal has exact CID
            # teardown evidence and must be read as a failed terminal.
            result.update(error="watchdog_failed", guard_error="watchdog_failed",
                          guard_result={"cid": "e"*64, "teardown": row["guard"]["teardown"]})
            row["guard"]["status"] = "fail_closed"
            write(folder / "case.json", row)
            self.assertIsNone(r.prelaunch_refusal(root, row, SOURCE, IMAGE, data, hashes))
            self.assertEqual(r.verify_row(root, row, SOURCE, IMAGE, data, hashes)["status"], "failed")
            result["guard_result"]["cid"] = "f"*64
            write(folder / "case.json", row)
            with self.assertRaises(ValueError):
                r.prelaunch_refusal(root, row, SOURCE, IMAGE, data, hashes)
            # A watchdog unavailability withdrawal with the same exact CID
            # teardown proof is likewise a started-container terminal failure;
            # without the matching CID it stays an ambiguous refusal.
            result.update(error="watchdog_unavailable", guard_error="watchdog_unavailable")
            result["guard_result"]["cid"] = "e"*64
            write(folder / "case.json", row)
            self.assertIsNone(r.prelaunch_refusal(root, row, SOURCE, IMAGE, data, hashes))
            self.assertEqual(r.verify_row(root, row, SOURCE, IMAGE, data, hashes)["status"], "failed")
            result["guard_result"]["cid"] = "f"*64
            write(folder / "case.json", row)
            with self.assertRaises(ValueError):
                r.prelaunch_refusal(root, row, SOURCE, IMAGE, data, hashes)


    def test_prelaunch_refusal_is_not_a_terminal_measurement(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / CASE
            folder.mkdir()
            data = root / "data"
            case = data / CASE
            (case / "reads").mkdir(parents=True)
            (case / "hidden-truth").mkdir()
            for name in ("reads/R1.fastq.gz", "reads/R2.fastq.gz",
                         "hidden-truth/haplotypes.fasta"):
                (case / name).write_text("fixture")
            hashes = {name: hash_file(case / name) for name in (
                "reads/R1.fastq.gz", "reads/R2.fastq.gz",
                "hidden-truth/haplotypes.fasta")}
            write(case / "manifest.json", {"sha256": hashes})
            (folder / "bad_cycles.csv").write_text("fixture")
            result = {"sha256": IMAGE, "truth_used_at_assembly_time": False,
                      "source_hashes": {**hashes, "image_id": IMAGE,
                          "bad_cycles.csv": hash_file(folder / "bad_cycles.csv")},
                      "status": "failed", "error": "watchdog_failed",
                      "guard_error": "watchdog_failed", "argv": [],
                      "score": None, "per_truth": {}, "exit_code": None,
                      "guard_result": None, "guard_teardown_error": None}
            guard = {"status": "fail_closed",
                     "heartbeat": "guard_owned_real_emitter",
                     **{k: None for k in ("lease", "deadline_utc", "teardown",
                         "peak_rss", "rss_sample_scope", "kernel_enforcement",
                         "stop_retired_by")}}
            row = {"case_id": CASE, "candidate_source_commit": SOURCE,
                   "candidate_image": IMAGE, "case_hashes": hashes,
                   "input_sha256": input_fingerprint(hashes),
                   "result": result, "guard": guard}
            write(folder / "case.json", row)
            verify = lambda: r.prelaunch_refusal(root, row, SOURCE, IMAGE, data, hashes)
            self.assertEqual(verify()["reason"], "watchdog_failed_prelaunch")
            result.update(error="stop_owner_unauthorized", guard_error="stop_owner_unauthorized")
            write(folder / "case.json", row)
            self.assertEqual(verify()["reason"], "stop_owner_unauthorized_prelaunch")
            result.update(error="parallel_spawn_authority_unavailable",
                          guard_error="parallel_spawn_authority_unavailable")
            write(folder / "case.json", row)
            self.assertEqual(verify()["reason"], "parallel_spawn_authority_unavailable_prelaunch")
            # Observed bridge R179 shape: pre-spawn watchdog binding failure
            # with no command, CID, lease or teardown. A verified no-spawn
            # refusal, never a measurement.
            result.update(error="binding_unavailable",
                          guard_error="binding_unavailable")
            write(folder / "case.json", row)
            self.assertEqual(verify()["reason"], "binding_unavailable_prelaunch")
            for key, value in (("argv", ["podman"]), ("exit_code", 1),
                               ("peak_sampled_rss_bytes", 100),
                               ("guard_result", {"status": "failed"})):
                old = result.get(key)
                result[key] = value
                write(folder / "case.json", row)
                with self.assertRaises(ValueError):
                    verify()
                result[key] = old
            # A spawn failure is a refusal only with the harness's explicit
            # no-CID startup-abort evidence; a bare spawn_failed stays
            # unproven and must never be skipped as a refusal.
            result.update(error="spawn_failed", guard_error="spawn_failed",
                          guard_result=None)
            write(folder / "case.json", row)
            self.assertIsNone(verify())
            abort = {"event": "startup_abort", "reason": "spawn_failed",
                     "lease_state": "active_unreleased", "late_cid": "absent",
                     "late_cid_after_reap": "absent"}
            result["guard_result"] = {"startup_abort": abort}
            write(folder / "case.json", row)
            self.assertEqual(verify()["reason"], "spawn_failed_prelaunch")
            # CaseExecution sets the command before Popen; a launcher may
            # raise before the cidfile appears. Both absent CID reads do
            # not identify that as a pre-command refusal.
            result["argv"] = ["podman", "run"]
            write(folder / "case.json", row)
            self.assertIsNone(verify())
            result["argv"] = []
            write(folder / "case.json", row)
            (folder / "podman.log").touch()
            with self.assertRaisesRegex(ValueError, "ambiguous admission refusal"):
                verify()
            (folder / "podman.log").unlink()
            for change in ({"cid": "e" * 64}, {"teardown": {"cid": "e" * 64}},
                           {"late_cid": "cidfile_unavailable"},
                           {"launcher_teardown_error": "launcher_identity_lost"},
                           {"late_cid_after_reap": "cid_mismatch"}):
                result["guard_result"] = {"startup_abort": {**abort, **change}}
                write(folder / "case.json", row)
                self.assertIsNone(verify())
            result["guard_result"] = None
            result.update(error="binding_unavailable",
                          guard_error="binding_unavailable")
            write(folder / "case.json", row)
            guard["lease"] = "started"
            write(folder / "case.json", row)
            with self.assertRaises(ValueError):
                verify()
            guard["lease"] = None
            write(folder / "case.json", row)
            (folder / "podman.log").write_text("started")
            with self.assertRaises(ValueError):
                verify()
            (folder / "podman.log").unlink()
            (folder / "bad_cycles.csv").write_text("changed")
            with self.assertRaises(ValueError):
                verify()


class ProgressTests(unittest.TestCase):
    def arm(self, score=9000, peak=100):
        arm = {"status": "success", "score": score,
               "score_origin": "micall_final_max_abundant_truths_balanced_v2",
               "per_truth": {"truth_0": {
                   "score": score/100, "length": 100,
                   "fraction": score/10000, "truth_sha256": "f"*64,
                   "nominal_abundance": 1.0}}}
        from benchmarks.weighted_alignment import EVIDENCE, ESTIMATOR
        arm[EVIDENCE] = dict(method=ESTIMATOR, raw_reads=1000, unmapped_reads=100,
                             total_q15_depth=1000, low_q15_depth=0,
                             **{k: "a"*64 for k in ("image_sha256", "input_sha256", "conseq_sha256", "nuc_sha256", "remap_counts_sha256")})
        if peak is not None:
            arm.update(peak_sampled_rss_bytes=peak, ram_origin=r.RAM_ORIGIN)
        return arm

    def row(self, name, candidate, rivals):
        return {"id": name, "family": "fixture",
                "results": {"ivanka": candidate, **rivals}}

    def test_progress_is_not_a_cohort_pass_and_defers_incomplete_ram(self):
        good = {tool: self.arm() for tool in r.BASELINES}
        incomplete = {**good, "iva": self.arm(peak=None)}
        failed = {"status":"failed", "score":None}
        rows = [
            self.row("a", self.arm(), good),
            self.row("b", self.arm(peak=1000), incomplete),
            self.row("c", self.arm(score=7000), good),
            self.row("d", failed, good),
            self.row("e", failed, {}),
            self.row("f", self.arm(), {}),
        ]
        out = r.sample_progress(rows)
        self.assertEqual(out["counts"], {
            "pass_available_bounds":2, "fail_available_bounds":2,
            "unresolved_all_failed":1, "unresolved_no_rivals":1, "unresolved_alignment_unavailable":0})
        self.assertEqual(out["complete_ram_rows"], 2)
        self.assertEqual(out["paired_observation_counts"]["iva"],
                         {"alignment":3, "ram":2})
        self.assertEqual(out["cases"][1]["errors"], [])
        self.assertIn("c:ivanka_below_90pct_best_competitor", out["cases"][2]["errors"])
        self.assertFalse(out["cases"][1]["complete_ram"])
        self.assertNotIn("pass", out)

    def test_complete_ram_numeric_failure_is_not_deferred(self):
        row = self.row("g", self.arm(peak=200),
                       {tool:self.arm() for tool in r.BASELINES})
        out = r.sample_progress([row])
        self.assertEqual(out["counts"]["fail_available_bounds"],1)
        self.assertIn("g:ivanka_below_70pct_best_ram_efficiency",
                      out["cases"][0]["errors"])
