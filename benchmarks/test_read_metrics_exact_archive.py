from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock,patch

from benchmarks import read_metrics_exact_archive as a
from benchmarks import read_metrics_oracle as o


class ExactArchiveTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root=Path(tmp.name)
        self.paths=[root/"r1",root/"r2"]
        for p in self.paths:
            p.write_text("fixture"+p.name)
        self.covered=root/"conseq.csv"
        self.covered.write_text("fixture")
        self.pins={m:a.core.sha(p) for m,p in zip(("R1","R2"),self.paths,strict=True)}
        self.ar=Mock()
        self.ar.images={"ivanka":"i","iva":"j"}
        self.ar.global_pins={"manifest":"pin"}
        self.ar._global_pins.return_value=self.ar.global_pins
        self.bounds={}
        for tool in self.ar.images:
            source={"alias":"R001","cohort":"real","tool":tool,"reads":self.pins,
                    "covered_sha256":a.core.sha(self.covered)}
            self.bounds[tool]=(source,{"covered_score":5},self.paths,self.covered,None,None,None)
        self.ar.sources.side_effect=lambda alias,tool:self.bounds[tool]
        self.cfg=replace(o.Config(),max_pairs=1)
        self.pairs=[(("ACGT","IIII"),("TGCA","IIII"))]

    def measure(self,tools=("ivanka","iva")):
        with patch.object(a.oracle,"original_pair_sample",return_value=(self.pairs,10)) as sample, \
                patch.object(a.core,"read_stage",return_value=["ACGT"]), \
                patch.object(a.exact,"evaluate",return_value={"exact_status":"measured"}) as score:
            result=a.calibrate(self.ar,"R001",tools,self.cfg,cell_budget=30)
        sample.assert_called_once_with(*self.paths,1)
        self.assertEqual(score.call_count,len(result["results"]))
        for call in score.call_args_list:
            self.assertIs(call.args[1],self.pairs)
        return result

    def test_shared_sample_and_neutral_output(self):
        result=self.measure()
        self.assertEqual(result["sampled_pairs"],1)
        self.assertEqual(result["original_pairs"],10)
        self.assertFalse(result["qualification_claim"])
        self.assertEqual(set(result["results"]),{"ivanka","iva"})
        self.assertNotIn(str(self.covered),str(result))

    def test_unavailable_not_zero(self):
        def lookup(alias,tool):
            if tool=="iva":
                raise ValueError("private path")
            return self.bounds[tool]
        self.ar.sources.side_effect=lookup
        result=self.measure()
        self.assertEqual(result["unavailable"],[{"tool":"iva","reason":"ValueError"}])
        self.assertNotIn("private path",str(result))
        self.assertNotIn("iva",result["results"])

    def test_source_or_input_drift_refused(self):
        bad=({**self.bounds["iva"][0],"reads":{"R1":"wrong","R2":"wrong"}},*self.bounds["iva"][1:])
        self.bounds["iva"]=bad
        with self.assertRaisesRegex(ValueError,"exact shared input"):
            self.measure()
        with self.assertRaisesRegex(ValueError,"neutral archived alias"):
            a.calibrate(self.ar,"private-source",["ivanka"],self.cfg,cell_budget=30)
        with self.assertRaisesRegex(ValueError,"comparator roster"):
            a.calibrate(self.ar,"R001",["unknown"],self.cfg,cell_budget=30)

    def test_post_evaluation_source_recheck(self):
        good=self.bounds["ivanka"]
        bad=({**good[0],"covered_sha256":"changed"},*good[1:])
        self.ar.sources.side_effect=[good,bad]
        with self.assertRaisesRegex(ValueError,"source changed"):
            self.measure(("ivanka",))
