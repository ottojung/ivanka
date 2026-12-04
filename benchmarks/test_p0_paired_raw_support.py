"""A raw pair audit must join exact current and archived source evidence."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from benchmarks.expanded import p0_paired_raw_support as r


class P0PairedRawSupportTests(unittest.TestCase):
    def test_input_binding_and_score_replay(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve()
            case="physical-canary-R001"
            batch=root/"batch"
            folder=batch/case
            staged=batch/"physical-inputs"/case
            staged.mkdir(parents=True);folder.mkdir()
            hashes={"reads/R1.fastq.gz":"a"*64,"reads/R2.fastq.gz":"b"*64}
            (staged/"manifest.json").write_text(json.dumps(
                {"id":case,"sha256":hashes,"hidden_truth_file":None}))
            row={"case_id":case,"case_hashes":hashes}
            (batch/"results.jsonl").write_text(json.dumps(row)+"\n")
            (folder/"case.json").write_text(json.dumps(row))
            arm={"status":"success","score":2,"output_sha256":{"conseq.csv":"c"*64}}
            old={"score":3,"conseq_sha256":"d"*64,"receipt_sha256":"e"*64}
            witness=[{"sha256":hashes[k]} for k in sorted(hashes)]
            index={"finger":({},witness,{},"key")}
            def audit(paths,pins,**kw):
                self.assertEqual(pins,{"left_consensus":"c"*64,"right_consensus":"d"*64,
                                       "read1":"a"*64,"read2":"b"*64})
                self.assertEqual(paths["read1"],staged/"reads/R1.fastq.gz")
                return {"test":True}
            def check():
                return r.audit_batch(batch,"image","commit",root,{},index,root,
                                     scorer=lambda _: (3,"d"*64),audit=audit)
            with patch.object(r,"batch_rows",return_value=[("R001","finger",arm)]), \
                 patch.object(r,"bound_archive",return_value=old):
                self.assertTrue(check()["raw_support"]["test"])
                old["score"]=4
                with self.assertRaisesRegex(ValueError,"archived score"):
                    check()
                old["score"]=3
                witness[1]["sha256"]="0"*64
                with self.assertRaisesRegex(ValueError,"original read evidence"):
                    check()

    def test_explicit_original_source_without_staging(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve()
            hashes={"reads/R1.fastq.gz":"a"*64,"reads/R2.fastq.gz":"b"*64}
            case="physical-canary-R001"
            spec=root/"spec.json"
            spec.write_text(json.dumps({"cases":{case:{
                "reads_dir":str(root),"r1":"original1.gz","r2":"original2.gz",
                "r1_sha256":"a"*64,"r2_sha256":"b"*64}}}))
            pin=r.sha256(spec)
            paths,source=r.read_paths(root,case,hashes,physical_spec=spec,spec_sha256=pin)
            self.assertEqual(paths,[root/"original1.gz",root/"original2.gz"])
            self.assertEqual(source,{"kind":"pinned_original_spec","sha256":pin})
            with self.assertRaisesRegex(ValueError,"supplied together"):
                r.read_paths(root,case,hashes,physical_spec=spec)
            with self.assertRaisesRegex(ValueError,"pin differs"):
                r.read_paths(root,case,hashes,physical_spec=spec,spec_sha256="0"*64)
            with self.assertRaisesRegex(ValueError,"original read evidence"):
                r.read_paths(root,case,dict(hashes,**{"reads/R1.fastq.gz":"c"*64}),
                             physical_spec=spec,spec_sha256=pin)
