"""Restartable fitted exact backfill uses separate scientific identities."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from benchmarks.assembler_bench import abundance_likelihood as m
from benchmarks.assembler_bench import exact_likelihood as e
from benchmarks.assembler_bench import exact_likelihood_service as s
from benchmarks.test_exact_likelihood_service import job
from benchmarks.test_abundance_likelihood_publication import PAIRS


class AbundanceServiceTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.store=m.Cache(self.root/"fitted")
        self.state=s.Scheduler(self.store.root/"scheduler")

    def test_distinct_cooldown_restarts_and_preserves_partial_group(self):
        j=job("R001")
        self.assertNotEqual(s.stage_token(j,"covered"),s.abundance_token(j,"covered"))
        p=m.evaluate(j["base"],"covered",["ACGT"*40],PAIRS)
        self.store.put(j["base"],"covered",p)
        now=1000.
        doc=self.state.read(now)
        s.record_completion([j],self.store,doc,now,token_for=s.abundance_token)
        self.state.write(doc)
        again=s.Scheduler(self.state.root).read(now+1)
        self.assertEqual(s.choose([[j]],self.store,again,now+1,1,
                                  token_for=s.abundance_token),[])
        later=now+s.RETRY_SECONDS+1
        self.assertEqual(s.choose([[j]],self.store,self.state.read(later),later,1,
                         token_for=s.abundance_token)[0][0]["stages"],["uncovered"])

    def test_fitted_snapshot_checks_both_proof_families(self):
        with patch.object(s.branch_data,"Branch") as branch, \
                patch.object(s.branch_data,"unpack",return_value={"runs.json":b'{}'}), \
                patch.object(s.exact,"validate_report") as fixed, \
                patch.object(s.mle,"validate_report",side_effect=ValueError("bad fitted proof")), \
                patch.object(s.worker,"jobs") as jobs:
            branch.return_value.tip.return_value="a"*40
            with self.assertRaisesRegex(ValueError,"bad fitted proof"):
                s.signed_groups(self.store,fit_abundance=True)
            fixed.assert_called_once_with({})
            jobs.assert_not_called()

    def test_no_cross_policy_cache_or_fixed_retry(self):
        with self.assertRaisesRegex(ValueError,"only available"):
            s.run({},self.root,None,None,None,self.store.root,fit_abundance=True,retry_budget=True,once=True)
        fixed=e.Cache(self.root/"fixed")
        with self.assertRaisesRegex(ValueError,"fixed-prior cache"):
            s.run({},self.root,None,None,None,fixed.root,fit_abundance=True,once=True)
        j=job("R001")
        self.store.put(j["base"],"covered",m.evaluate(j["base"],"covered",["ACGT"*40],PAIRS))
        with self.assertRaisesRegex(ValueError,"lacks fixed-prior layout"):
            s.run({},self.root,None,None,None,self.store.root,once=True)

    def test_fitted_mode_uses_its_worker_and_cache(self):
        # Stop immediately after constructing a verified, isolated controller.
        with patch.object(s,"ProcessPoolExecutor") as pool, \
                patch.object(s,"signed_groups") as jobs:
            s.run({},self.root/"unused",None,None,None,self.store.root,
                  fit_abundance=True,once=True,stopping=lambda:True)
            self.assertIs(pool.call_args.kwargs["initializer"], s.diagnostic_pool.initialize)
            self.assertIs(pool.call_args.kwargs["initargs"][3], s.mle_worker.initialize)
            self.assertEqual(pool.call_args.kwargs["mp_context"].get_start_method(), "fork")
            jobs.assert_not_called()
