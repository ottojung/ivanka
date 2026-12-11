from copy import deepcopy
from pathlib import Path
import json
import tempfile
import unittest
from unittest.mock import Mock,patch

from benchmarks.assembler_bench import likelihood_coverage as c
from benchmarks.assembler_bench import exact_likelihood as e
from benchmarks.assembler_bench import abundance_likelihood as m
from benchmarks.assembler_bench import branch_data
from benchmarks.test_exact_likelihood_publication import base,report,proof
from benchmarks.test_abundance_likelihood_publication import PAIRS


class CoverageTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root=Path(t.name)
        self.fixed=e.Cache(self.root/"fixed")
        self.fitted=m.Cache(self.root/"fitted")
        self.b=base()
        self.r=report(self.b)

    def test_counts_once_and_separates_cached_ahead(self):
        self.fixed.put(self.b,"covered",proof(self.b))
        p=m.evaluate(self.b,"uncovered",["ACGT"*40],PAIRS)
        self.fitted.put(self.b,"uncovered",p)
        e.apply(self.r,self.fixed)
        before=deepcopy(self.r)
        result=c.summarize(self.r,fixed_store=self.fixed,fitted_store=self.fitted)
        covered=result["signed"]["real"]["covered"]
        uncovered=result["signed"]["real"]["uncovered"]
        self.assertEqual(covered["eligible"],1)
        self.assertEqual(covered["fixed"]["measured"],1)
        self.assertEqual(uncovered["fitted"]["missing"],1)
        self.assertEqual(result["cache"]["real"]["uncovered"]["fitted"]["measured"],1)
        self.assertEqual(result["cache"]["real"]["uncovered"]["cross_fitted_measured"],1)
        self.assertEqual(result["cache_ahead"],{"fixed":0,"fitted":1})
        self.assertEqual(self.r,before)

    def test_refusal_and_retry_counted_without_number(self):
        prior={**proof(self.b),"status":"budget_exceeded","value":None,
               "charged_cells":e.CELL_BUDGET+1}
        retry={**prior,"schema":e.RETRY_SCHEMA,"cell_budget":e.RETRY_CELL_BUDGET,
               "charged_cells":e.RETRY_CELL_BUDGET+1,"prior_refusal":prior}
        self.fixed.put(self.b,"covered",prior)
        e.apply(self.r,self.fixed)
        self.fixed.put(self.b,"covered",retry)
        result=c.summarize(self.r,fixed_store=self.fixed)
        self.assertEqual(result["signed"]["real"]["covered"]["fixed_retry_proofs"],0)
        self.assertEqual(result["cache"]["real"]["covered"]["fixed_retry_proofs"],1)
        self.assertEqual(result["cache"]["real"]["covered"]["fixed"]["measured"],0)
        self.assertEqual(result["cache_ahead"]["fixed"],1)

    def test_crossfit_completion_counts_as_cache_ahead_not_second_stage(self):
        fresh=m.evaluate(self.b,"covered",["ACGT"*40],PAIRS)
        prior={**fresh,"implementation":m.PRE_CANCELLATION_SCIENCE,
               "held_out_nll":None,"fold_gaps_total_nats":[None,0.]}
        self.fitted.put(self.b,"covered",prior)
        m.apply(self.r,self.fitted)
        self.fitted.put(self.b,"covered",m.complete_crossfit(prior,fresh,self.b,"covered"))
        result=c.summarize(self.r,fitted_store=self.fitted)
        self.assertEqual(result["signed"]["real"]["covered"]["cross_fitted_measured"],0)
        self.assertEqual(result["cache"]["real"]["covered"]["cross_fitted_measured"],1)
        self.assertEqual(result["cache"]["real"]["covered"]["fitted"]["measured"],1)
        self.assertEqual(result["cache_ahead"]["fitted"],1)

    def test_fit_completion_reclassifies_stage_without_double_counting(self):
        fresh=m.evaluate(self.b,"covered",["ACGT"*40],PAIRS)
        prior={**fresh,"implementation":m.PRE_CANCELLATION_SCIENCE,
               "status":"uncertified","fit_nll":None,"fit_gap_total_nats":1e-5,
               "held_out_nll":None,"fold_gaps_total_nats":[]}
        self.fitted.put(self.b,"covered",prior)
        m.apply(self.r,self.fitted)
        self.fitted.put(self.b,"covered",m.complete_fit(prior,fresh,self.b,"covered"))
        result=c.summarize(self.r,fitted_store=self.fitted)
        old=result["signed"]["real"]["covered"]
        new=result["cache"]["real"]["covered"]
        self.assertEqual(old["eligible"],new["eligible"])
        self.assertEqual(old["fitted"]["uncertified"],1)
        self.assertEqual(new["fitted"]["uncertified"],0)
        self.assertEqual(new["fitted"]["measured"],1)
        self.assertEqual(new["cross_fitted_measured"],1)
        self.assertEqual(result["cache_ahead"]["fitted"],1)

    def test_readonly_cache_does_not_create_optional_directories(self):
        fixed_root=self.root/"legacy-fixed"
        fitted_root=self.root/"legacy-fitted"
        fixed_root.mkdir(mode=0o700)
        fitted_root.mkdir(mode=0o700)
        fixed=e.Cache(fixed_root,readonly=True)
        fitted=m.Cache(fitted_root,readonly=True)
        self.assertIsNone(fixed.get(self.b,"covered"))
        self.assertIsNone(fitted.get(self.b,"covered"))
        self.assertEqual(list(fixed_root.iterdir()),[])
        self.assertEqual(list(fitted_root.iterdir()),[])
        with self.assertRaisesRegex(ValueError,"read-only"):
            fixed.put(self.b,"covered",proof(self.b))
        with self.assertRaisesRegex(ValueError,"read-only"):
            fitted.put(self.b,"covered",m.evaluate(self.b,"covered",["ACGT"*40],PAIRS))
        missing=self.root/"absent-cache"
        with self.assertRaises(FileNotFoundError):
            m.Cache(missing,readonly=True)
        self.assertFalse(missing.exists())

    def test_readonly_cache_rejects_unsafe_optional_directory(self):
        legacy=self.root/"legacy"
        legacy.mkdir(mode=0o700)
        external=self.root/"external"
        external.mkdir(mode=0o700)
        (legacy/"fit-completions").symlink_to(external,target_is_directory=True)
        with self.assertRaises(ValueError):
            m.Cache(legacy,readonly=True)
        (legacy/"budget-upgrades").mkdir(mode=0o755)
        (legacy/"budget-upgrades").chmod(0o755)
        with self.assertRaises(ValueError):
            e.Cache(legacy,readonly=True)

    def test_recovery_counts_partition_measured_and_refused(self):
        fresh=m.evaluate(self.b,"covered",["ACGT"*40],PAIRS)
        prior={**fresh,"implementation":m.PRE_CANCELLATION_SCIENCE,
               "status":"uncertified","fit_nll":None,"fit_gap_total_nats":1e-5,
               "held_out_nll":None,"fold_gaps_total_nats":[]}
        cross={**fresh,"implementation":m.PRE_CANCELLATION_SCIENCE,
               "held_out_nll":None,"fold_gaps_total_nats":[None,0.]}
        for old,new,field,completion_field in (
                (prior,m.complete_fit(prior,fresh,self.b,"covered"),
                 "recoverable_older_fit","fit_completion_proofs"),
                (cross,m.complete_crossfit(cross,fresh,self.b,"covered"),
                 "recoverable_older_crossfit","crossfit_completion_proofs")):
            bucket=c.empty()["real"]["covered"]
            c.count(bucket,None,old)
            self.assertEqual(bucket[field],1)
            self.assertEqual(bucket[completion_field],0)
            self.assertEqual(bucket["cross_fitted_missing"],int(old["status"]=="measured"))
            next_bucket=c.empty()["real"]["covered"]
            c.count(next_bucket,None,new)
            self.assertEqual(next_bucket[field],0)
            self.assertEqual(next_bucket[completion_field],1)
            self.assertEqual(next_bucket["cross_fitted_measured"],1)
            self.assertEqual(next_bucket["cross_fitted_missing"],0)
            self.assertEqual(next_bucket["eligible"],bucket["eligible"])
        bucket=c.empty()["real"]["covered"]
        single={**fresh,"pairs":1,"held_out_nll":None,"fold_gaps_total_nats":[]}
        c.count(bucket,None,single)
        self.assertEqual(bucket["cross_fitted_not_applicable"],1)
        self.assertEqual(bucket["cross_fitted_missing"],0)

    def test_signed_cache_missing_fails_closed(self):
        self.fixed.put(self.b,"covered",proof(self.b))
        e.apply(self.r,self.fixed)
        with self.assertRaisesRegex(ValueError,"missing or changed"):
            c.summarize(self.r,fixed_store=e.Cache(self.root/"absent"))

    def test_verified_log_only_after_successful_signed_readback(self):
        frame=branch_data.pack({name:json.dumps(self.r if name=="runs.json" else {}).encode()
                               for name in branch_data.ASSETS})
        (self.root/"publication").mkdir()
        branch=branch_data.Branch(self.root/"publication")
        branch.tip=Mock(return_value="b"*40)
        branch.read=Mock(return_value=frame)
        branch.git=Mock()
        with patch("builtins.print") as output,self.assertRaisesRegex(ValueError,"advanced"):
            branch_data.publish_with_coverage(branch,frame,"a"*40)
        output.assert_not_called()
        with patch("builtins.print") as output:
            self.assertEqual(branch_data.publish_with_coverage(branch,frame,"b"*40),"b"*40)
        self.assertEqual(output.call_args_list[0].args,("VERIFIED_BENCHMARK_DATA_BRANCH","b"*40))
        key,raw=output.call_args_list[1].args
        self.assertEqual(key,"VERIFIED_LIKELIHOOD_COVERAGE")
        self.assertEqual(json.loads(raw)["snapshot_commit"],"b"*40)
