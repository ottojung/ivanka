"""Automatic queue and immutable independently verified metric cache."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock
from benchmarks.assembler_bench import read_metrics_cache as c
from benchmarks.assembler_bench import read_metrics_worker as w
from benchmarks.assembler_bench import read_metrics_archive_publication as archive
from benchmarks.assembler_bench import read_metrics_publication as px
from benchmarks.assembler_bench import run_storage


class MetricCacheTests(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.cache=c.Cache(self.root/"cache")
        self.src={"tool":"ivanka","alias":"R001","cohort":"real","image_sha256":"a"*64}
        self.proof={"source":self.src,"value":1}
        self.name=c.token(self.src)

    def test_atomic_immutable_proof(self):
        self.assertTrue(self.cache.put("archive",self.proof))
        self.assertFalse(self.cache.put("archive",self.proof))
        self.assertEqual(self.cache.entries("archive"),{self.name:self.proof})
        with self.assertRaisesRegex(ValueError,"immutable"):
            self.cache.put("archive",{**self.proof,"value":2})
        p=self.cache.path("archive",self.name)
        d=json.loads(p.read_bytes())
        d["proof"]["value"]=2
        p.write_text(json.dumps(d))
        with self.assertRaisesRegex(ValueError,"invalid metric cache"):
            self.cache.get("archive",self.name)

    def test_refuses_unsafe_path(self):
        with self.assertRaises(ValueError):
            self.cache.path("archive","../anything")
        p=self.root/"public"
        p.mkdir(mode=0o755)
        with self.assertRaises(ValueError):
            c.Cache(p)
        link=self.cache.path("archive",self.name)
        link.symlink_to(self.root/"elsewhere")
        with self.assertRaises(ValueError):
            self.cache.get("archive",self.name)

    def test_queue_from_successful_canonical_rows_only(self):
        site=self.root/"site"
        (site/"data").mkdir(parents=True)
        row={"alias":"R001","score":{"ivanka":1,"minia":2,"iva":3,"abyss":None},
             "failures":["iva"],"diagnostics":{"ivanka":{"covered_alignment_score":4}}}
        run={"cohort":"real","tools":["ivanka","minia","iva","abyss"],
             "images":{"ivanka":"a"*64},"samples":[row]}
        report={"runs":[run,{**run,"cohort":"combined"}]}
        case={"cohort":"real","canonical_alias":"R001","outcome":"success",
              "image_sha256":"b"*64,"source_commit":"c"*40,"adapter_commit":"d"*40,
              "input_sha256":{"R1":"e"*64,"R2":"f"*64},"output_sha256":"0"*64}
        run_storage.write_bytes(site,json.dumps(report).encode())
        (site/"data/assembler-evidence.json").write_text(json.dumps(
            {"assemblers":[{"id":"minia","cases":[case]}]}))
        jobs=c.jobs_from_site(site)
        self.assertEqual({j["tool"] for j in jobs},{"ivanka","minia"})
        self.assertEqual(next(j for j in jobs if j["tool"]=="ivanka")["covered_score"],4)
        self.cache.queue(jobs)
        self.assertEqual(self.cache.jobs(),jobs)
        self.assertEqual(w.grouped(self.cache,set()),[jobs])
        with self.assertRaises(ValueError):
            self.cache.queue(jobs+jobs)
        row[archive.KEY]={"ivanka":self.proof}
        case[px.KEY]={"verified":True}
        run_storage.write_bytes(site,json.dumps(report).encode())
        (site/"data/assembler-evidence.json").write_text(json.dumps(
            {"assemblers":[{"id":"minia","cases":[case]}]}))
        self.assertEqual(c.jobs_from_site(site),[])

    def test_archive_requires_two_equal_computations(self):
        archive_mock=Mock()
        job={**self.src,"token":self.name,"covered_score":1}
        report={"source":self.src,"archive":{"covered_score":1}}
        archive_mock.collect_many.side_effect=[{"ivanka":report},{"ivanka":{**report,"different":True}}]
        with self.assertRaisesRegex(ValueError,"recomputation differs"):
            w.measure_archive(archive_mock,self.cache,[job])
        self.assertFalse(self.cache.exists("archive",self.name))
        self.assertEqual(archive_mock.collect_many.call_count,2)

    def test_px_requires_two_equal_computations_and_matching_receipt(self):
        from unittest.mock import patch
        job={**self.src,"token":self.name,"source_commit":"a"*40,"adapter_commit":"b"*40}
        report={"source":self.src}
        with patch.object(w,"source_paths",return_value=["r1","r2"]), patch.object(w.px,"collect_many",side_effect=[{w.px_id(job):report},{w.px_id(job):{**report,"different":True}}]) as m:
            with self.assertRaisesRegex(ValueError,"recomputation differs"):
                w.measure_px(Mock(),self.root,None,self.cache,[job])
            self.assertEqual(m.call_count,2)
        self.assertFalse(self.cache.exists("px",self.name))
