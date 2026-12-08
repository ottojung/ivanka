"""Full marginal diagnostics remain additive and source-bound."""
from copy import deepcopy
from dataclasses import asdict
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock,patch

from benchmarks.assembler_bench import exact_likelihood as e
from benchmarks.assembler_bench import exact_likelihood_worker as w
from benchmarks.assembler_bench import metric_catalog_likelihood as catalog
from benchmarks.assembler_bench import current_mapping
from benchmarks.read_metrics_oracle import Config


def source(tool="ivanka"):
    return {"cohort":"real","alias":"R001","tool":tool,"image_sha256":"a"*64,
            "reads":{"R1":"b"*64,"R2":"c"*64},"covered_sha256":"d"*64,
            "receipt_file_sha256":"e"*64}


def base(tool="ivanka",uncovered=True):
    s=source(tool)
    stages={}
    for stage,file,pin in (("covered","conseq.csv",s["covered_sha256"]),
                           ("uncovered","conseq_all.csv","f"*64)):
        if stage=="uncovered" and not uncovered:
            stages[stage]={"status":"unavailable","source_sha256":{},"counts":{},"values":{},
                           "provenance":"no_verified_retained_stage"}
        else:
            stages[stage]={"status":"measured","source_sha256":{file:pin},
                           "counts":{"pairs":2},"values":{"seeded_mean_pair_nll_upper_bound":4.0},
                           "provenance":"execution_pinned"}
    return {"source":s,"config":asdict(Config()),"sampling":{"method":"bottom-k","sampled_pairs":2,
             "original_pair_count":2},"stages":stages}


def proof(b,stage="covered",value=3.0):
    return {"schema":e.SCHEMA,"policy":e.POLICY,"binding_sha256":e.digest(e.stage_binding(b,stage)),
            "implementation":e.SCIENCE,"cell_budget":e.CELL_BUDGET,"charged_cells":100,
            "pairs":2,"status":"measured","value":value}


def report(b,kind="archive"):
    tool=b["source"]["tool"]
    row={"alias":"R001","score":{tool:1},"failures":[],"diagnostics":{tool:{"score_keep":2.0}}}
    images={}
    if kind=="archive":
        row[e.archive.KEY]={tool:b}
        images[tool]=b["source"]["image_sha256"]
    else:
        s=b["source"]
        row["measurement_evidence"]={tool:{e.px.KEY:b,"image_sha256":s["image_sha256"],
                         "input_sha256":s["reads"],"output_sha256":s["covered_sha256"]}}
    real={"cohort":"real","tools":[tool],"images":images,"samples":[row]}
    combined={**deepcopy(real),"cohort":"combined"}
    combined["samples"][0]["alias"]="R-R001"
    return {"runs":[real,combined]}


class ExactProofTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root=Path(t.name)
        self.cache=e.Cache(self.root/"cache")

    def test_policy_science_hashes_and_new_catalogue(self):
        e.verify_implementation()
        self.assertEqual(set(catalog.catalog()),e.METRICS)
        for key in e.METRICS:
            m=current_mapping.catalog()[key]
            self.assertEqual(m["suggested_direction"],"lower")
            self.assertEqual(m["category"],"Read agreement")
            self.assertNotIn(key,e.px.METRICS)

    def test_exact_binding_is_stage_specific_and_immutable(self):
        b=base(uncovered=False)
        p=proof(b)
        self.assertTrue(self.cache.put(b,"covered",p))
        self.assertFalse(self.cache.put(b,"covered",p))
        self.assertEqual(self.cache.get(base(),"covered"),p)
        with self.assertRaisesRegex(ValueError,"immutable"):
            self.cache.put(b,"covered",proof(b,value=2))
        for field,value in (("image_sha256","1"*64),("receipt_file_sha256","2"*64),
                            ("covered_sha256","3"*64),("reads",{"R1":"4"*64,"R2":"5"*64})):
            mutated=deepcopy(b);mutated["source"][field]=value
            self.assertIsNone(self.cache.get(mutated,"covered"))
            with self.assertRaises(ValueError):
                e.validate(p,mutated,"covered")
        with self.assertRaises(ValueError):
            e.validate(p,base(),"uncovered")
        self.assertIsNone(self.cache.get(base(),"uncovered"))

    def test_missing_and_budget_not_approximate_or_zero(self):
        b=base()
        for bad in ({"value":True},{"value":-1},{"value":5},{"value":None},
                    {"pairs":1},{"charged_cells":e.CELL_BUDGET+1},
                    {"implementation":{}},{"cell_budget":1}):
            with self.subTest(bad=bad),self.assertRaises(ValueError):
                e.validate({**proof(b),**bad},b,"covered")
        refusal={**proof(b),"status":"budget_exceeded","value":None,
                 "charged_cells":e.CELL_BUDGET+1}
        self.cache.put(b,"covered",refusal)
        r=report(b)
        e.apply(r,self.cache)
        for run in r["runs"]:
            row=run["samples"][0]
            self.assertEqual(row[e.KEY]["ivanka"]["covered"],refusal)
            self.assertNotIn("covered_"+e.METRIC,row["diagnostics"]["ivanka"])
        zero=base();zero["sampling"].update(original_pair_count=0,sampled_pairs=0)
        zero["stages"]["covered"]["counts"]["pairs"]=0
        p={**proof(zero),"pairs":0,"charged_cells":0,"status":"no_reads","value":None}
        self.assertIsNone(e.validate(p,zero,"covered"))

    def test_publication_reads_each_binding_once_during_append(self):
        b=base(uncovered=False)
        p=proof(b)
        r=report(b)
        store=Mock()
        store.get.side_effect=[None,p]
        e.apply(r,store)
        self.assertEqual(store.get.call_count,1)
        self.assertNotIn(e.KEY,r["runs"][0]["samples"][0])
        self.assertNotIn(e.KEY,r["runs"][1]["samples"][0])
        store.get.side_effect=[p,None]
        store.get.reset_mock()
        e.apply(r,store)
        self.assertEqual(store.get.call_count,1)
        first,second=(run["samples"][0][e.KEY]["ivanka"]["covered"] for run in r["runs"])
        self.assertEqual(first,second)
        self.assertIsNot(first,second)

    def test_publication_retry_uses_one_coherent_observation(self):
        b=base(uncovered=False)
        prior={**proof(b),"status":"budget_exceeded","value":None,
               "charged_cells":e.CELL_BUDGET+1}
        retry={**prior,"schema":e.RETRY_SCHEMA,"cell_budget":e.RETRY_CELL_BUDGET,
               "charged_cells":e.CELL_BUDGET+2,"status":"measured","value":2.,
               "prior_refusal":prior}
        self.cache.put(b,"covered",prior)
        r=report(b)
        e.apply(r,self.cache)
        store=Mock()
        store.get.side_effect=[prior,retry]
        e.apply(r,store)
        self.assertEqual(store.get.call_count,1)
        for run in r["runs"]:
            self.assertEqual(run["samples"][0][e.KEY]["ivanka"]["covered"],prior)
        store.get.side_effect=[retry,prior]
        e.apply(r,store)
        for run in r["runs"]:
            self.assertEqual(run["samples"][0][e.KEY]["ivanka"]["covered"],retry)

    def test_larger_budget_retry_preserves_original_refusal(self):
        b=base()
        prior={**proof(b),"status":"budget_exceeded","value":None,
               "charged_cells":e.CELL_BUDGET+1}
        self.cache.put(b,"covered",prior)
        first=self.cache.path(prior["binding_sha256"]).read_bytes()
        r=report(b)
        e.apply(r,self.cache)
        retry={**prior,"schema":e.RETRY_SCHEMA,"cell_budget":e.RETRY_CELL_BUDGET,
               "status":"measured","value":2.0,"prior_refusal":prior,
               "charged_cells":e.CELL_BUDGET+2}
        self.assertTrue(e.is_budget_retry(prior,retry))
        self.assertTrue(self.cache.put(b,"covered",retry))
        self.assertFalse(self.cache.put(b,"covered",retry))
        self.assertEqual(self.cache.path(prior["binding_sha256"]).read_bytes(),first)
        self.assertEqual(self.cache.get(b,"covered"),retry)
        e.apply(r,self.cache)
        for run in r["runs"]:
            row=run["samples"][0]
            self.assertEqual(row[e.KEY]["ivanka"]["covered"],retry)
            self.assertEqual(row["diagnostics"]["ivanka"]["covered_"+e.METRIC],2.)
        for field,value in (("value",5.),("binding_sha256","1"*64),
                            ("charged_cells",e.CELL_BUDGET),
                            ("cell_budget",e.CELL_BUDGET),("prior_refusal",proof(b)),
                            ("status","no_reads")):
            with self.subTest(field=field),self.assertRaises(ValueError):
                e.validate({**retry,field:value},b,"covered")
        with self.assertRaises(ValueError):
            self.cache.put(b,"covered",{**retry,"value":1.})
        # The retry cannot survive without the exact original refusal.
        self.cache.path(prior["binding_sha256"]).unlink()
        with self.assertRaisesRegex(ValueError,"matching original refusal"):
            self.cache.get(b,"covered")

    def test_retry_can_refuse_without_publishing_a_number(self):
        b=base()
        prior={**proof(b),"status":"budget_exceeded","value":None,
               "charged_cells":e.CELL_BUDGET+1}
        retry={**prior,"schema":e.RETRY_SCHEMA,"cell_budget":e.RETRY_CELL_BUDGET,
               "charged_cells":e.RETRY_CELL_BUDGET+1,"prior_refusal":prior}
        with self.assertRaises(ValueError):
            self.cache.put(b,"covered",retry)
        self.cache.put(b,"covered",prior)
        self.cache.put(b,"covered",retry)
        r=report(b)
        e.apply(r,self.cache)
        self.assertNotIn("covered_"+e.METRIC,r["runs"][0]["samples"][0]["diagnostics"]["ivanka"])
        self.assertIsNone(e.validate(retry,b,"covered"))
        self.assertFalse(e.is_budget_retry(retry,retry))

    def test_retry_jobs_exclude_measured_and_new_sources(self):
        b=base()
        prior={**proof(b),"status":"budget_exceeded","value":None,
               "charged_cells":e.CELL_BUDGET+1}
        self.cache.put(b,"covered",prior)
        r=report(b)
        with patch.object(w.archive_pub,"validate_row"):
            ordinary=w.jobs(r,self.cache)
            retry=w.jobs(r,self.cache,retry_budget=True)
        self.assertEqual(ordinary[0][0]["stages"],["uncovered"])
        self.assertEqual(retry[0][0]["stages"],["covered"])
        self.assertEqual(retry[0][0]["prior_refusals"],{"covered":prior})

    def test_projection_is_additive_and_rejects_tampering(self):
        for kind,tool in (("archive","ivanka"),("px","minia")):
            b=base(tool);p=proof(b)
            self.cache.put(b,"covered",p)
            r=report(b,kind)
            self.assertEqual(e.apply(r,self.cache),2)
            for run in r["runs"]:
                row=run["samples"][0]
                self.assertEqual(row["score"][tool],1)
                self.assertEqual(row["diagnostics"][tool],{"score_keep":2.0,"covered_"+e.METRIC:3.0})
                self.assertEqual(e.base_proof(row,tool),b)
            self.assertEqual(e.apply(r,self.cache),2)
            for change in ("proof","metric","combined","image","failure"):
                bad=deepcopy(r);row=bad["runs"][0]["samples"][0]
                if change=="proof":row.pop(e.KEY)
                elif change=="metric":row["diagnostics"][tool]["covered_"+e.METRIC]=2
                elif change=="combined":
                    bad["runs"][1]["samples"][0].pop(e.KEY)
                    bad["runs"][1]["samples"][0]["diagnostics"][tool].pop("covered_"+e.METRIC)
                elif change=="image":
                    if kind=="archive":bad["runs"][0]["images"][tool]="wrong"
                    else:row["measurement_evidence"][tool]["image_sha256"]="wrong"
                else:row["failures"].append(tool)
                with self.subTest(kind=kind,change=change),self.assertRaises(ValueError):
                    e.validate_report(bad)

    def test_bad_cache_bytes_or_symlink_refused(self):
        b=base();p=proof(b);self.cache.put(b,"covered",p)
        file=self.cache.path(p["binding_sha256"])
        raw=json.loads(file.read_bytes())
        raw["proof"]["value"]=2
        file.write_text(json.dumps(raw))
        with self.assertRaisesRegex(ValueError,"digest differs"):
            self.cache.get(b,"covered")
        file.unlink();file.symlink_to(self.root/"missing")
        with self.assertRaisesRegex(ValueError,"unsafe"):
            self.cache.get(b,"covered")

    def test_case_shards_are_disjoint_and_stable_after_completion(self):
        groups=[]
        for index in range(20):
            b=base()
            b["source"]["alias"]=f"R{index:03}"
            groups.append([{"base":b,"stages":["covered"]}])
        shards=[w.select_groups(groups,limit=20,shard_count=4,shard_index=i)
                for i in range(4)]
        self.assertCountEqual([g[0]["base"]["source"]["alias"] for shard in shards for g in shard],
                              [g[0]["base"]["source"]["alias"] for g in groups])
        for i,shard in enumerate(shards):
            self.assertEqual(w.select_groups(groups[1:],limit=20,shard_count=4,shard_index=i),
                             [g for g in shard if g is not groups[0]])
            self.assertEqual(w.select_groups(groups,limit=1,shard_count=4,shard_index=i),
                             shard[:1])
        with self.assertRaises(ValueError):
            w.select_groups(groups,limit=1,shard_count=4,shard_index=4)

    def test_group_recomputation_is_mandatory(self):
        b=base()
        group=[{"base":b,"stages":["covered"]}]
        with patch.object(w,"measure_once",side_effect=[[{"covered":proof(b)}],[{"covered":proof(b,value=2)}]]):
            with self.assertRaisesRegex(ValueError,"recomputation differs"):
                w.measure_group(Mock(),self.cache,group)
        self.assertIsNone(self.cache.get(b,"covered"))
        with patch.object(w,"measure_once",return_value=[{"covered":proof(b)}]) as call:
            w.measure_group(Mock(),self.cache,group)
        self.assertEqual(call.call_count,2)
        self.assertEqual(self.cache.get(b,"covered"),proof(b))

    def test_group_reuse_is_cross_checked_by_authoritative_scalar(self):
        b1,b2=base(),base("minia")
        paths=[self.root/"r1",self.root/"r2"]
        for path in paths:
            path.write_text(path.name)
        pins={m:w.core.sha(p) for m,p in zip(("R1","R2"),paths,strict=True)}
        for b in (b1,b2):
            b["source"]["reads"]=pins
            for stage in e.STAGES:
                b["stages"][stage]["values"]["seeded_mean_pair_nll_upper_bound"]=100.0
        groups=[{"base":b,"stages":["covered"]} for b in (b1,b2)]
        class Source:
            def bind(self,job):
                return paths,{"covered":["ACGT"*50] if job["base"] is b1 else
                              ["ACGT"*50,"TGCA"*50]}
        pairs=[(("ACGT","IIII"),("ACGT","IIII"))]*2
        from benchmarks import read_metrics_exact_grouped as g
        from benchmarks import read_metrics_exact_factorized as evaluator
        with patch.object(w.oracle,"original_pair_sample",return_value=(pairs,2)), \
             patch.object(g,"evaluate_many",wraps=g.evaluate_many) as grouped, \
             patch.object(evaluator,"evaluate",wraps=evaluator.evaluate) as scalar:
            result=w.measure_group(Source(),self.cache,groups)
        self.assertEqual(grouped.call_count,1)
        self.assertEqual(scalar.call_count,2)
        for b,value in zip((b1,b2),result,strict=True):
            self.assertEqual(self.cache.get(b,"covered"),value["covered"])

    def test_group_common_pairs_and_identical_sequence_memoization(self):
        b1,b2=base(),base("minia")
        paths=[self.root/"r1",self.root/"r2"]
        for path in paths:
            path.write_text(path.name)
        pins={m:w.core.sha(p) for m,p in zip(("R1","R2"),paths,strict=True)}
        for b in (b1,b2):b["source"]["reads"]=pins
        jobs=[{"base":b,"stages":["covered","uncovered"]} for b in (b1,b2)]
        sources=Mock();sources.bind.return_value=(paths,{"covered":["ACGT"],"uncovered":["ACGT"]})
        pairs=[(("ACGT","IIII"),("ACGT","IIII"))]*2
        from benchmarks import read_metrics_exact_factorized as evaluator
        value={"schema":evaluator.SCHEMA,"config":asdict(Config()),"cell_budget":e.CELL_BUDGET,
               "seeded_status":"not_requested","qualification_claim":False,"charged_cells":0,
               "pairs":2,"components":1,"exact_status":"measured","exact_mean_pair_nll":3}
        with patch.object(w.oracle,"original_pair_sample",return_value=(pairs,2)), \
                patch.object(evaluator,"evaluate",return_value=value) as calc:
            output=w.measure_once(sources,jobs)
        self.assertEqual(calc.call_count,1)
        self.assertEqual(len(output),2)
        self.assertNotEqual(output[0]["covered"]["binding_sha256"],output[1]["covered"]["binding_sha256"])
        self.assertNotEqual(output[0]["covered"]["binding_sha256"],output[0]["uncovered"]["binding_sha256"])
        b2["source"]["reads"]["R1"]="wrong"
        with self.assertRaisesRegex(ValueError,"share original sample"):
            w.measure_once(sources,jobs)
