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
