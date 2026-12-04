import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from benchmarks.expanded import p1_identity_retry as r


class IdentityRetryTests(unittest.TestCase):
    def test_narrow_failure_predicate(self):
        row={"guard":{"status":"fail_closed"}}
        arm={"status":"failed","error":"identity_lost","guard_error":"identity_lost",
             "score":None,"exit_code":None,"returncode":None,"per_truth":{}}
        self.assertTrue(r.identity_loss(row,arm))
        for change in ({"error":"timeout"},{"score":0},{"returncode":1},
                       {"per_truth":{"x":0}},{"guard_teardown_error":"unknown"}):
            self.assertFalse(r.identity_loss(row,{**arm,**change}))
        self.assertFalse(r.identity_loss({"guard":{"status":"completed"}},arm))

    def test_review_preserves_both_attempts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); old=root/"original"; new=root/"retry"; new.mkdir()
            (new/"results.jsonl").write_text("{}\n")
            pin=r.sha256(new/"results.jsonl")
            proof={"case":"clonal-s000","input_sha256":"a"*64,"batch":str(old),
                   "case_sha256":"b"*64,"terminal_sha256":"c"*64,"ledger_sha256":"d"*64,
                   "cid":"e"*64,"reason":"identity_lost"}
            doc={"schema":r.SCHEMA,"source":"1"*40,"image":"2"*64,"original":proof,
                 "frozen_results_sha256":"3"*64}
            p=root/"proposal.json";p.write_text(json.dumps(doc))
            pp=r.sha256(p)
            verified={**proof,"batch":str(new),"cid":"f"*64,"ledger_sha256":pin}
            with patch.object(r,"proposal",return_value=doc), patch.object(r,"known_inputs",return_value={}), \
                 patch.object(r,"singleton",return_value=({},{"status":"success","score":9000},verified)) as one:
                report=r.review(p,pp,new,pin,"operator")
                self.assertTrue(report["successful_reexecution"])
                self.assertFalse(report["matrix_replaced"])
                self.assertFalse(report["historical_cause_proven"])
                self.assertEqual(report["original"],proof)
                for change in ({"cid":proof["cid"]},{"case":"clonal-s001"},
                               {"input_sha256":"0"*64},{"ledger_sha256":"0"*64}):
                    one.return_value=({},{"status":"success"},{**verified,**change})
                    with self.assertRaisesRegex(ValueError,"fresh same-input"):
                        r.review(p,pp,new,pin,"operator")
                with self.assertRaisesRegex(ValueError,"reviewer"):
                    r.review(p,pp,new,pin," ")
                with self.assertRaisesRegex(ValueError,"pin differs"):
                    r.review(p,"0"*64,new,pin,"operator")
