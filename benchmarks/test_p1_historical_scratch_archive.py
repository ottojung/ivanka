import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from benchmarks.expanded import p1_historical_scratch_archive as a
from benchmarks.assembler_bench import px_attempt_retention as r
from benchmarks import compressed_tables as codec


class HistoricalScratchTests(unittest.TestCase):
    def test_pinned_successful_batch_only_and_lossless_replay(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp).resolve()
            root, batch, data=(base/n for n in ("root","batch","data"))
            for p in (root,batch,data):
                p.mkdir()
            (root/"state/parallel-arm-locks").mkdir(parents=True)
            (root/".global-worker.lock").touch()
            case="clonal-s000"
            folder=batch/case
            scratch=folder/"scratch"
            scratch.mkdir(parents=True)
            plain=scratch/"temp.sam"
            plain.write_bytes(b"ACGT"*200000)
            expected=(r._sha(plain),plain.stat().st_size)
            final=scratch/"conseq.csv"
            final.write_text("scientific output")
            row={"case_id":case,"result":{"status":"success","final_dominant":{"conseq_csv_sha256":r._sha(final)}},"guard":{"lease":"l"}}
            def write(p,x):
                p.write_text(json.dumps(x)+"\n")
            write(folder/"case.json",row)
            write(batch/"results.jsonl",row)
            write(batch/"prepared_manifest.json",{"explicit_case_list":[case],
                "paths":{"evidence_root":str(batch),"lease_root":str(root)},
                "truth_used_at_assembly_time":False,"candidate_source_commit":"source",
                "candidate_image":"image"})
            mp=r._sha(batch/"prepared_manifest.json")
            lp=r._sha(batch/"results.jsonl")
            write(batch/"summary.json",{"cases_completed":[case],
                "prepared_manifest_sha256":mp,"spawned":True})
            write(data/"cohort.json",{"cases":[{"id":case,"sha256":{}}]})
            with patch.dict(a.PINS,{"cohort.json":r._sha(data/"cohort.json")}), \
                 patch.object(a,"terminal_cid",return_value="a"*64), \
                 patch.object(a,"verify_row"), \
                 patch.object(a,"_active_fds",return_value=None), \
                 patch.object(a.lease,"events",return_value=[{"lease":"l","state":"active","cid":"a"*64},
                     {"lease":"l","state":"released","cid":"a"*64}]):
                def run(**kwargs):
                    return list(a.archive(batch,root,data,mp,lp,**kwargs))[0]
                self.assertGreater(run(dead=lambda *_:True)["allocated_bytes"],0)
                self.assertTrue(plain.exists())
                self.assertIn("refused",run(apply=True,dead=lambda *_:False))
                self.assertTrue(plain.exists())
                result=run(apply=True,dead=lambda *_:True)
                self.assertIn("reclaimed_bytes",result,result)
                self.assertGreater(result["reclaimed_bytes"],0)
                self.assertFalse(plain.exists())
                self.assertEqual(codec.logical_digest(plain,format=codec.SCRATCH_FORMAT),expected)
                self.assertEqual(final.read_text(),"scientific output")
                self.assertEqual(run(apply=True,dead=lambda *_:True)["reclaimed_bytes"],0)
                with self.assertRaisesRegex(ValueError,"pin differs"):
                    list(a.archive(batch,root,data,mp,"0"*64))
