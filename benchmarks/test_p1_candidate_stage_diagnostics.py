import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from benchmarks.expanded import p1_candidate_stage_diagnostics as d


def candidate(status="success"):
    return {"status":status,"source_hashes":{"hidden-truth/haplotypes.fasta":"a"*64},
            "uncovered_alignment":{"covered":{"output_sha256":"b"*64},
                                   "uncovered":{"output_sha256":"c"*64}}}


def terminal(folder, arm):
    folder.mkdir()
    (folder/"case.json").write_text("{}")
    doc={"sealed":True,"candidate":arm,"case_sha256":d.sha256(folder/"case.json"),
         "metrics":{"outputs":{"conseq.csv":{"sha256":"b"*64},
                              "conseq_all.csv":{"sha256":"c"*64}}}}
    (folder/"terminal_evidence.json").write_text(json.dumps(doc))
    (folder/"terminal_evidence.json.sha256").write_text(d.sha256(folder/"terminal_evidence.json"))
    return doc


class CandidateStageTests(unittest.TestCase):
    def test_sealed_pair_checks_both_stages_and_digest(self):
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp)/"case";a=candidate()
            doc=terminal(p,a)
            pin,outputs=d.sealed_outputs(p,a)
            self.assertEqual(pin,d.sha256(p/"terminal_evidence.json"))
            self.assertEqual(outputs,doc["metrics"]["outputs"])
            for field in ("covered","uncovered"):
                changed=candidate()
                changed["uncovered_alignment"][field]["output_sha256"]="d"*64
                with self.assertRaisesRegex(ValueError,"output differs"):
                    d.sealed_outputs(p,changed)
            (p/"terminal_evidence.json.sha256").write_text("0"*64)
            with self.assertRaisesRegex(ValueError,"digest differs"):
                d.sealed_outputs(p,a)

    def test_collect_preserves_failed_and_intermediate_only_status(self):
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp)
            (p/"results.jsonl").write_text('{"case_id":"x"}\n{"case_id":"y"}\n')
            a=candidate();terminal(p/"x",a)
            rows=[{"id":"x","results":{"ivanka":a}},
                  {"id":"y","results":{"ivanka":{"status":"failed","error":"guard"}}}]
            summary={"cohort_sha256":"d"*64,"frozen_results_sha256":"e"*64,
                     "attempted":2,"successful":1,"prelaunch_refusals":[]}
            with patch.object(d.readback,"collect",return_value=(rows,summary)), \
                 patch.object(d,"inspect",return_value={"truths":[{"classification":"covered_depth_deficit"}],
                           "intermediate_provenance":"retained_observation_only"}) as inspect:
                report=d.collect([p],"f"*40,"1"*64,data=p)
            self.assertEqual(report["counts"],{"covered_depth_deficit":1})
            self.assertEqual(report["failed"],[{"case":"y","status":"failed","error":"guard"}])
            self.assertFalse(report["admission_claim"])
            self.assertFalse(report["qualification_claim"])
            self.assertEqual(inspect.call_args.kwargs["uncovered_sha"],"c"*64)
