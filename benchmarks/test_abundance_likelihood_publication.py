"""Exact-component fit evidence is distinct and fail-closed."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock,patch

from benchmarks.assembler_bench import abundance_likelihood as m
from benchmarks.assembler_bench import abundance_likelihood_worker as w
from benchmarks.assembler_bench import exact_likelihood as e
from benchmarks.test_exact_likelihood_publication import base,report,proof

PAIRS=[(("ACGT","IIII"),("ACGT","IIII"))]*2


class AbundanceProofTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root=Path(t.name)
        self.cache=m.Cache(self.root/"cache")

    def test_science_hashes_and_distinct_identity(self):
        m.verify_implementation()
        b=base()
        p=m.evaluate(b,"covered",["ACGT"*40],PAIRS)
        self.assertNotEqual(p["binding_sha256"],proof(b)["binding_sha256"])
        self.assertEqual(p["status"],"measured")
        values=m.validate(p,b,"covered")
        self.assertEqual(set(values),{
            "covered_"+m.FIT,"covered_"+m.HELD,"covered_"+m.UNIFORM})
        self.assertEqual(values["covered_"+m.UNIFORM],p["uniform_nll"])
        self.assertLessEqual(values["covered_"+m.FIT],
                             values["covered_"+m.UNIFORM]+1e-8)
        self.assertEqual(p,m.evaluate(b,"covered",["ACGT"*40],PAIRS,histogram=True))
        self.assertEqual(len(p["fold_gaps_total_nats"]),2)
        self.assertLessEqual(p["fit_nll"],p["uniform_nll"]+1e-8)

    def test_review_fix_preserves_legacy_proof_without_relabeling(self):
        b=base()
        p=m.evaluate(b,"covered",["ACGT"*40],PAIRS)
        self.assertEqual(p["implementation"],m.SCIENCE)
        legacy={**p,"implementation":m.LEGACY_SCIENCE}
        self.assertEqual(m.validate(p,b,"covered"),m.validate(legacy,b,"covered"))
        self.assertTrue(self.cache.put(b,"covered",legacy))
        self.assertEqual(self.cache.get(b,"covered"),legacy)
        with self.assertRaisesRegex(ValueError,"immutable"):
            self.cache.put(b,"covered",p)
        invalid={**legacy,"implementation":{**m.LEGACY_SCIENCE,
                   "benchmarks.read_metrics_abundance_mle":"0"*64}}
        with self.assertRaises(ValueError):
            m.validate(invalid,b,"covered")
        with patch.object(m,"SCIENCE",m.LEGACY_SCIENCE):
            with self.assertRaisesRegex(ValueError,"science differs"):
                m.verify_implementation()

    def test_crossfit_completion_retains_immutable_primary(self):
        b=base(uncovered=False)
        fresh=m.evaluate(b,"covered",["ACGT"*40],PAIRS)
        prior={**fresh,"implementation":m.PRE_CANCELLATION_SCIENCE,
               "held_out_nll":None,"fold_gaps_total_nats":[None,0.]}
        completion=m.complete_crossfit(prior,fresh,b,"covered")
        self.assertEqual(completion["prior_incomplete"],prior)
        self.assertFalse(m.is_crossfit_completion(completion,completion))
        with self.assertRaises(ValueError):
            self.cache.put(b,"covered",completion)
        self.assertTrue(self.cache.put(b,"covered",prior))
        original=self.cache.path(b,"covered").read_bytes()
        report_before=report(b)
        m.apply(report_before,self.cache)
        self.assertTrue(self.cache.put(b,"covered",completion))
        self.assertFalse(self.cache.put(b,"covered",completion))
        self.assertEqual(self.cache.path(b,"covered").read_bytes(),original)
        self.assertEqual(self.cache.get(b,"covered"),completion)
        m.apply(report_before,self.cache)
        m.validate_report(report_before)
        for run in report_before["runs"]:
            row=run["samples"][0]
            self.assertEqual(row[m.KEY]["ivanka"]["covered"],completion)
            self.assertEqual(row["diagnostics"]["ivanka"]["covered_"+m.FIT],prior["fit_nll"])
            self.assertEqual(row["diagnostics"]["ivanka"]["covered_"+m.HELD],fresh["held_out_nll"])
            self.assertEqual(row["diagnostics"]["ivanka"]["covered_"+m.UNIFORM],prior["uniform_nll"])

    def test_crossfit_completion_rejects_nonadditive_changes(self):
        b=base(uncovered=False)
        fresh=m.evaluate(b,"covered",["ACGT"*40],PAIRS)
        prior={**fresh,"implementation":m.PRE_CANCELLATION_SCIENCE,
               "held_out_nll":None,"fold_gaps_total_nats":[None,0.]}
        completion=m.complete_crossfit(prior,fresh,b,"covered")
        for key,value in (("fit_nll",fresh["fit_nll"]*.9),
                          ("held_out_nll",None),
                          ("fold_gaps_total_nats",[None,0.]),
                          ("charged_cells",fresh["charged_cells"]+1),
                          ("implementation",m.PRE_CANCELLATION_SCIENCE),
                          ("prior_incomplete",fresh)):
            with self.subTest(key=key),self.assertRaises(ValueError):
                m.validate({**completion,key:value},b,"covered")
        with self.assertRaises(ValueError):
            m.complete_crossfit({**prior,"implementation":m.SCIENCE},fresh,b,"covered")
        with self.assertRaises(ValueError):
            m.complete_crossfit({**fresh,"implementation":m.PRE_CANCELLATION_SCIENCE},fresh,b,"covered")
        self.cache.put(b,"covered",prior)
        self.cache.put(b,"covered",completion)
        self.cache.path(b,"covered").unlink()
        with self.assertRaisesRegex(ValueError,"matching immutable"):
            self.cache.get(b,"covered")

    def test_fit_completion_preserves_old_refusal_and_adds_only_certified_values(self):
        b=base(uncovered=False)
        fresh=m.evaluate(b,"covered",["ACGT"*40],PAIRS)
        prior={**fresh,"implementation":m.PRE_CANCELLATION_SCIENCE,
               "status":"uncertified","fit_nll":None,"fit_gap_total_nats":1e-5,
               "held_out_nll":None,"fold_gaps_total_nats":[]}
        completion=m.complete_fit(prior,fresh,b,"covered")
        self.assertEqual(completion["prior_incomplete"],prior)
        self.assertEqual(m.validate(prior,b,"covered"),
                         {"covered_"+m.UNIFORM:prior["uniform_nll"]})
        self.assertEqual(m.validate(completion,b,"covered"),m.validate(fresh,b,"covered"))
        self.assertFalse(m.is_completion(completion,completion))
        with self.assertRaisesRegex(ValueError,"immutable"):
            self.cache.put(b,"covered",completion)
        self.cache.put(b,"covered",prior)
        original=self.cache.path(b,"covered").read_bytes()
        r=report(b)
        m.apply(r,self.cache)
        self.assertTrue(self.cache.put(b,"covered",completion))
        self.assertFalse(self.cache.put(b,"covered",completion))
        self.assertEqual(self.cache.path(b,"covered").read_bytes(),original)
        self.assertTrue(self.cache.path(b,"covered",fit_completion=True).is_file())
        self.assertFalse(self.cache.path(b,"covered",completion=True).exists())
        m.apply(r,self.cache)
        m.validate_report(r)
        for run in r["runs"]:
            row=run["samples"][0]
            self.assertEqual(row[m.KEY]["ivanka"]["covered"],completion)
            self.assertEqual(row["diagnostics"]["ivanka"]["covered_"+m.FIT],fresh["fit_nll"])
            self.assertEqual(row["diagnostics"]["ivanka"]["covered_"+m.HELD],fresh["held_out_nll"])
            self.assertEqual(row["diagnostics"]["ivanka"]["covered_"+m.UNIFORM],prior["uniform_nll"])
        # A second, conflicting completion file must never shadow the first.
        self.cache.path(b,"covered",completion=True).write_bytes(
            self.cache.path(b,"covered",fit_completion=True).read_bytes())
        self.cache.path(b,"covered",completion=True).chmod(0o600)
        with self.assertRaisesRegex(ValueError,"multiple abundance completion"):
            self.cache.get(b,"covered")

    def test_fit_completion_rejects_tampering_and_nonfit_refusals(self):
        b=base(uncovered=False)
        fresh=m.evaluate(b,"covered",["ACGT"*40],PAIRS)
        prior={**fresh,"implementation":m.PRE_CANCELLATION_SCIENCE,
               "status":"uncertified","fit_nll":None,"fit_gap_total_nats":1e-5,
               "held_out_nll":None,"fold_gaps_total_nats":[]}
        completion=m.complete_fit(prior,fresh,b,"covered")
        for key,value in (("uniform_nll",fresh["uniform_nll"]+1),
                          ("charged_cells",fresh["charged_cells"]+1),
                          ("fit_gap_total_nats",1e-5),
                          ("implementation",m.PRE_CANCELLATION_SCIENCE),
                          ("fit_nll",None),
                          ("fold_gaps_total_nats",[None,0.]),
                          ("prior_incomplete",completion)):
            with self.subTest(key=key),self.assertRaises(ValueError):
                m.validate({**completion,key:value},b,"covered")
        refused={**prior,"status":"budget_exceeded","uniform_nll":None,
                 "fit_gap_total_nats":None,"charged_cells":m.CELL_BUDGET+1}
        with self.assertRaises(ValueError):
            m.complete_fit(refused,fresh,b,"covered")
        with self.assertRaises(ValueError):
            m.complete_fit({**prior,"implementation":m.SCIENCE},fresh,b,"covered")
        with self.assertRaises(ValueError):
            m.complete_fit({**fresh,"implementation":m.PRE_CANCELLATION_SCIENCE},fresh,b,"covered")
        self.cache.put(b,"covered",prior)
        self.cache.put(b,"covered",completion)
        self.cache.path(b,"covered").unlink()
        with self.assertRaisesRegex(ValueError,"matching immutable"):
            self.cache.get(b,"covered")

    def test_previous_completion_lineage_stays_readable_and_immutable(self):
        b=base(uncovered=False)
        fresh=m.evaluate(b,"covered",["ACGT"*40],PAIRS)
        for fit in (False,True):
            with self.subTest(fit=fit):
                prior={**fresh,"implementation":m.PRE_CANCELLATION_SCIENCE,
                       "held_out_nll":None,"fold_gaps_total_nats":[None,0.]}
                if fit:
                    prior.update(status="uncertified",fit_nll=None,
                                 fit_gap_total_nats=1e-5,fold_gaps_total_nats=[])
                historical={**fresh,"schema":m.FIT_COMPLETION_SCHEMA if fit else m.COMPLETION_SCHEMA,
                            "implementation":m.PRE_RELATIVE_SCIENCE,"prior_incomplete":prior}
                self.assertTrue(m.is_completion(prior,historical))
                self.assertEqual(m.validate(historical,b,"covered"),m.validate(fresh,b,"covered"))
                store=m.Cache(self.root/str(fit))
                store.put(b,"covered",prior)
                store.put(b,"covered",historical)
                self.assertEqual(store.get(b,"covered"),historical)
                r=report(b);m.apply(r,store);m.validate_report(r)
                # Historical completion destination may not be used for a
                # new transition from itself or any later implementation.
                invalid_prior={**prior,"implementation":m.PRE_RELATIVE_SCIENCE}
                invalid={**historical,"prior_incomplete":invalid_prior}
                with self.assertRaises(ValueError):
                    m.validate(invalid,b,"covered")
                complete=m.complete_fit if fit else m.complete_crossfit
                with self.assertRaises(ValueError):
                    complete(prior,{**fresh,"implementation":m.PRE_RELATIVE_SCIENCE},b,"covered")
                new=complete(invalid_prior,fresh,b,"covered")
                self.assertEqual(new["prior_incomplete"],invalid_prior)
                self.assertEqual(new["implementation"],m.SCIENCE)

    def test_fit_only_completion_is_not_a_recursive_crossfit_transition(self):
        b=base(uncovered=False)
        fresh=m.evaluate(b,"covered",["ACGT"*40],PAIRS)
        prior={**fresh,"implementation":m.PRE_CANCELLATION_SCIENCE,
               "status":"uncertified","fit_nll":None,"fit_gap_total_nats":1e-5,
               "held_out_nll":None,"fold_gaps_total_nats":[]}
        partial={**fresh,"held_out_nll":None,"fold_gaps_total_nats":[None,0.]}
        completion=m.complete_fit(prior,partial,b,"covered")
        self.assertEqual(set(m.validate(completion,b,"covered")),
                         {"covered_"+m.FIT,"covered_"+m.UNIFORM})
        self.assertEqual(m.validate(completion,b,"covered")["covered_"+m.UNIFORM],
                         prior["uniform_nll"])
        with self.assertRaises(ValueError):
            m.complete_crossfit(completion,fresh,b,"covered")
        with self.assertRaises(ValueError):
            m.complete_fit(completion,fresh,b,"covered")

    def test_publication_reads_each_binding_once_during_append(self):
        b=base(uncovered=False)
        p=m.evaluate(b,"covered",["ACGT"*40],PAIRS)
        r=report(b)
        store=Mock()
        store.get.side_effect=[None,p]
        m.apply(r,store)
        self.assertEqual(store.get.call_count,1)
        self.assertNotIn(m.KEY,r["runs"][0]["samples"][0])
        self.assertNotIn(m.KEY,r["runs"][1]["samples"][0])
        store.get.side_effect=[p,None]
        store.get.reset_mock()
        m.apply(r,store)
        self.assertEqual(store.get.call_count,1)
        first,second=(run["samples"][0][m.KEY]["ivanka"]["covered"] for run in r["runs"])
        self.assertEqual(first,second)
        self.assertIsNot(first,second)

    def test_projection_preserves_fixed_prior_and_rejects_tampering(self):
        for kind in ("archive","px"):
            with self.subTest(kind=kind):
                b=base()
                r=report(b,kind)
                fixed=e.Cache(self.root/("fixed-"+kind))
                fixed.put(b,"covered",proof(b))
                e.apply(r,fixed)
                before=deepcopy(r)
                p=m.evaluate(b,"covered",["ACGT"*40],PAIRS)
                self.cache.put(b,"covered",p)
                m.apply(r,self.cache)
                e.validate_report(r)
                for old,new in zip(before["runs"],r["runs"],strict=True):
                    oldrow=old["samples"][0]; newrow=new["samples"][0]
                    self.assertEqual(oldrow[e.KEY],newrow[e.KEY])
                    for k,v in oldrow["diagnostics"]["ivanka"].items():
                        self.assertEqual(newrow["diagnostics"]["ivanka"][k],v)
                tampered=deepcopy(r)
                tampered["runs"][0]["samples"][0]["diagnostics"]["ivanka"]["covered_"+m.FIT]+=1
                with self.assertRaises(ValueError):
                    m.validate_report(tampered)
                tampered=deepcopy(r)
                tampered["runs"][1]["samples"][0].pop(m.KEY)
                with self.assertRaises(ValueError):
                    m.validate_report(tampered)

    def test_refusals_no_numeric_and_uncertified_training(self):
        b=base()
        p=m.evaluate(b,"covered",["ACGT"*40],PAIRS)
        uncertified={**p,"status":"uncertified","fit_nll":None,
                     "fit_gap_total_nats":m.TOLERANCE*2,
                     "held_out_nll":None,"fold_gaps_total_nats":[]}
        self.assertEqual(m.validate(uncertified,b,"covered"),
                         {"covered_"+m.UNIFORM:p["uniform_nll"]})
        bad={**uncertified,"fit_nll":p["fit_nll"]}
        with self.assertRaises(ValueError):
            m.validate(bad,b,"covered")
        held={**p,"held_out_nll":None,"fold_gaps_total_nats":[0.,None]}
        self.assertEqual(m.validate(held,b,"covered"),
                         {"covered_"+m.FIT:p["fit_nll"],
                          "covered_"+m.UNIFORM:p["uniform_nll"]})
        with self.assertRaises(ValueError):
            m.validate({**held,"held_out_nll":0.},b,"covered")
        for k,v in (("fit_gap_total_nats",m.TOLERANCE*2),("fit_nll",float("nan")),
                    ("uniform_nll",0.),("matrix_entries",100),("binding_sha256","0"*64),
                    ("implementation",{}),("fold_gaps_total_nats",[])):
            with self.subTest(k=k),self.assertRaises(ValueError):
                m.validate({**p,k:v},b,"covered")
        refused={**p,"status":"budget_exceeded","charged_cells":m.CELL_BUDGET+1,
                 "fit_nll":None,"uniform_nll":None,"held_out_nll":None,
                 "fit_gap_total_nats":None,"fold_gaps_total_nats":[]}
        self.assertEqual(m.validate(refused,b,"covered"),{})

    def test_uncertified_proof_publishes_uniform_only(self):
        b=base(uncovered=False)
        p=m.evaluate(b,"covered",["ACGT"*40],PAIRS)
        uncertified={**p,"status":"uncertified","fit_nll":None,
                      "fit_gap_total_nats":m.TOLERANCE*2,
                      "held_out_nll":None,"fold_gaps_total_nats":[]}
        self.cache.put(b,"covered",uncertified)
        r=report(b)
        m.apply(r,self.cache)
        m.validate_report(r)
        diag=r["runs"][0]["samples"][0]["diagnostics"]["ivanka"]
        self.assertEqual(diag["covered_"+m.UNIFORM],p["uniform_nll"])
        self.assertNotIn("covered_"+m.FIT,diag)
        self.assertNotIn("covered_"+m.HELD,diag)

    def test_retained_report_without_uniform_reads_and_upgrades(self):
        b=base()
        proofs={stage:m.evaluate(b,stage,["ACGT"*40],PAIRS)
                for stage in ("covered","uncovered")}
        for stage,entry in proofs.items():
            self.cache.put(b,stage,entry)
        r=report(b)
        m.apply(r,self.cache)
        m.validate_report(r)
        # A retained report published before uniform was a diagnostic
        # lacks exactly the uniform entries; it must remain readable.
        retained=deepcopy(r)
        for run in retained["runs"]:
            diag=run["samples"][0]["diagnostics"]["ivanka"]
            for stage in ("covered","uncovered"):
                diag.pop(stage+"_"+m.UNIFORM,None)
        m.validate_report(retained)
        m.apply(retained,self.cache)
        for run in retained["runs"]:
            diag=run["samples"][0]["diagnostics"]["ivanka"]
            for stage in ("covered","uncovered"):
                self.assertEqual(diag[stage+"_"+m.UNIFORM],
                                 proofs[stage]["uniform_nll"])
        # A present-but-wrong uniform value is tampering, not transition.
        tampered=deepcopy(r)
        tampered["runs"][0]["samples"][0]["diagnostics"]["ivanka"][
            "covered_"+m.UNIFORM]+=1
        with self.assertRaises(ValueError):
            m.validate_report(tampered)
        # Dropping the uniform value for only one stage is a partial
        # mix, neither the current nor the historical expected set.
        mixed=deepcopy(r)
        for run in mixed["runs"]:
            run["samples"][0]["diagnostics"]["ivanka"].pop(
                "covered_"+m.UNIFORM)
        with self.assertRaises(ValueError):
            m.validate_report(mixed)

    def test_empty_and_zero_reads_distinguished(self):
        b=base()
        p=m.evaluate(b,"covered",[],PAIRS)
        self.assertEqual(p["status"],"measured")
        self.assertAlmostEqual(p["fit_nll"],8*__import__("math").log(4))
        self.assertEqual(p["fit_nll"],p["uniform_nll"])
        self.assertEqual(m.validate(p,b,"covered")["covered_"+m.UNIFORM],
                         p["uniform_nll"])
        zero=base()
        zero["sampling"].update(original_pair_count=0,sampled_pairs=0)
        zero["stages"]["covered"]["counts"]["pairs"]=0
        q=m.evaluate(zero,"covered",[],[])
        self.assertEqual(q["status"],"no_reads")
        self.assertEqual(m.validate(q,zero,"covered"),{})

    def test_stage_addressed_append_only_cache(self):
        b=base(uncovered=False)
        p=m.evaluate(b,"covered",["ACGT"*40],PAIRS)
        self.assertTrue(self.cache.put(b,"covered",p))
        self.assertFalse(self.cache.put(b,"covered",p))
        self.assertEqual(self.cache.get(base(),"covered"),p)
        changed=deepcopy(b)
        changed["source"]["receipt_file_sha256"]="0"*64
        self.assertIsNone(self.cache.get(changed,"covered"))
        with self.assertRaises(ValueError):
            self.cache.put(changed,"covered",p)
        with self.assertRaises(ValueError):
            self.cache.put(b,"covered",{**p,"fit_nll":p["fit_nll"]*.9})
        path=self.cache.path(b,"covered")
        path.unlink()
        path.symlink_to(self.root/"absent")
        with self.assertRaises(ValueError):
            self.cache.get(b,"covered")

    def test_measurement_requires_independent_complete_repeat(self):
        b=base()
        p=m.evaluate(b,"covered",["ACGT"*40],PAIRS)
        group=[{"base":b,"stages":["covered"]}]
        with patch.object(w,"measure_once",side_effect=[[{"covered":p}],
                    [{"covered":{**p,"fit_nll":p["fit_nll"]*.9}}]]):
            with self.assertRaisesRegex(ValueError,"recomputation differs"):
                w.measure_group(None,self.cache,group)
        self.assertIsNone(self.cache.get(b,"covered"))

    def test_worker_same_sequences_distinct_source_bindings(self):
        b1,b2=base(),base("minia")
        paths=[self.root/"r1",self.root/"r2"]
        for path in paths:
            path.write_text(path.name)
        pins={name:w.worker.core.sha(p) for name,p in zip(("R1","R2"),paths,strict=True)}
        for b in (b1,b2):
            b["source"]["reads"]=pins
        group=[{"base":b,"stages":["covered","uncovered"]} for b in (b1,b2)]
        class Source:
            def bind(self,job):
                return paths,{stage:["ACGT"*40] for stage in job["stages"]}
        with patch.object(w.worker.oracle,"original_pair_sample",return_value=(PAIRS,2)), \
                patch.object(m.model,"evaluate",wraps=m.model.evaluate) as evaluate, \
                patch.object(m,"evaluate_many",wraps=m.evaluate_many) as grouped:
            result=w.measure_group(Source(),self.cache,group)
        self.assertEqual(evaluate.call_count,1)
        self.assertEqual(grouped.call_count,1)
        self.assertEqual(len({p["binding_sha256"] for r in result for p in r.values()}),4)
        for b,r in zip((b1,b2),result,strict=True):
            for stage,p in r.items():
                self.assertEqual(self.cache.get(b,stage),p)
