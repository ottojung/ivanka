import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from benchmarks.expanded import p1_admission_inventory as i
from benchmarks.expanded.p1_admission import SCHEMA, METHOD, digest
from benchmarks.expanded.p1_full464_controller import input_fingerprint


class InventoryTests(unittest.TestCase):
    def test_only_exact_truth_same_input_witnesses_can_select_replacements(self):
        parents={"a":{i.MATES[0]:"a"*64,i.MATES[1]:"b"*64,i.TRUTH:"c"*64},
                 "b":{i.MATES[0]:"1"*64,i.MATES[1]:"2"*64,i.TRUTH:"3"*64}}
        panel=[{"length":100,"truth_sha256":"d"*64}]
        truth=[dict(panel[0],called=95,matches=50,columns=100,
                    consensus_sha256="e"*64,trace_sha256="f"*64)]
        arm={"image_sha256":"4"*64,"output_sha256":"5"*64,
             "receipt_sha256":"6"*64,"truths":truth}
        entries={k:{"input_sha256":input_fingerprint(h),"truth_file_sha256":h[i.TRUTH],
                    "truth_panel":panel,"witnesses":{"iva":arm} if k=="a" else {}}
                 for k,h in parents.items()}
        def record(name,depth,first,second):
            hashes={**parents[name],i.MATES[0]:first*64,i.MATES[1]:second*64}
            return {"parent":name,"case":f"{name}-bg{depth}","depth":depth,
                    "status":"verified","tool":"haploflow","candidate_sha256":hashes,
                    "candidate_manifest_sha256":"7"*64,"image":"8"*64,
                    "case_sha256":"9"*64,"terminal_sha256":"0"*64,
                    "plan_sha256":"a"*64,"covered_output_sha256":"b"*64,
                    "evidence_root":"/fixture","meets_admission":True,
                    "admission":{"method":METHOD,"pass":True,"truth_panel":panel,
                                 "truth_file_sha256":hashes[i.TRUTH],
                                 "output_sha256":"b"*64,"truths":truth}}
        records=[record("a",180,"4","5"),record("b",240,"6","7"),record("b",180,"8","9")]
        with tempfile.TemporaryDirectory() as tmp, patch.object(i,"parent_rows",return_value=parents):
            root=Path(tmp);p=root/"original.json";r=root/"readback.json"
            p.write_text(json.dumps({"schema":SCHEMA,"method":METHOD,"cohort_sha256":i.PARENT,"cases":entries}))
            def run(tool="haploflow"):
                r.write_text(json.dumps({"schema":i.READBACK_SCHEMA,"tool":tool,
                                         "plan_sha256":"a"*64,"records":records}))
                return i.select(root,p,digest(p.read_bytes()),[(r,digest(r.read_bytes()))])
            result=run()
            self.assertEqual(result["counts"],{"original_witness":1,"replacement_witness":1})
            self.assertIsNone(result["rows"][0]["replacement"])
            self.assertEqual(result["rows"][1]["replacement"]["depth"],180)
            self.assertTrue(result["all_witnessed"])
            self.assertFalse(result["cohort_adopted"])
            self.assertFalse(result["p1_pass"])
            # Intent 024: the Ivanka candidate never witnesses a replacement.
            with self.assertRaisesRegex(ValueError,"candidate never witnesses"):run("ivanka")
            records[-1]["admission"]["truth_file_sha256"]="0"*64
            with self.assertRaisesRegex(ValueError,"identity differs"):run()


class CandidateWitnessTests(unittest.TestCase):
    def test_original_ivanka_only_witness_leaves_case_outstanding(self):
        parents={"a":{i.MATES[0]:"a"*64,i.MATES[1]:"b"*64,i.TRUTH:"c"*64}}
        panel=[{"length":100,"truth_sha256":"d"*64}]
        truth=[dict(panel[0],called=95,matches=50,columns=100,
                    consensus_sha256="e"*64,trace_sha256="f"*64)]
        arm={"image_sha256":"4"*64,"output_sha256":"5"*64,
             "receipt_sha256":"6"*64,"truths":truth}
        entries={"a":{"input_sha256":input_fingerprint(parents["a"]),
                      "truth_file_sha256":parents["a"][i.TRUTH],
                      "truth_panel":panel,"witnesses":{"ivanka":arm}}}
        with tempfile.TemporaryDirectory() as tmp, patch.object(i,"parent_rows",return_value=parents):
            p=Path(tmp)/"original.json"
            p.write_text(json.dumps({"schema":SCHEMA,"method":METHOD,"cohort_sha256":i.PARENT,"cases":entries}))
            result=i.select(Path(tmp),p,digest(p.read_bytes()),[])
        self.assertEqual(result["counts"],{"outstanding":1})
        self.assertEqual(result["rows"][0]["original_witnesses"],[])
        self.assertFalse(result["all_witnessed"])
