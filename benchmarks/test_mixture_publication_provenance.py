"""Prospective mixture source seals and cached historical score integrity."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from benchmarks import mixture_alignment as m
from benchmarks.assembler_bench import mixture_publication as p
from benchmarks.assembler_bench.version_publication import mixture_table_pins


class ProvenanceTests(unittest.TestCase):
    def test_seal_source_binding(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            seal={"schema":"ivanka.retention.terminal.v1","sealed":True,
                  "source_hashes":{"image":"image"},
                  "metrics":{"outputs":{"conseq.csv":{"sha256":"covered"},
                                        "nuc.csv":{"sha256":"nuc"}}}}
            path=folder/"terminal_evidence.json"
            path.write_text(json.dumps(seal))
            (folder/"terminal_evidence.json.sha256").write_text(m.digest(path))
            self.assertEqual(mixture_table_pins(folder,"covered",source_hashes={"image":"image"}),
                             {"nuc.csv":"nuc"})
            with self.assertRaisesRegex(ValueError,"source differs"):
                mixture_table_pins(folder,"covered",source_hashes={"image":"other"})
            with self.assertRaisesRegex(ValueError,"consensus differs"):
                mixture_table_pins(folder,"bad",source_hashes={"image":"image"})
            path.write_text("{}")
            with self.assertRaisesRegex(ValueError,"seal differs"):
                mixture_table_pins(folder,"covered",source_hashes={"image":"image"})

    def test_cache_rehashes_exact_table_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for name in ("nuc.csv","insertions.csv"):
                (root/name).write_text(name)
            prev={"nuc_sha256":m.digest(root/"nuc.csv"),
                  "insertions_sha256":m.digest(root/"insertions.csv")}
            job=("key",{},root,root,{}, {},prev)
            self.assertEqual(p.work(job),("key",prev,None))
            (root/"insertions.csv").write_text("other")
            _,value,error=p.work(job)
            self.assertIsNone(value)
            self.assertIn("cached mixture table drift",error)

    def test_covered_only_then_exact_uncovered_extension(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            data=root/"data";data.mkdir()
            truth=data/"truth";truth.write_text("truth")
            (data/"manifest.json").write_text(json.dumps({"hidden_truth_file":"truth",
                       "sha256":{"truth":m.digest(truth)}}))
            for name in ("nuc.csv","insertions.csv"):
                (root/name).write_text(name)
            pins={name:m.digest(root/name) for name in ("nuc.csv","insertions.csv")}
            base={"revision":m.REVISION,"truth_sha256":m.digest(truth),
                  "nuc_sha256":pins["nuc.csv"],"insertions_sha256":pins["insertions.csv"],
                  "nuc_provenance":"pinned","insertion_provenance":"pinned",
                  "covered":{"score":1,"output_sha256":"covered"},"uncovered":None}
            case={"canonical_alias":"H001","family":"equal_strains","outcome":"success",
                  "evidence_sha256":hashlib.sha256(b"receipt").hexdigest(),"input_sha256":"input"}
            version={"identity":"image","tool":"ivanka"}
            with patch.object(m,"evaluate",return_value=base):
                p.version_score(root,version,case,root,data,None,covered_pin="covered",table_pins=pins)
            target=root/"mixture"/(case["evidence_sha256"]+".json")
            self.assertIsNone(json.loads(target.read_text())["uncovered"])
            added={**base,"uncovered":{"score":2,"output_sha256":"uncovered"}}
            with patch.object(m,"evaluate",return_value=added):
                p.version_score(root,version,case,root,data,added,table_pins=pins)
            self.assertEqual(json.loads(target.read_text())["uncovered"],added["uncovered"])
            prior=target.read_bytes()
            (root/"nuc.csv").write_text("changed")
            p.version_score(root,version,case,root,data,added,table_pins=pins)
            self.assertEqual(target.read_bytes(),prior)
