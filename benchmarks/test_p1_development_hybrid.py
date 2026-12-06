import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from benchmarks.expanded import p1_development_hybrid as h
from benchmarks.uncovered_consensus import COVERED_SYNTHETIC_ORIGIN


class HybridTests(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.legacy={"case":"case","source_commit":"a"*40,"artifact_sha256":"b"*64,
                     "plan_sha256":"c"*64,"diagnostic_sha256":"d"*64,"score":80}
        self.result={"uncovered_alignment":{"covered":{"score":80,"score_origin":COVERED_SYNTHETIC_ORIGIN,
                                                   "output_sha256":"e"*64}},
                     "output_sha256":{"conseq.csv":"e"*64}}
        self.input="f"*64

    def call(self,family,truths,rivals=None):
        truth=b">a\nAAA\n"
        (self.root/"truth.fa").write_bytes(truth)
        manifest={"family":family,"hidden_truth_file":"truth.fa",
                  "sha256":{"truth.fa":hashlib.sha256(truth).hexdigest()}}
        payload=json.dumps(manifest).encode()
        (self.root/"manifest.json").write_bytes(payload)
        with patch.object(h,"reference_truths",return_value=truths):
            return h.project(self.legacy,self.root,self.root,hashlib.sha256(payload).hexdigest(),
                             self.input,"1"*64,self.result,rivals)

    def test_single_truth_retains_covered_score(self):
        with patch.object(h,"derive",side_effect=AssertionError("unexpected raw scoring")):
            result=self.call("contaminated",[("truth","AAA")])
        self.assertEqual(result["score"],80)
        self.assertEqual(result["score_origin"],COVERED_SYNTHETIC_ORIGIN)
        self.assertEqual(result["status"],"success")
        self.assertIsNone(result["ratio_to_best_rival"])

    def test_multitruth_reports_raw_and_excludes_nonroster(self):
        family="equal_strains"; raw=h.raw.REVISION
        row={"input_sha256":self.input,"family":family,"results":{
            "spades":{"status":"success","score":120,"score_origin":COVERED_SYNTHETIC_ORIGIN},
            "iva":{"status":"success","score":40,"score_origin":COVERED_SYNTHETIC_ORIGIN},
            "ivanka":{"status":"success","score":100},
            "remap":{"status":"success","score":1000}}}
        projected={**row,"results":{"spades":{"status":"success","score":200,"score_origin":raw},
                                  "iva":{"status":"alignment_unavailable","score":None,"score_origin":raw}}}
        with patch.object(h,"derive",return_value={"revision":raw,"score":150}) as derive,                 patch.object(h,"project_rows",return_value=[projected]) as project,                 patch.object(h,"covered_arm",side_effect=lambda a,_:a):
            result=self.call(family,[("a","AAA"),("b","CCC")],row)
        self.assertEqual(result["score"],150)
        self.assertEqual(result["historical_max_score"],80)
        self.assertEqual(result["best_frozen_rival"],200)
        self.assertEqual(result["ratio_to_best_rival"],.75)
        self.assertEqual(result["rivals"]["iva"]["score"],None)
        self.assertEqual(set(project.call_args.args[0][0]["results"]),{"spades","iva"})
        self.assertEqual(derive.call_args.kwargs["checkpoint_pins"],self.result["output_sha256"])
        self.assertEqual(self.legacy["score"],80)

    def test_missing_raw_is_not_legacy_or_zero(self):
        with patch.object(h,"derive",side_effect=ValueError("raw source unavailable")):
            result=self.call("equal_strains",[("a","AAA"),("b","CCC")])
        self.assertEqual(result["status"],"alignment_unavailable")
        self.assertEqual(result["execution_status"],"success")
        self.assertIsNone(result["score"])
        self.assertEqual(result["historical_max_score"],80)
        self.assertIsNone(result["ratio_to_best_rival"])

    def test_different_input_or_truth_roster_refused(self):
        with self.assertRaisesRegex(ValueError,"truth roster differs"):
            self.call("equal_strains",[("a","AAA")])
        with self.assertRaisesRegex(ValueError,"comparator input differs"):
            self.call("contaminated",[("a","AAA")],{"input_sha256":"0"*64})
