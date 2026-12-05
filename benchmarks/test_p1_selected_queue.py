import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
from scripts import p1_selected_queue as q


class LaneTests(unittest.TestCase):
    def fixture(self, path):
        f=path/"pin";f.write_text("pin");h=q.core.sha(f)
        b={"tool":"ivanka","kind":"original","source":"a"*40,"image":"b"*64,
           "runner_path":str(f),"runner_sha256":h,"receipt_path":str(f),"receipt_sha256":h,"cases":["x"]}
        inv={"schema":q.selected.SCHEMA,"all_witnessed":True,"cohort_adopted":False,
             "original_candidate_cases":["x"],"replacement_candidate_cases":[],
             "replacement_rival_pending_groups":[]}
        d={"schema":q.SCHEMA,"qualification_claim":False,"owner":"test","slots":1,"batches":[b]}
        return d,inv

    def test_duplicate_and_nonselected_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            d,inv=self.fixture(Path(tmp))
            self.assertEqual(q.validate(d,inv),{("ivanka","x")})
            d["batches"]*=2
            with self.assertRaisesRegex(ValueError,"duplicate"):
                q.validate(d,inv)
            d["batches"]=d["batches"][:1]
            d["batches"][0]["cases"]=["y"]
            with self.assertRaisesRegex(ValueError,"roster"):
                q.validate(d,inv)

    def test_prelaunch_wait_is_bounded_and_pinned(self):
        with tempfile.TemporaryDirectory() as tmp:
            d,inv=self.fixture(Path(tmp))
            b=d["batches"][0]
            cmd=q.command(d,b,Path(tmp)/"out",Path(tmp),0)
            self.assertEqual(cmd[cmd.index("--original-admission-wait-seconds")+1],"600")
            d["admission_wait_seconds"]=1800
            q.validate(d,inv)
            cmd=q.command(d,b,Path(tmp)/"out",Path(tmp),0)
            self.assertEqual(cmd[cmd.index("--original-admission-wait-seconds")+1],"1800")
            for wait in (0,3601,True,600.5):
                d["admission_wait_seconds"]=wait
                with self.assertRaisesRegex(ValueError,"prelaunch wait"):
                    q.validate(d,inv)

    def test_unsealed_prior_batch_blocks_without_retry(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);d,_=self.fixture(p)
            out=p/"out";out.mkdir();(out/"batch-0000").mkdir()
            execute=Mock()
            with self.assertRaises(FileNotFoundError):
                q.run(d,out,p,"pin",execute=execute)
            execute.assert_not_called()

    def test_completed_batch_reused_and_tampering_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);d,_=self.fixture(p);out=p/"out"
            def execute(*args,**kwargs):
                b=out/"batch-0000";b.mkdir()
                (b/"campaign.json").write_text("{}")
                (b/"controller-summary.json").write_text("{}")
            worker=Mock(side_effect=execute)
            verify=Mock(return_value={"records":[]})
            self.assertEqual(q.run(d,out,p,"pin",execute=worker,verify=verify),0)
            self.assertEqual(q.run(d,out,p,"pin",execute=worker,verify=verify),0)
            self.assertEqual(worker.call_count,1)
            self.assertEqual(verify.call_count,1)
            (out/"readback-0000.json").write_text("changed")
            with self.assertRaisesRegex(ValueError,"receipt drift"):
                q.run(d,out,p,"pin",execute=worker,verify=verify)
