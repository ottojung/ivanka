import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from benchmarks.expanded import p0_candidate_comparison as c
from benchmarks.expanded import p0_guarded_comparison as g
from benchmarks.uncovered_consensus import COVERED_PHYSICAL_ORIGIN


def row(alias, score, digest="a"):
    arm = {"status": "success", "score": score,
           "score_origin": COVERED_PHYSICAL_ORIGIN,
           "output_sha256": {"conseq.csv": digest * 64}}
    return {"id": alias, "input_sha256": "b" * 64, "results": {"ivanka": arm}}


class GuardedComparisonTests(unittest.TestCase):
    def test_paired_common_scale(self):
        with patch.object(c, "row_weight", return_value=(.25, {"ivanka": .75})):
            report = g.compare([row("R001", 200)], [row("R001", 120, "c")])
        self.assertEqual(report["wins"], 1)
        self.assertNotIn("common_scale", report["rows"][0])
        self.assertAlmostEqual(report["rows"][0]["delta"], (200-120)/(0.25*0.25))
        self.assertFalse(report["cohort_complete"])
        self.assertFalse(report["qualification_claim"])

    def test_missing_and_failed_not_ties(self):
        failed = row("R002", 10)
        failed["results"]["ivanka"] = {"status": "failed"}
        report = g.compare([row("R001", 10), row("R002", 10)], [failed])
        self.assertEqual(report["paired"], 0)
        self.assertEqual(report["ties"], 0)
        self.assertEqual([r["status"] for r in report["rows"]],
                         ["incumbent_missing", "incumbent_not_success"])

    def test_duplicate_and_mismatched_inputs_rejected(self):
        a = row("R001", 10)
        with self.assertRaisesRegex(ValueError, "roster"):
            g.compare([a, a], [])
        with self.assertRaisesRegex(ValueError, "input or frozen rivals"):
            g.compare([a], [dict(a, input_sha256="c" * 64)])
        with self.assertRaisesRegex(ValueError, "input or frozen rivals"):
            g.compare([a], [dict(a, results={**a["results"], "iva": {}})])

    def test_experiment_retry_requires_exact_pinned_original_and_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            original=root/"failed"
            retry=root/"retry"
            path=root/"proposal.json"
            proof={"alias":"R001","batch":str(original),"input_sha256":"b"*64,
                   "case_sha256":"c"*64,"cid":"d"*64,"reason":"identity_lost"}
            doc={"schema":g.IDENTITY_REVIEW_SCHEMA,"image":"a"*64,"commit":"e"*40,
                 "proposals":[proof]}
            path.write_text(json.dumps(doc))
            pin=hashlib.sha256(path.read_bytes()).hexdigest()
            rows=[row("R001",10)]
            args=dict(proposal=path,proposal_sha=pin,reviewer="operator",
                      retries=[(retry,"f"*64)])
            with patch.object(g,"identity_failure_retry_plan",return_value=[proof]) as plan, patch.object(g,"recover_identity_failures",return_value=(rows,[proof])) as recover:
                got, evidence=g.review_identity_retries(rows,[original],"a"*64,"e"*40,**args)
                self.assertEqual(got,rows)
                self.assertFalse(evidence[0]["historical_cause_proven"])
                self.assertEqual(evidence[0]["proposal_sha256"],pin)
                plan.assert_called_once_with([original],"a"*64,"e"*40)
                recover.assert_called_once_with(rows,[proof],args["retries"],"a"*64,"e"*40)
                for change in ({"reviewer":" "},{"proposal_sha":"0"*64}):
                    with self.assertRaises(ValueError):
                        g.review_identity_retries(rows,[original],"a"*64,"e"*40,**{**args,**change})
                with self.assertRaises(ValueError):
                    g.review_identity_retries(rows,[retry],"a"*64,"e"*40,**args)
                plan.return_value=[{**proof,"cid":"1"*64}]
                with self.assertRaises(ValueError):
                    g.review_identity_retries(rows,[original],"a"*64,"e"*40,**args)
                self.assertEqual(recover.call_count,1)

    def test_private_gate_evaluates_each_roster_independently(self):
        old=[row("R001",120)]
        new=[row("R001",200)]
        registry=object()
        with patch.object(g,"evaluate",side_effect=[{"p0_pass":False},{"p0_pass":True}]) as evaluator:
            result=g.gate_reports(old,new,registry,paired_sha="a"*64,baseline_sha="b"*64,
                weight_sha="c"*64,incumbent_identity=("d"*64,"e"*40),
                experiment_identity=("f"*64,"1"*40))
        self.assertEqual(result["paired_report_sha256"],"a"*64)
        self.assertFalse(result["incumbent"]["p0_pass"])
        self.assertTrue(result["experiment"]["p0_pass"])
        self.assertEqual(result["experiment"]["candidate_image"],"f"*64)
        self.assertEqual(evaluator.call_args_list[0].args,(old,))
        self.assertEqual(evaluator.call_args_list[1].args,(new,))
        self.assertEqual(evaluator.call_args_list[0].kwargs,{"weight_registry":registry})
        self.assertEqual(evaluator.call_args_list[1].kwargs,{"weight_registry":registry})
