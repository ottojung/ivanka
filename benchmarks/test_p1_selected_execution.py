import unittest
from unittest.mock import patch
from benchmarks.expanded import p1_selected_execution as s


class SelectionExecutionTests(unittest.TestCase):
    def test_replacement_requires_its_own_rival_input(self):
        chosen = {"case":"x-bg180","plan_sha256":"a"*64,
                  "candidate_sha256":{"reads":"b"*64},"candidate_manifest_sha256":"c"*64,
                  "plan_path":"/plan","candidate_root":"/input","input_sha256":"d"*64}
        contract = {"image":"e"*64,"source":"f"*40,"receipt_path":"/att","receipt_sha256":"0"*64}
        record = {**chosen,"status":"verified","image":contract["image"],
                  "source_commit":contract["source"]}
        self.assertTrue(s.matching_record(record,chosen,contract))
        for changed in ({"case":"x"}, {"candidate_sha256":{"reads":"a"*64}},
                        {"image":"1"*64}, {"source_commit":"2"*40},
                        {"candidate_manifest_sha256":"3"*64}, {"status":"deferred"}):
            self.assertFalse(s.matching_record({**record,**changed},chosen,contract))

    def test_plan_never_reuses_parent_rivals_on_replacement(self):
        rows = [{"parent":"a","status":"original_witness"},
                {"parent":"b","status":"replacement_witness"},
                {"parent":"c","status":"outstanding"}]
        inputs = {"b":{"case":"b-bg180","plan_sha256":"p","plan_path":"/plan",
                       "candidate_root":"/inputs","candidate_sha256":{},"input_sha256":"h"}}
        contracts = {tool:{"image":tool,"source":"source"} for tool in ("iva","spades")}
        result = s.plan_tasks(rows, inputs, contracts,{("b","spades"):{"status":"failed"}})
        self.assertEqual(result["original_candidate_cases"],["a"])
        self.assertEqual(result["unresolved_parents"],["c"])
        self.assertEqual(result["replacement_rival_pending_groups"],[
            {"tool":"iva","image":"iva","source":"source","plan_path":"/plan",
             "plan_sha256":"p","cases":["b-bg180"]}])
        self.assertEqual(result["counts"]["existing_replacement_rivals"],1)

    def test_conflicting_terminal_evidence_refused(self):
        chosen = {"case":"x-bg180","plan_sha256":"a","candidate_sha256":{},
                  "candidate_manifest_sha256":"c"}
        contract = {"image":"i","source":"s"}
        record = {**chosen,"parent":"x","status":"verified","image":"i","source_commit":"s"}
        doc = {"calibration_readback_sha256":{"first":"a","second":"b"}}
        reports = [{"tool":"iva","records":[record]},{"tool":"iva","records":[record]}]
        with patch.object(s.inventory,"read_pinned",side_effect=reports):
            proofs = iter([{"case_sha256":"a"},{"case_sha256":"b"}])
            with self.assertRaisesRegex(ValueError,"conflicting measured"):
                s.existing_rivals(doc,{"x":chosen},{"iva":contract},verify=lambda *_:next(proofs))
