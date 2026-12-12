import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from benchmarks.expanded import p1_admission as a
from benchmarks.expanded.gate_metrics import p1_bounds, compare_cohort
from benchmarks.expanded.adapters import ASSEMBLERS


class AdmissionTests(unittest.TestCase):
    def test_exact_thresholds(self):
        self.assertTrue(a.meets(100,90,50,100))
        self.assertFalse(a.meets(100,89,89,100))
        self.assertFalse(a.meets(100,100,49,100))
        self.assertFalse(a.meets(100,100,50,101))
        self.assertFalse(a.meets(100,101,100,100))
        self.assertFalse(a.meets(100,100,100,99))
        self.assertFalse(a.meets(0,0,0,0))
        self.assertTrue(a.meets(9719,9085,9085,9719))
        self.assertFalse(a.meets(9719,8451,8451,9719))
        self.assertTrue(a.meets(101,91,91,101))
        self.assertFalse(a.meets(101,90,90,101))

    def test_alignment_counts_and_no_fragment_pooling(self):
        self.assertEqual(a.aligned_counts("ACGT","AC-GT","ACG-T"),
                         {"length":4,"called":3,"matches":3,"columns":5})
        # Only consensus terminal overhang is ignored; it must not dilute the
        # identity denominator with columns outside the generating truth.
        self.assertEqual(a.aligned_counts("ACGT","TTACGTGG","--ACGT--"),
                         {"length":4,"called":4,"matches":4,"columns":4})
        self.assertTrue(a.meets(4,4,4,4))
        truth = "ACGT"*25
        self.assertIsNone(a.best_witness(truth,["ACGT"*15,"ACGT"*10]))
        self.assertIsNone(a.best_witness(truth,["ACGT"*22+"XXXXXXX"]))
        self.assertIsNotNone(a.best_witness(truth,["TT"+truth+"GG"]))
        self.assertIsNotNone(a.best_witness(truth,["ACGT"*22+"AC"]))
        self.assertIsNone(a.best_witness(truth,["ACGT"*22+"A"]))

    def test_roster(self):
        p=Path(__file__).parent/"assembler_bench/exploratory_candidates.json"
        self.assertEqual(a.ROSTER,set(ASSEMBLERS)|{r["id"] for r in json.loads(p.read_text())["candidates"]})
        self.assertEqual(len(a.ROSTER),17)

    def test_same_assembler_all_truths_and_digest_bound(self):
        panel=[{"length":100,"truth_sha256":x*64} for x in ("a","b")]
        def witness(p):
            return {**p,"called":90,"matches":50,"columns":100,
                    "consensus_sha256":"c"*64,"trace_sha256":"d"*64}
        entry={"input_sha256":"e"*64,"truth_file_sha256":"f"*64,
               "truth_panel":panel,"witnesses":{}}
        doc={"schema":a.SCHEMA,"method":a.METHOD,"cohort_sha256":"1"*64,
             "cases":{"sample":entry}}
        arm={"image_sha256":"2"*64,"output_sha256":"3"*64,"receipt_sha256":"4"*64}
        row={"id":"sample","input_sha256":"e"*64,"truth_validation":{"cohort_sha256":"1"*64}}
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"registry.json"
            def load():
                data=json.dumps(doc).encode()
                p.write_bytes(data)
                return a.AdmissionRegistry(p,a.digest(data))
            self.assertEqual(load().witness(row),[])
            entry["witnesses"]={"skesa":{**arm,"truths":[witness(panel[0])]},
                                "iva":{**arm,"truths":[witness(panel[1])]}}
            with self.assertRaises(ValueError):load()
            entry["witnesses"]={"skesa":{**arm,"truths":[witness(t) for t in panel]}}
            # A failed arm contributes no qualifying truth evidence and must
            # not be able to reject an otherwise valid admission witness.
            row["results"]={"iva":{"status":"failed","per_truth":{
                "truth_0":{"length":1,"truth_sha256":"0"*64}}}}
            self.assertEqual(load().witness(row),["skesa"])
            row.pop("results")
            # Intent 024: a signed Ivanka row is kept as history but never
            # makes the case reconstructable on its own.
            entry["witnesses"]={"ivanka":entry["witnesses"]["skesa"]}
            self.assertEqual(load().witness(row),[])
            entry["witnesses"]["skesa"]=entry["witnesses"]["ivanka"]
            self.assertEqual(load().witness(row),["skesa"])
            entry["witnesses"]={"skesa":entry["witnesses"]["skesa"]}
            with self.assertRaises(ValueError):load().witness(dict(row,input_sha256="0"*64))
            with self.assertRaises(ValueError):a.AdmissionRegistry(p,"0"*64)
            entry["witnesses"]={"micall-remap":entry["witnesses"]["skesa"]}
            with self.assertRaises(ValueError):load()

    def test_all_truths_in_assessment(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);truth=root/"truth.fasta"
            truth.write_text(">major\n"+"ACGT"*25+"\n>minor\n"+"A"*100+"\n")
            covered={"sha256":"a"*64,"sequences":["ACGT"*25]}
            with patch.object(a,"read_final",return_value=covered):
                r=a.assess(root,truth,expected_output="a"*64,
                           expected_truth=a.digest(truth.read_bytes()))
                self.assertFalse(r["pass"])
                self.assertIsNotNone(r["truths"][0])
                self.assertIsNone(r["truths"][1])


class P1BoundsTests(unittest.TestCase):
    def test_90pct_inclusive_no_worst_floor(self):
        def arm(score):return {"status":"success","score":score}
        rivals={"iva":arm(100),"spades":arm(99)}
        args={"multi":False,"competitors":tuple(rivals)}
        self.assertEqual(p1_bounds("s",arm(90),rivals,**args),[])
        self.assertEqual(p1_bounds("s",arm(89.99),rivals,**args),
                         ["s:ivanka_below_90pct_best_competitor"])

    def test_unweighted_psi_without_um_and_px_not_a_rival(self):
        def arm(score):return {"status":"success","score":score}
        rows=[{"id":str(i),"results":{"ivanka":arm(100+v),"iva":arm(100),"skesa":arm(10000)}}
              for i,v in enumerate((20,20,-5))]
        report=compare_cohort(rows,("iva",),p1=True)
        self.assertTrue(report["pass"])
        self.assertEqual(report["comparisons"]["iva"]["score_pairs"],3)
        self.assertNotIn("skesa",report["comparisons"])
        self.assertNotIn("weighted_alignment_pairs",report["comparisons"]["iva"])
        self.assertEqual(report["per_case"][2]["errors"],[])

    def test_gate_requires_independent_admission_not_old_9000(self):
        from benchmarks.expanded.gate import summarize_gate, MULTITRUTH_SCORE_ORIGIN
        truth={"score":60,"length":100,"fraction":.6,"truth_sha256":"a"*64,"nominal_abundance":1.0}
        proof={"schema":"ivanka.mixed_viral_truth_validation.v4","split":"development",
               "seed_start":0,"normal_pairs":10000,"min_abundance":.15,
               "scoring_method":"balanced_abundant_truths_v1","mixed_source_sha256":"b"*64,
               "valid":True,"cohort_sha256":"c"*64,"verification_sha256":"d"*64}
        def arm(score,image):
            return {"status":"success","score":score,"score_origin":MULTITRUTH_SCORE_ORIGIN,
                    "sha256":image*64,"per_truth":{"truth_0":dict(truth,score=score/100,fraction=score/10000)}}
        row={"id":"sample","cohort":"synthetic","family":"f","input_sha256":"e"*64,
             "truth_validation":proof,"results":{"ivanka":arm(6000,"1"),"iva":arm(5000,"2")}}
        options=dict(real_count=1,synthetic_seeds=1,families=("f",),cohorts=("synthetic",))
        report=summarize_gate([row],**options)
        self.assertFalse(report["pass"])
        self.assertIn("sample:synthetic_reconstructability_not_demonstrated",report["errors"])
        with tempfile.TemporaryDirectory() as tmp:
            panel=[{"length":100,"truth_sha256":"a"*64}]
            data={"schema":a.SCHEMA,"method":a.METHOD,"cohort_sha256":"c"*64,
                  "cases":{"sample":{"input_sha256":"e"*64,"truth_file_sha256":"f"*64,
                  "truth_panel":panel,"witnesses":{"skesa":{"image_sha256":"3"*64,
                  "output_sha256":"4"*64,"receipt_sha256":"5"*64,"truths":[dict(panel[0],called=90,
                  matches=50,columns=100,consensus_sha256="6"*64,trace_sha256="7"*64)]}}}}}
            p=Path(tmp)/"witness.json";p.write_text(json.dumps(data))
            registry=a.AdmissionRegistry(p,a.digest(p.read_bytes()))
            report=summarize_gate([row],admission_registry=registry,**options)
            self.assertTrue(report["pass"],report["errors"])
            self.assertEqual(report["synthetic_admission_length"], .90)
            self.assertEqual(report["synthetic_admission_witnesses"],{"sample":["skesa"]})
            self.assertEqual(report["comparisons"]["synthetic"]["iva"]["score_pairs"],1)
            self.assertFalse(report["release_gate_pass"])
