"""Receipt-backed roster completeness and immutable in-container timing."""
import copy
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from assembler_bench import px_ram_semantics as ram, px_timing_semantics as timing
from assembler_bench import remap_public_evidence as evidence
from assembler_bench import public_view
from assembler_bench.public_validation import check_joined_measurements


class PublicEvidenceTests(unittest.TestCase):
    def test_neutral_scrub_builds_independent_json_tree(self):
        shared = {"nested": [1, {"score": 2}], "qualification": "remove"}
        source = {"left": shared, "right": shared, "diagnostic_methods": ["method"],
                  "mode": "reference-based", "status": "ineligible"}
        before = copy.deepcopy(source)
        result = public_view.sanitize_report(source)
        self.assertEqual(result, {"left": {"nested": [1, {"score": 2}]},
                                  "right": {"nested": [1, {"score": 2}]},
                                  "measurement_deliveries": ["method"], "status": "archived"})
        result["left"]["nested"][1]["score"] = 7
        self.assertEqual(source, before)
        self.assertEqual(result["right"]["nested"][1]["score"], 2)
        with self.assertRaisesRegex(ValueError, "unmapped external acceptance text"):
            public_view.scrub({"description": "an unknown QUALIFICATION label"})
        from assembler_bench.public_vocabulary import find_tokens
        for value in ("aggregate", "gate", "PX\tCANDIDATE", "QUALİF", "x" * 257 + " gates"):
            self.assertEqual(public_view._has_tokens(value), bool(find_tokens(value)))

    def test_shared_receipt_populates_component_and_combined_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            timer = root / "timer.json"
            shutil.copyfile(Path(__file__).parent / "inside_container_timing.py", timer)
            clock = root / "timing.json"
            clock.write_text(json.dumps({"timing_origin": timing.ORIGIN,
                                         "seconds": 2, "exit_code": 0}))
            clock_sha = timing.sha256_bytes(clock.read_bytes())
            method = {ram.METHOD_KEY: ram.COMPARABLE_METHOD,
                      ram.VERSION_KEY: ram.COMPARABLE_METHOD_VERSION,
                      ram.SCOPE_KEY: ram.COMPARABLE_SCOPE}
            diag = dict(method, peak_ram_observed_mib=1.0)
            receipt = {"alias": "H001", "cohort": "synthetic", "status": "measured",
                       "score": 9, "seconds": 2,
                       "inputs": {"canonical_manifest_sha256": "a" * 64,
                                  "paired_input_sha256": "b" * 64,
                                  "read_sha256": {"R1": "c" * 64, "R2": "d" * 64}},
                       "receipt_sha256": "e" * 64,
                       "source": {"commit": "f" * 40}, "image": {"id": "1" * 64},
                       "reference": {"panel_sha256": "2" * 64},
                       "resource": dict(method, peak_rss_bytes=1048576),
                       "outputs": {"posthoc_scoring": {"method": public_view.SYNTHETIC_SCORE},
                                   "conseq_csv_sha256": "3" * 64},
                       "diagnostics": {"timing_origin": timing.ORIGIN,
                                       "timing_sha256": clock_sha}}
            plan = {"argv": [str(timer) + ":/ivanka-timer.py:ro"]}
            files = {"plan_files": {"H001": "4" * 64},
                     "receipt_files": {"H001": "5" * 64}}
            manifest = {"synthetic_cohort_sha256": public_view.V6_COHORT_SHA,
                        "manifest_sha256": "6" * 64}
            tool = evidence.TOOL_ID
            report = {"runs": [{"cohort": cohort,
                                "roster": [{"id": tool, "cases": []}],
                                "samples": [{"alias": alias, "score": {tool: 9},
                                             "seconds": {tool: 2},
                                             "diagnostics": {tool: diag}}]}
                               for cohort, alias in (("synthetic", "H001"),
                                                     ("combined", "S-H001"))]}
            data = {"assemblers": [{"id": tool, "cases": []}]}
            groups = {"synthetic": [{"receipts": [receipt], "plans": [plan]}]}
            paths = {"H001": root / "plan.json"}
            self.assertEqual(evidence.attach_case_evidence(
                report, data, groups, manifest, files, paths), [])
            case = data["assemblers"][0]["cases"][0]
            self.assertEqual(case["per_case_manifest_sha256"], "a" * 64)
            self.assertEqual(case["canonical_manifest_sha256"], public_view.V6_COHORT_SHA)
            self.assertEqual(case["timing_file_sha256"], clock_sha)
            self.assertEqual(case["runtime_seconds"], 2)
            self.assertEqual(case["peak_ram_observed_mib"], 1.0)
            for run in report["runs"]:
                self.assertEqual(run["roster"][0]["cases"], [case])
                self.assertEqual(len(check_joined_measurements(run, data)[tool]), 1)
            original = copy.deepcopy(data)
            evidence.attach_case_evidence(report, data, groups, manifest, files, paths)
            self.assertEqual(data, original)
            # Migration adds derived fields to the sample in place. It must
            # not contaminate the immutable raw case evidence through aliasing.
            for run in report["runs"]:
                run["alignment_revision"] = "uncovered_whole_seed_max_v1"
                arm = run["samples"][0]["diagnostics"][tool]
                arm.update(covered_alignment_score=9, weighted_covered_alignment_score=900.0,
                           low_coverage_acgt_bases=4)
                self.assertEqual(len(check_joined_measurements(run, data)[tool]), 1)
            self.assertEqual(data, original)
            clock.write_text('{"timing_origin":"micall_in_container_monotonic_v1",'
                             '"seconds":3,"exit_code":0}')
            self.assertIsNone(evidence.timing_proof(receipt, plan, paths["H001"]))


class AdoptedRemapEvidenceTests(unittest.TestCase):
    def test_exact_historical_completion_and_rejection(self):
        from unittest.mock import patch
        from assembler_bench import read_metrics_core as core, remap_runner as runner
        logical = "74dd39a2a2724a9f700b7fa7edf81c1233352e2ba3d6b2561327b8e33136b4f3"
        covered_pin = "b981c636227dc2d7ab4dd677cbd845325c683a42ecf8eca4917bc40a995b179e"
        reads = {"R1": "a"*64, "R2": "b"*64}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()/"remap"
            path = root/"attempts/remap015ycf/plan.json"
            retained = Path(tmp).resolve()/"original"
            covered = retained/"conseq.csv"
            receipt_path = root/"receipts/R001.json"
            receipt = {"alias":"R001","cohort":"real","status":"measured",
                       "receipt_sha256":logical,"score":1005.0,"seconds":551.166761992,
                       "image":{"id":runner.IMAGE_ID},"source":{"commit":runner.SOURCE_COMMIT},
                       "inputs":{"read_sha256":reads,"paired_input_sha256":"c"*64},
                       "outputs":{"conseq_csv_sha256":covered_pin,"final_max_path_retained":str(covered)}}
            previous = {"canonical_alias":"R001","cohort":"real","outcome":"success",
                        "original_receipt_sha256":logical,"image_sha256":runner.IMAGE_ID,
                        "source_commit":runner.SOURCE_COMMIT,"score":receipt["score"],
                        "runtime_seconds":receipt["seconds"],"read_sha256":reads,
                        "paired_input_sha256":"c"*64,"peak_ram_observed_mib":296.742188}
            files={"receipt_files":{"R001":core.LEGACY_REMAP_RECEIPT},
                   "plan_files":{"R001":core.LEGACY_REMAP_PLAN}}
            original = copy.deepcopy(previous)
            receipt_path.parent.mkdir(parents=True)
            receipt_path.write_text(json.dumps(receipt))
            def contained(base, relative):
                return base/relative
            with patch.object(core,"contained_file",side_effect=contained), \
                 patch.object(core,"remap_attempt_folder",return_value=retained) as bound, \
                 patch.object(core,"sha",return_value=covered_pin):
                fixed=evidence.complete_adopted_r001(previous,receipt,files,path)
                bound.assert_called_once_with(root,"R001","real",receipt_path,covered)
                self.assertEqual(previous,original)
                self.assertEqual(fixed["historical_original_receipt_sha256"],logical)
                self.assertEqual(fixed["original_receipt_sha256"],core.LEGACY_REMAP_RECEIPT)
                self.assertEqual(fixed["output_sha256"],covered_pin)
                self.assertEqual(evidence.complete_adopted_r001(fixed,receipt,files,path),fixed)
                for key in ("original_receipt_sha256","read_sha256","score","runtime_seconds","image_sha256"):
                    with self.subTest(key=key), self.assertRaisesRegex(ValueError,"identity differs"):
                        evidence.complete_adopted_r001({**previous,key:None},receipt,files,path)
                with self.assertRaisesRegex(ValueError,"identity differs"):
                    evidence.complete_adopted_r001(previous,receipt,
                        {**files,"receipt_files":{"R001":"0"*64}},path)
                with self.assertRaisesRegex(ValueError,"plan path differs"):
                    evidence.complete_adopted_r001(previous,receipt,files,path.with_name("other.json"))
            with patch.object(core,"contained_file",side_effect=contained), \
                 patch.object(core,"remap_attempt_folder",return_value=retained), \
                 patch.object(core,"sha",return_value="0"*64):
                with self.assertRaisesRegex(ValueError,"consensus differs"):
                    evidence.complete_adopted_r001(previous,receipt,files,path)
