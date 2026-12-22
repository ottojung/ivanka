"""Adopted records must still be supported by their own cited report."""
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from benchmarks.assembler_bench import read_metrics_archive_publication as archive
from benchmarks.qualification_dsl import Panel
from benchmarks.work_retained_rival_refresh import (
    REPEAT_METHOD,
    historical_counter_records,
    historical_candidate_counter_records,
    historical_ram_records,
    partition_missing_candidate_sources,
    input_claims,
    reconcile_superseded,
    resource_contract_failure_records,
    revalidate_records,
    terminal_failure_records,
)


class RetainedRivalRefresh(unittest.TestCase):
    def counter_fixture(self):
        source = {"receipt_file_sha256": "a"*64, "image_sha256": "b"*64}
        historical = {"kind": "frozen_original"}
        base = {"source": source, "archive": historical}
        row = {"alias": "R001", "score": {"iva": 1}, archive.KEY: {"iva": base}}
        run = {"samples": [row]}
        obs = {"sample": "R001", "tool": "iva", "source": source,
               "archive": historical, "terminal_receipt_sha256": "a"*64,
               "status": "historical_no_counter_capture", "counter_fields": []}
        record = {"kind": "resolution_batch", "metric": "retired_instructions",
                  "reason": "historical_unrecoverable", "evidence": "counter",
                  "members": [{"sample": "R001", "tool": "iva"}]}
        report = {"scope": "original_six_successful_frozen_rivals",
                  "qualification_claim": False, "resource_observer_counter_fields": 0,
                  "observations": [obs], "proposed_records": [record]}
        return run, report, record

    def test_counter_non_capture_is_source_bound(self):
        run, report, record = self.counter_fixture()
        with patch("benchmarks.work_retained_rival_refresh.manifest",return_value={"real": run}), \
                patch("benchmarks.work_retained_rival_refresh.archive.validate_row"):
            self.assertEqual(historical_counter_records({}, report, "counter"), [record])
            for field, value in (("terminal_receipt_sha256", "c"*64),
                                 ("counter_fields", ["instructions"]),
                                 ("status", "measured")):
                bad = copy.deepcopy(report)
                bad["observations"][0][field] = value
                with self.subTest(field=field), self.assertRaises(ValueError):
                    historical_counter_records({}, bad, "counter")
            bad = copy.deepcopy(report)
            bad["proposed_records"][0]["members"].append({"sample": "R001","tool": "iva"})
            with self.assertRaises(ValueError):
                historical_counter_records({}, bad, "counter")
            run["samples"][0]["failures"] = ["iva"]
            with self.assertRaises(ValueError):
                historical_counter_records({}, report, "counter")

    def counter_pair(self):
        source = {"receipt_file_sha256": "a"*64, "image_sha256": "b"*64}
        historical = {"kind": "frozen_original"}
        base = {"source": source, "archive": historical}
        aliases = ("H001", "H002")
        rows = [{"alias": a, "score": {"iva": 1}, archive.KEY: {"iva": base}}
                for a in aliases]
        run = {"samples": rows}
        obs = [{"sample": a, "tool": "iva", "source": source, "archive": historical,
                "terminal_receipt_sha256": "a"*64,
                "status": "historical_no_counter_capture", "counter_fields": []}
               for a in aliases]
        record = {"kind": "resolution_batch", "metric": "retired_instructions",
                  "reason": "historical_unrecoverable", "evidence": "counter",
                  "members": [{"sample": a, "tool": "iva"} for a in aliases]}
        report = {"scope": "original_six_successful_frozen_rivals",
                  "qualification_claim": False, "resource_observer_counter_fields": 0,
                  "observations": obs, "proposed_records": [record]}
        panel = Panel.parse({"physical": [], "synthetic": list(aliases), "rows": [
            {"id": "H001", "arms": {"iva": {"status": "success",
                                           "metrics": {"retired_instructions": 10}}}},
            {"id": "H002", "arms": {"iva": {"status": "success"}}}]})
        return run, report, record, panel

    def test_replaced_parent_batch_member_is_not_revalidated(self):
        run, report, record, panel = self.counter_pair()
        cohort = {"H001": "c"*64}
        kept = {**record, "members": [{"sample": "H002", "tool": "iva"}]}
        with patch("benchmarks.work_retained_rival_refresh.manifest",
                   return_value={"synthetic": run}), \
                patch("benchmarks.work_retained_rival_refresh.archive.validate_row"):
            self.assertEqual(revalidate_records({}, [kept], aligner_sha="a"*64,
                             aligner_version="test", reader=lambda _: report,
                             panel=panel, cohort=cohort),
                             {"retired_instructions": 1})
            with self.assertRaisesRegex(ValueError, "historical counter resolution changed"):
                revalidate_records({}, [record], aligner_sha="a"*64,
                                   aligner_version="test", reader=lambda _: report,
                                   panel=panel, cohort=cohort)
            self.assertEqual(revalidate_records({}, [record], aligner_sha="a"*64,
                             aligner_version="test", reader=lambda _: report,
                             panel=panel), {"retired_instructions": 2})

    def test_reconcile_superseded_keeps_reader_accepted_records(self):
        panel = Panel.parse({"physical": [], "synthetic": ["H001", "H002"], "rows": [
            {"id": "H001", "arms": {"iva": {"status": "success",
                                           "metrics": {"retired_instructions": 10}},
                                    "abyss": {"status": "failed"}}},
            {"id": "H002", "arms": {"iva": {"status": "success"}}}]})
        cohort = {"H001": "c"*64}
        reports = {
            "/bound": {"observations": [{"sample": "H001", "tool": "iva",
                                         "source": {"input_sha256": "c"*64}}]},
            "/original": {"observations": [{"sample": "H001", "tool": "iva",
                                            "source": {"input_sha256": "d"*64}},
                                           {"sample": "H001", "tool": "abyss",
                                            "input_sha256": "d"*64}]},
        }
        accepted = {"kind": "metric", "sample": "H001", "tool": "iva",
                    "metric": "continuity", "value": "5", "evidence": "/bound"}
        original = {**accepted, "evidence": "/original"}
        rejected = {"kind": "metric", "sample": "H001", "tool": "abyss",
                    "metric": "continuity", "value": "5", "evidence": "/bound"}
        other = {"kind": "metric", "sample": "H002", "tool": "iva",
                 "metric": "continuity", "value": "5", "evidence": "/original"}
        failure = {"kind": "resolution", "sample": "H001", "tool": "abyss",
                   "metric": "execution", "reason": "irreducible_assembler_failure",
                   "evidence": "/original"}
        batch = {"kind": "resolution_batch", "metric": "retired_instructions",
                 "reason": "historical_unrecoverable", "evidence": "/original",
                 "members": [{"sample": "H001", "tool": "iva"},
                             {"sample": "H002", "tool": "iva"}]}
        kept, summary = reconcile_superseded(
            [accepted, original, rejected, other, failure, batch], panel, cohort,
            reader=reports.__getitem__)
        self.assertEqual(kept, [accepted, other, {**batch, "members": [
            {"sample": "H002", "tool": "iva"}]}])
        self.assertEqual(summary, {"metric_records": 2, "resolution_records": 1,
                                   "batch_members": 1})

    def test_reconcile_superseded_drops_wholly_superseded_batch(self):
        panel = Panel.parse({"physical": [], "synthetic": ["H001"], "rows": [
            {"id": "H001", "arms": {"iva": {"status": "success"}}}]})
        batch = {"kind": "resolution_batch", "metric": "retired_instructions",
                 "reason": "historical_unrecoverable", "evidence": "/gone",
                 "members": [{"sample": "H001", "tool": "iva"}]}

        def missing(_):
            raise FileNotFoundError("gone")
        kept, summary = reconcile_superseded([batch], panel, {"H001": "c"*64},
                                             reader=missing)
        self.assertEqual(kept, [])
        self.assertEqual(summary["batch_members"], 1)

    def test_input_claims_name_only_stated_inputs(self):
        self.assertEqual(input_claims({
            "schema": "ivanka.work-candidate-synthetic-diagnostics.v1",
            "binding": {"sample": "H003", "input_sha256": "e"*64}}),
            {("H003", "ivanka", "e"*64)})
        self.assertEqual(input_claims({"observations": [{"sample": "H003", "tool": "iva",
                                                         "reads": {"R1": "e"*64}}]}),
                         frozenset())

    def test_candidate_counter_absence_is_not_a_measurement(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            binding = {"sample": "H009", "batch": str(root / "gone"),
                       "case_id": "adapter_tails-s008"}
            version = {"source_commit": "a"*40, "identity": "b"*64}
            census = root / "census.json"
            doc = {"schema": "ivanka.historical-counter-receipt-census.v1",
                   "qualification_claim": False, "stats": {"dirs": 100},
                   "cases": {"adapter_tails-s008": binding}, "matches": {"H009": []}}
            census.write_text(json.dumps(doc))
            old = root / "old.json"
            old.write_text(json.dumps({"mode": "fast", "instructions": 123}))
            report = {"schema": "ivanka.historical-candidate-counter-absence.v1",
                      "qualification_claim": False, "source": version["source_commit"],
                      "identity": version["identity"], "census": str(census),
                      "historical_reports": {"H009": str(old)}}
            case = {"diagnostics": {"kernel_instructions_user": 123}}
            prior = [{"metric": "retired_instructions", "value": "123"}]
            expected = {"kind": "resolution_batch", "metric": "retired_instructions",
                        "reason": "historical_unrecoverable", "evidence": "counter",
                        "members": [{"sample": "H009", "tool": "ivanka"}]}
            with patch("benchmarks.work_retained_rival_refresh.bind_historical",
                       return_value=(binding, b"", case, prior)):
                self.assertEqual(historical_candidate_counter_records(version, report, "counter"),
                                 [expected])
                self.assertEqual(revalidate_records({}, [expected], aligner_sha="a"*64,
                                 aligner_version="test", version=version,
                                 reader=lambda _: report), {"retired_instructions": 1})
                with self.assertRaisesRegex(ValueError, "exact version"):
                    revalidate_records({}, [expected], aligner_sha="a"*64,
                                       aligner_version="test", reader=lambda _: report)
                case["diagnostics"]["kernel_instructions_user"] = 124
                with self.assertRaisesRegex(ValueError, "signed projection"):
                    historical_candidate_counter_records(version, report, "counter")
                case["diagnostics"]["kernel_instructions_user"] = 123
                doc["matches"]["H009"] = [{"file": "found"}]
                census.write_text(json.dumps(doc))
                with self.assertRaisesRegex(ValueError, "search found"):
                    historical_candidate_counter_records(version, report, "counter")
                doc["matches"]["H009"] = []
                census.write_text(json.dumps(doc))
                Path(binding["batch"]).mkdir()
                (Path(binding["batch"]) / "results.jsonl").write_text("{}")
                with self.assertRaisesRegex(ValueError, "reappeared"):
                    historical_candidate_counter_records(version, report, "counter")

    def test_ram_absence_revalidated_without_imputing_value(self):
        source = {"receipt_file_sha256": "a"*64, "image_sha256": "b"*64}
        base = {"source": source, "archive": {"covered_score": 42}}
        row = {"alias": "R001", "score": {"iva": 42}, archive.KEY: {"iva": base}}
        run = {"samples": [row]}
        obs = {"sample": "R001", "tool": "iva", "terminal_receipt_sha256": "a"*64,
               "arm_image_sha256": "b"*64, "terminal_measurement_score": 42,
               "terminal_status": "success", "terminal_receipt_kind": "original",
               "status": "absent", "unrecoverable_class": "absence",
               "observer_name_verified_absent": True, "observer_exact_name": None,
               "observer_by_container_id": None, "matching_receipts": [],
               "peak_tree_rss_bytes_sampled": None, "published_comparable_peak_present": False,
               "observer_manifest_sha256": "c"*64,
               "alternates": {"matching_container_id": 0, "by_category": {"other_tool": 2}}}
        report = {"schema": "ivanka.ram-audit.v1",
                  "scope": "original_six_successful_real_arms_without_published_peak_ram",
                  "qualification_claim": False, "proposed_records": [],
                  "arms": [obs], "expected_arms": 1, "audited_arms": 1,
                  "counts": {"absent": 1}, "observer": {"manifest_sha256": "c"*64}}
        expected = {"kind": "resolution_batch", "metric": "peak_ram",
                    "reason": "historical_unrecoverable", "evidence": "ram",
                    "members": [{"sample": "R001", "tool": "iva"}]}
        with patch("benchmarks.work_retained_rival_refresh.manifest", return_value={"real": run}), \
                patch("benchmarks.work_retained_rival_refresh.archive.validate_row"):
            self.assertEqual(historical_ram_records({}, report, "ram"), [expected])
            self.assertEqual(revalidate_records({}, [expected], aligner_sha="a"*64,
                             aligner_version="test", reader=lambda ref: report), {"peak_ram": 1})
            for key, value in (("terminal_receipt_sha256", "d"*64),
                               ("arm_image_sha256", "d"*64),
                               ("terminal_measurement_score", 43),
                               ("observer_by_container_id", {"id": "existing"}),
                               ("peak_tree_rss_bytes_sampled", 1024),
                               ("matching_receipts", ["existing"]),
                               ("alternates", {"matching_container_id": 0,
                                               "by_category": {"same_tool": 1}})):
                bad = copy.deepcopy(report)
                bad["arms"][0][key] = value
                with self.subTest(key=key), self.assertRaises(ValueError):
                    historical_ram_records({}, bad, "ram")
            row["diagnostics"] = {"iva": {"peak_ram_observed_mib": 42}}
            with self.assertRaises(ValueError):
                historical_ram_records({}, report, "ram")

    def test_terminal_failure_resolution_preserves_missing_score(self):
        with tempfile.TemporaryDirectory() as tmp:
            receipt = Path(tmp) / "execution.json"
            raw = json.dumps({"status": "failed", "score": 0.0, "exit_code": 0, "sha256": "b"*64,
                              "error": "ValueError: missing final MiCall MAX consensus output"}).encode()
            receipt.write_bytes(raw)
            row = {"alias": "H001", "score": {"iva": None}, "failures": ["iva"]}
            run = {"cohort": "synthetic", "source_manifest_sha256": "a"*64,
                   "images": {"iva": "b"*64}, "samples": [row]}
            obs = {"sample": "H001", "tool": "iva", "cohort": "synthetic",
                   "source_manifest_sha256": "a"*64, "image_sha256": "b"*64,
                   "receipt_path": str(receipt), "receipt_sha256": hashlib.sha256(raw).hexdigest(),
                   "terminal_status": "failed", "exit_code": 0, "class": "no_final_MAX",
                   "resource_limited": False, "original_inputs": True, "retry_selected": False,
                   "log_sha256": {}}
            report = {"schema": "ivanka.original-rival-terminal-failure-audit.v1",
                      "scope": "genuine_frozen_original_rival_failed_execution",
                      "qualification_claim": False, "errors": [], "observations": [obs]}
            expected = {"kind": "resolution", "sample": "H001", "tool": "iva",
                        "metric": "execution", "reason": "irreducible_assembler_failure",
                        "evidence": "failure"}
            with patch("benchmarks.work_retained_rival_refresh.manifest", return_value={"synthetic": run}):
                self.assertEqual(terminal_failure_records({}, report, "failure"), [expected])
                self.assertEqual(revalidate_records({}, [expected], aligner_sha="a"*64,
                                 aligner_version="test", reader=lambda _: report), {"execution": 1})
                for key, value in (("resource_limited", True), ("image_sha256", "c"*64),
                                   ("retry_selected", True), ("exit_code", 137)):
                    bad = copy.deepcopy(report)
                    bad["observations"][0][key] = value
                    with self.subTest(key=key), self.assertRaises(ValueError):
                        terminal_failure_records({}, bad, "failure")
                row["score"]["iva"] = 1
                with self.assertRaises(ValueError):
                    terminal_failure_records({}, report, "failure")
                row["score"]["iva"] = None
                receipt.write_bytes(raw+b" ")
                with self.assertRaisesRegex(ValueError, "receipt changed"):
                    terminal_failure_records({}, report, "failure")

    def test_physical_no_covered_output_is_receipt_bound_not_a_zero_score(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            output = root / "conseq.csv"
            raw = b"consensus-percent-cutoff,sequence\n"
            output.write_bytes(raw)
            digest = hashlib.sha256(raw).hexdigest()
            receipt = root / "execution.json"
            reads = {"R1": "c"*64, "R2": "d"*64}
            doc = {"status": "finished", "failed": True, "tool": "abyss",
                   "image_id": "b"*64, "input_sha256": hashlib.sha256(
                       (reads["R1"] + reads["R2"]).encode()).hexdigest(),
                   "measurement": None, "error": "ValueError: Missing contigs or reference panel",
                   "arm": {"exit_code": 0, "artifact_dir": str(root), "metrics": {
                       "num_final_max_conseqs": 0, "final_max_conseq_lengths": [],
                       "outputs": {"conseq.csv": {"exists": True, "rows": 0, "sha256": digest}}}}}
            receipt.write_text(json.dumps(doc))
            row = {"alias": "R108", "score": {"abyss": None}, "failures": ["abyss"]}
            run = {"cohort": "real", "source_manifest_sha256": "a"*64,
                   "images": {"abyss": "b"*64}, "samples": [row]}
            obs = {"sample": "R108", "tool": "abyss", "cohort": "real",
                   "source_manifest_sha256": "a"*64, "image_sha256": "b"*64,
                   "input_sha256": reads, "receipt_path": str(receipt),
                   "receipt_sha256": hashlib.sha256(receipt.read_bytes()).hexdigest(),
                   "terminal_status": "failed", "exit_code": 0, "class": "no_covered_MAX",
                   "covered_output_sha256": digest, "resource_limited": False,
                   "original_inputs": True, "retry_selected": False, "log_sha256": {}}
            report = {"schema": "ivanka.original-rival-terminal-failure-audit.v1",
                      "scope": "genuine_frozen_original_rival_failed_execution",
                      "qualification_claim": False, "errors": [], "observations": [obs]}
            expected = {"kind": "resolution", "sample": "R108", "tool": "abyss",
                        "metric": "execution", "reason": "irreducible_assembler_failure",
                        "evidence": "failure"}
            with patch("benchmarks.work_retained_rival_refresh.manifest", return_value={"real": run}):
                self.assertEqual(terminal_failure_records({}, report, "failure"), [expected])
                self.assertEqual(revalidate_records({}, [expected], aligner_sha="a"*64,
                                 aligner_version="test", reader=lambda _: report), {"execution": 1})
                for key, value in (("exit_code", 1), ("covered_output_sha256", "f"*64),
                                   ("resource_limited", True)):
                    bad = copy.deepcopy(report)
                    bad["observations"][0][key] = value
                    with self.subTest(key=key), self.assertRaises(ValueError):
                        terminal_failure_records({}, bad, "failure")
                output.write_bytes(raw + b"MAX,ACGT\n")
                with self.assertRaisesRegex(ValueError, "covered output changed"):
                    terminal_failure_records({}, report, "failure")
                # Even a receipt with an updated digest cannot call nonempty output empty.
                doc["arm"]["metrics"]["outputs"]["conseq.csv"]["sha256"] = hashlib.sha256(
                    output.read_bytes()).hexdigest()
                receipt.write_text(json.dumps(doc))
                obs["receipt_sha256"] = hashlib.sha256(receipt.read_bytes()).hexdigest()
                obs["covered_output_sha256"] = doc["arm"]["metrics"]["outputs"]["conseq.csv"]["sha256"]
                with self.assertRaisesRegex(ValueError, "covered output not empty"):
                    terminal_failure_records({}, report, "failure")

    def resource_fixture(self, root):
        def attempt(phase, arm_dir, exit_code, wall, timing_exit, timeout, extra):
            art = root / phase / "artifacts" / arm_dir / "S1" / "ivanka"
            art.mkdir(parents=True)
            (art / "podman.stderr.log").write_bytes(b"log " + phase.encode())
            files = {"podman.stderr.log": hashlib.sha256(
                (art / "podman.stderr.log").read_bytes()).hexdigest()}
            if timing_exit is not None:
                (art / "micall_internal_timing.json").write_text(
                    json.dumps({"exit_code": timing_exit, "seconds": wall}))
                files["micall_internal_timing.json"] = hashlib.sha256(
                    (art / "micall_internal_timing.json").read_bytes()).hexdigest()
            error = "ValueError: MiCall arm nonzero exit: %d" % exit_code
            doc = {"status": "finished", "failed": True, "tool": "velvet", "sample": "S1",
                   "image_id": "b"*64, "measurement": None, "error": error,
                   "input_sha256": "e"*64, "resource_timeout_seconds": timeout,
                   "arm": {"exit_code": exit_code, "artifact_dir": str(art),
                           "container_wall_seconds": wall}, **extra}
            prefix = arm_dir.split("-")[-2]
            checkpoints = root / phase / "velvet" / "checkpoints"
            checkpoints.mkdir(parents=True)
            raw = json.dumps(doc).encode()
            (checkpoints / (prefix + "f"*52 + ".json")).write_bytes(raw)
            report = {"artifact_dir": str(art), "container_wall_seconds": wall,
                      "error": error, "exit_code": exit_code,
                      "file_sha256": files, "resource_timeout_seconds": timeout}
            return hashlib.sha256(raw).hexdigest(), report
        original_pin, original = attempt("phase", "velvet-abcdef123456-11", 247, 700.0, None, None, {})
        retry_pin, retry = attempt("retries", "retry-velvet-abcdef123456-22", 255, 2398.6, None, 3000,
                                   {"original_checkpoint_sha256": original_pin})
        event = {"action": "SIGTERM", "command_sha256": "c"*64, "memory_max_bytes": 4000000000,
                 "observed_utc": 1.5, "rss_tree_bytes": 3800000000, "soft_trip_bytes": 3700000000}
        guard = root / "guard.jsonl"
        guard.write_text(json.dumps({**event, "pid": 7}) + "\n")
        row = {"alias": "R001", "score": {"velvet": None}, "failures": ["velvet"],
               "recovery": {"velvet": {"status": "failed", "original_checkpoint_sha256": original_pin,
                                       "retry_checkpoint_sha256": retry_pin}}}
        run = {"cohort": "real", "images": {"velvet": "b"*64}, "samples": [row]}
        obs = {"sample": "R001", "tool": "velvet", "case": "S1", "class": "resource_wall_timeout",
               "original": original, "retry": retry}
        report = {"schema": "ivanka.claude.resource-contract-terminal-failures.v1", "problems": [],
                  "contract": {"max_wall_seconds": 2400, "max_rss_bytes": 4000000000},
                  "sources": {"guard_log": str(guard), "guard_log_sha256": hashlib.sha256(
                      guard.read_bytes()).hexdigest()},
                  "rows": [obs]}
        return run, report, event

    def test_contract_cap_failure_is_pinned_to_both_attempts(self):
        with tempfile.TemporaryDirectory() as tmp:
            run, report, event = self.resource_fixture(Path(tmp))
            expected = {"kind": "resolution", "sample": "R001", "tool": "velvet",
                        "metric": "execution", "reason": "irreducible_assembler_failure",
                        "evidence": "caps"}
            with patch("benchmarks.work_retained_rival_refresh.manifest", return_value={"real": run}):
                self.assertEqual(resource_contract_failure_records({}, report, "caps"), [expected])
                self.assertEqual(revalidate_records({}, [expected], aligner_sha="a"*64,
                                 aligner_version="test", reader=lambda _: report), {"execution": 1})
                obs = report["rows"][0]
                for path, value in ((("retry", "container_wall_seconds"), 2000.0),
                                    (("retry", "exit_code"), 1),
                                    (("original", "error"), "other")):
                    bad = copy.deepcopy(report)
                    bad["rows"][0][path[0]][path[1]] = value
                    with self.subTest(path=path), self.assertRaises(ValueError):
                        resource_contract_failure_records({}, bad, "caps")
                bad = copy.deepcopy(report)
                bad["rows"][0]["class"] = "resource_memory_guard"
                bad["rows"][0]["guard_event"] = {**event, "seconds_from_arm_end": 0.2}
                with self.assertRaisesRegex(ValueError, "memory guard event differs"):
                    resource_contract_failure_records({}, bad, "caps")  # no timing receipt
                run["samples"][0]["recovery"]["velvet"]["status"] = "success"
                with self.assertRaisesRegex(ValueError, "source or status changed"):
                    resource_contract_failure_records({}, report, "caps")
                run["samples"][0]["recovery"]["velvet"]["status"] = "failed"
                log = Path(obs["retry"]["artifact_dir"]) / "podman.stderr.log"
                log.write_bytes(b"changed")
                with self.assertRaisesRegex(ValueError, "log changed"):
                    resource_contract_failure_records({}, report, "caps")

    def test_cross_agent_resolution_schema_fails_closed(self):
        record = {"kind": "resolution", "sample": "R001", "tool": "velvet",
                  "metric": "execution", "reason": "irreducible_assembler_failure",
                  "evidence": "caps"}
        report = {"schema": "ivanka.claude.resource-contract-terminal-failures.v1",
                  "problems": [],
                  "contract": {"max_wall_seconds": 2400, "max_rss_bytes": 4000000000}}
        unknown = {**report, "schema": "ivanka.other-agent.custom.v1",
                   "scope": "genuine_frozen_original_rival_failed_execution",
                   "qualification_claim": False, "errors": [], "observations": []}
        with self.assertRaisesRegex(ValueError, "unexpected terminal failure report"):
            revalidate_records({}, [record], aligner_sha="a"*64, aligner_version="test",
                                reader=lambda _: unknown)
        for bad in ({"problems": ["unreviewed"]},
                    {"contract": {"max_wall_seconds": 3000, "max_rss_bytes": 4000000000}},
                    {"contract": {"max_wall_seconds": 2400, "max_rss_bytes": 5000000000}}):
            with self.subTest(bad=bad), self.assertRaisesRegex(
                    ValueError, "unexpected resource contract failure report"):
                revalidate_records({}, [record], aligner_sha="a"*64,
                                    aligner_version="test",
                                    reader=lambda _, r={**report, **bad}: r)

    def test_omit_only_missing_candidate_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            complete = root / "complete"
            complete.mkdir()
            (complete / "prepared_manifest.json").write_text("{}")
            report = root / "report.json"
            report.write_text(json.dumps({"binding": {"batch": str(complete)}}))
            missing_batch = root / "missing-batch.json"
            missing_batch.write_text(json.dumps({"binding": {"batch": str(root / "gone")}}))
            base = {"kind": "metric", "tool": "ivanka", "sample": "R001",
                    "metric": "exact_coverage", "value": "1"}
            retained = {**base, "evidence": str(report)}
            absent = {**base, "evidence": str(missing_batch)}
            absent2 = {**absent, "metric": "soft_clip_count", "value": "0"}
            absent_report = {**base, "evidence": str(root / "gone.json")}
            rival = {**absent_report, "tool": "iva"}
            compact_report = root / "compact.json"
            compact_report.write_text(json.dumps({
                "binding": {"batch": str(root / "gone")}, "retained_source": {}}))
            compact = {**base, "evidence": str(compact_report)}
            rows = [retained, absent, rival, absent2, absent_report, compact]
            kept, omitted = partition_missing_candidate_sources(rows)
            # Even an invalid compact source is kept for strict replay validation.
            self.assertEqual(kept, [retained, rival, compact])
            self.assertEqual(omitted, [
                {"record": absent, "missing": str(root / "gone/prepared_manifest.json")},
                {"record": absent2, "missing": str(root / "gone/prepared_manifest.json")},
                {"record": absent_report, "missing": str(root / "gone.json")}])
            self.assertEqual(len(rows), 6)
            report.write_text("not JSON")
            with self.assertRaises(ValueError):
                partition_missing_candidate_sources([retained])

    def test_relative_report_is_not_a_missing_source_or_replayable(self):
        row = {"kind": "metric", "tool": "ivanka", "sample": "R001",
               "metric": "exact_coverage", "value": "1",
               "evidence": "diagnostics/report.json"}
        with self.assertRaisesRegex(ValueError, "report path must be absolute"):
            partition_missing_candidate_sources([row])
        with self.assertRaisesRegex(ValueError, "report path must be absolute"):
            revalidate_records({}, [{**row, "tool": "iva"}],
                               aligner_sha="a"*64, aligner_version="test")

    def test_refresh_only_adopted_records(self):
        c = {"kind": "metric", "sample": "R001", "tool": "iva",
             "metric": "exact_coverage", "value": "3/4", "evidence": "coverage"}
        s = {**c, "metric": "soft_clip_count", "value": "10", "evidence": "clipping"}
        extra = {**s, "sample": "R002"}
        _, _, r = self.counter_fixture()
        kw = {"aligner_sha": "a"*64, "aligner_version": "test", "reader": lambda ref: {}}
        with patch("benchmarks.work_retained_rival_refresh.coverage_proposals",return_value=([c],[])), \
                patch("benchmarks.work_retained_rival_refresh.clipping_proposals",return_value=([s,extra],[],{})), \
                patch("benchmarks.work_retained_rival_refresh.historical_counter_records",return_value=[r]):
            self.assertEqual(revalidate_records({}, [c,r,s], **kw),
                             {"exact_coverage":1, "retired_instructions":1,"soft_clip_count":1})
            with self.assertRaisesRegex(ValueError, "source/value differs"):
                revalidate_records({}, [{**s,"value":"11"}], **kw)
            with self.assertRaisesRegex(ValueError, "separate reconciliation"):
                revalidate_records({}, [{"kind":"note","name":"other"}], **kw)
            with self.assertRaisesRegex(ValueError, "resolution changed"):
                revalidate_records({}, [{**r,"members":[{"sample":"R002","tool":"iva"}]}], **kw)


class RivalCalibrationRevalidation(unittest.TestCase):
    def test_calibration_records_regenerate_through_their_signed_rival_version(self):
        from benchmarks import work_retained_rival_refresh as m
        binding = {"tool": "iva", "identity": "i" * 64, "source_commit": "s" * 40}
        report = {"schema": m.RIVAL_SCHEMA, "binding": binding}
        rows = [{"kind": "metric", "sample": "H002", "tool": "iva", "metric": metric,
                 "value": "1/2", "evidence": "/r/report.json"}
                for metric in ("continuity", "exact_coverage")]
        arm = dict(binding)
        seen = []

        def regenerate(version, rep, reference, **kw):
            seen.append((version, reference))
            return [dict(r) for r in rows]
        kw = {"aligner_sha": "a" * 64, "aligner_version": "test", "reader": lambda _: report}
        with patch.object(m, "candidate_records", regenerate), \
                patch.object(m, "version_for", lambda evidence, b: arm):
            self.assertEqual(m.revalidate_records({}, rows, evidence={}, **kw),
                             {"continuity": 1, "exact_coverage": 1})
            self.assertEqual(seen, [(arm, "/r/report.json")])
            with self.assertRaisesRegex(ValueError, "differs"):
                m.revalidate_records({}, [{**rows[0], "value": "9"}], evidence={}, **kw)
            with self.assertRaisesRegex(ValueError, "signed version evidence"):
                m.revalidate_records({}, rows, **kw)
        with patch.object(m, "candidate_records", regenerate), \
                patch.object(m, "version_for", lambda evidence, b: {**arm, "tool": "megahit"}):
            with self.assertRaisesRegex(ValueError, "another assembler"):
                m.revalidate_records({}, rows, evidence={}, **kw)


class RepeatNoiseRevalidation(unittest.TestCase):
    def repeat_fixture(self):
        version = {"tool": "ivanka", "kind": "image", "identity": "a"*64,
                   "container_image_id": "a"*64, "source_commit": "b"*40,
                   "cases": [
                       {"canonical_alias": "H001", "input_sha256": "c"*64,
                        "outcome": "success", "evidence_sha256": "d"*64,
                        "diagnostics": {"peak_ram_observed_mib": 10,
                                        "kernel_instructions_user": 100}},
                       {"canonical_alias": "H001", "input_sha256": "c"*64,
                        "outcome": "success", "evidence_sha256": "e"*64,
                        "diagnostics": {"peak_ram_observed_mib": 12,
                                        "kernel_instructions_user": 120}}]}
        evidence = {"image_versions": [version]}
        groups = [
            {"axis": "ram", "sample": "H001", "span": 2 * 1048576,
             "identity": "a"*64, "input_sha256": "c"*64,
             "receipts": [{"evidence_sha256": "d"*64, "value": 10 * 1048576},
                          {"evidence_sha256": "e"*64, "value": 12 * 1048576}]},
            {"axis": "instructions", "sample": "H001", "span": 20,
             "identity": "a"*64, "input_sha256": "c"*64,
             "receipts": [{"evidence_sha256": "d"*64, "value": 100},
                          {"evidence_sha256": "e"*64, "value": 120}]}]
        report = {"method": REPEAT_METHOD, "qualification_claim": False,
                  "snapshot": "f"*40, "main_head": "0"*40, "versions_scanned": 1,
                  "repeat_groups": groups,
                  "adoptable_repeat_noise": [
                      {"kind": "repeat_noise", "axis": "instructions",
                       "sample": "H001", "span": "20"},
                      {"kind": "repeat_noise", "axis": "ram",
                       "sample": "H001", "span": str(2 * 1048576)}],
                  "coverage": {"samples_with_span": 1, "canonical_samples": 2,
                               "groups": 2}}
        records = [{"kind": "repeat_noise", "axis": "ram", "sample": "H001",
                    "span": str(2 * 1048576), "evidence": "/repeat.json"},
                   {"kind": "repeat_noise", "axis": "instructions", "sample": "H001",
                    "span": "20", "evidence": "/repeat.json"}]
        panel = Panel.parse({"physical": [], "synthetic": ["H001", "H002"], "rows": [
            {"id": "H001", "arms": {"iva": {"status": "success"}}},
            {"id": "H002", "arms": {"iva": {"status": "success"}}}]})
        return evidence, report, records, panel

    def test_repeat_noise_is_rederived_from_signed_receipts(self):
        evidence, report, records, panel = self.repeat_fixture()
        kw = {"aligner_sha": "a"*64, "aligner_version": "test",
              "reader": lambda _: report, "evidence": evidence, "panel": panel}
        self.assertEqual(revalidate_records({}, records, **kw), {"repeat_noise": 2})
        with self.assertRaisesRegex(ValueError, "adopted repeat noise differs"):
            revalidate_records({}, [{**records[0], "span": "1"}], **kw)
        with self.assertRaisesRegex(ValueError, "signed version and panel"):
            revalidate_records({}, records, aligner_sha="a"*64,
                               aligner_version="test", reader=lambda _: report)

    def test_repeat_report_must_match_the_snapshot(self):
        evidence, report, records, panel = self.repeat_fixture()
        kw = {"aligner_sha": "a"*64, "aligner_version": "test", "evidence": evidence,
              "panel": panel}
        for bad in ({"repeat_groups": report["repeat_groups"][:1]},
                    {"adoptable_repeat_noise": report["adoptable_repeat_noise"][:1]},
                    {"coverage": {**report["coverage"], "canonical_samples": 3}},
                    {"versions_scanned": 2},
                    {"method": "assumed noise"},
                    {"qualification_claim": True}):
            with self.subTest(bad=sorted(bad)):
                with self.assertRaises(ValueError):
                    revalidate_records({}, records, reader=lambda _, r={**report, **bad}: r, **kw)

    def test_facts_and_repeat_noise_share_one_refresh(self):
        evidence, report, records, panel = self.repeat_fixture()
        with tempfile.TemporaryDirectory() as tmp:
            cited = Path(tmp) / "readback.json"
            cited.write_text("{}")
            fact = {"kind": "fact", "name": "diagnostic_variants_validated",
                    "verified": True, "evidence": str(cited)}
            self.assertEqual(revalidate_records(
                {}, [fact, *records], aligner_sha="a"*64, aligner_version="test",
                reader=lambda _: report, evidence=evidence, panel=panel,
                existing_records=[fact]), {"fact": 1, "repeat_noise": 2})


class FactRecordRevalidation(unittest.TestCase):
    def _fact(self, root, name="authenticated_adapter_ready", verified=True):
        evidence = root / (name + ".json")
        evidence.write_text("{}")
        return {"kind": "fact", "name": name, "verified": verified,
                "evidence": str(evidence)}

    def test_unchanged_fact_record_passes_snapshot_only_rebind(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fact = self._fact(root)
            old = [fact]
            self.assertEqual(revalidate_records({}, [dict(fact)], aligner_sha="a"*64,
                                                aligner_version="test", existing_records=old),
                             {"fact": 1})

    def test_changed_fact_value_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fact = self._fact(root)
            changed = {**fact, "verified": False}
            with self.assertRaisesRegex(ValueError, "verified"):
                revalidate_records({}, [changed], aligner_sha="a"*64,
                                    aligner_version="test", existing_records=[fact])
            changed_name = {**fact, "name": "diagnostic_variants_validated"}
            with self.assertRaisesRegex(ValueError, "changed fact record"):
                revalidate_records({}, [changed_name], aligner_sha="a"*64,
                                    aligner_version="test", existing_records=[fact])

    def test_missing_or_non_unique_fact_evidence_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fact = self._fact(root)
            missing = {**fact, "evidence": str(root / "missing.json")}
            with self.assertRaisesRegex(ValueError, "evidence missing"):
                revalidate_records({}, [missing], aligner_sha="a"*64,
                                    aligner_version="test", existing_records=[fact])
            shared = str(root / "shared.json")
            Path(shared).write_text("{}")
            a = {"kind": "fact", "name": "authenticated_adapter_ready",
                 "verified": True, "evidence": shared}
            b = {"kind": "fact", "name": "diagnostic_variants_validated",
                 "verified": True, "evidence": shared}
            with self.assertRaisesRegex(ValueError, "non-unique fact evidence"):
                revalidate_records({}, [a, b], aligner_sha="a"*64,
                                    aligner_version="test", existing_records=[a, b])

    def test_omitted_existing_fact_record_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fact = self._fact(root)
            with self.assertRaisesRegex(ValueError, "missing fact record"):
                revalidate_records({}, [], aligner_sha="a"*64,
                                    aligner_version="test", existing_records=[fact])
            other = self._fact(root, "diagnostic_variants_validated")
            with self.assertRaisesRegex(ValueError, "missing fact record: authenticated_adapter_ready"):
                revalidate_records({}, [dict(other)], aligner_sha="a"*64,
                                    aligner_version="test", existing_records=[fact, other])

    def test_unrelated_record_still_needs_reconciliation(self):
        with self.assertRaisesRegex(ValueError, "separate reconciliation"):
            revalidate_records({}, [{"kind": "note", "name": "other"}],
                               aligner_sha="a"*64, aligner_version="test")


if __name__ == "__main__":
    unittest.main()
