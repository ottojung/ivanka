"""Bounded, source-bound recomputation and isolated import regression tests."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from benchmarks.assembler_bench import abundance_crossfit_completion as c
from benchmarks.assembler_bench import abundance_likelihood as m
from benchmarks.assembler_bench import exact_likelihood as e


class CompletionTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root=Path(t.name)
        self.primary=m.Cache(self.root/"primary")
        self.isolated=m.Cache(self.root/"isolated")
        from benchmarks.test_read_metrics_archive import ArchivedReadMetricTests
        self.archive=ArchivedReadMetricTests()
        self.archive.setUp()
        self.addCleanup(self.archive.doCleanups)
        self.b=self.archive.proof
        self.r=self.archive.public()
        self.archive.registry().apply(self.r)
        self.fresh=m.evaluate(self.b,"covered",[self.archive.seq],self.archive.pairs)
        self.prior={**self.fresh,"implementation":m.PRE_CANCELLATION_SCIENCE,
                    "held_out_nll":None,"fold_gaps_total_nats":[None,0.,0.,0.,0.]}
        self.primary.put(self.b,"covered",self.prior)
        m.apply(self.r,self.primary)
        self.group=[{"base":self.b,"stages":["covered"]}]

    def seed_completion(self):
        self.isolated.put(self.b,"covered",self.prior)
        value=m.complete_crossfit(self.prior,self.fresh,self.b,"covered")
        self.isolated.put(self.b,"covered",value)
        return value

    def test_independent_measurement_and_import_preserve_primary(self):
        before=self.primary.path(self.b,"covered").read_bytes()
        with patch.object(c.fitted_worker,"measure_once",return_value=[{"covered":self.fresh}]) as measure:
            rows=c.measure_group(None,self.primary,self.isolated,self.group,
                                 signed=c.signed_proofs(self.r))
        self.assertEqual([call.kwargs for call in measure.call_args_list],
                         [{"histogram":True},{}])
        self.assertEqual(rows[0]["status"],"verified")
        self.assertEqual(self.primary.get(self.b,"covered"),self.prior)
        self.assertEqual(c.import_completions(self.r,self.isolated,self.primary),
                         {"verified":1,"imported":1})
        self.assertEqual(c.import_completions(self.r,self.isolated,self.primary),
                         {"verified":1,"imported":0})
        self.assertEqual(self.primary.path(self.b,"covered").read_bytes(),before)
        self.assertEqual(self.primary.get(self.b,"covered"),rows[0]["proof"])

    def test_no_completion_on_disagreeing_calculations_or_fit_change(self):
        with patch.object(c.fitted_worker,"measure_once",side_effect=[
                [{"covered":self.fresh}],[{"covered":{**self.fresh,"held_out_nll":1.}}]]):
            with self.assertRaisesRegex(ValueError,"recomputation differs"):
                c.measure_group(None,self.primary,self.isolated,self.group)
        self.assertIsNone(self.isolated.get(self.b,"covered"))
        different={**self.fresh,"fit_nll":self.fresh["fit_nll"]*.99}
        with patch.object(c.fitted_worker,"measure_once",return_value=[{"covered":different}]):
            rows=c.measure_group(None,self.primary,self.isolated,self.group)
        self.assertEqual(rows[0]["status"],"still_incomplete")
        self.assertIsNone(self.isolated.get(self.b,"covered"))

    def test_import_rejects_missing_primary_or_unmatched_completion(self):
        completion=self.seed_completion()
        other=m.Cache(self.root/"other")
        with self.assertRaisesRegex(ValueError,"matching immutable"):
            c.import_completions(self.r,self.isolated,other)
        self.assertIsNone(other.get(self.b,"covered"))
        self.isolated.path(self.b,"covered",completion=True).with_name("0"*64+".json").write_text("{}")
        with self.assertRaisesRegex(ValueError,"unmatched"):
            c.import_completions(self.r,self.isolated,self.primary)
        self.assertEqual(self.primary.get(self.b,"covered"),self.prior)
        self.assertEqual(self.isolated.get(self.b,"covered"),completion)

    def test_both_controller_locks_and_nonnested_caches(self):
        self.seed_completion()
        for store in (self.primary,self.isolated):
            with self.subTest(store=store.root),e.controller_lock(store.root):
                with self.assertRaises(BlockingIOError):
                    c.import_completions(self.r,self.isolated,self.primary)
        with self.assertRaisesRegex(ValueError,"distinct"):
            c.import_completions(self.r,self.primary,self.primary)
        with self.assertRaisesRegex(ValueError,"nonnested"):
            c.import_completions(self.r,self.primary,m.Cache(self.primary.root/"nested"))

    def test_signed_prior_must_match(self):
        self.seed_completion()
        other_prior={**self.prior,"fold_gaps_total_nats":[None,1e-5,0.,0.,0.]}
        old=m.Cache(self.root/"other-prior")
        old.put(self.b,"covered",other_prior)
        r=self.archive.public()
        self.archive.registry().apply(r)
        m.apply(r,old)
        with self.assertRaisesRegex(ValueError,"signed crossfit primary"):
            c.import_completions(r,self.isolated,self.primary)
        self.assertEqual(self.primary.get(self.b,"covered"),self.prior)
        with patch.object(c.fitted_worker,"measure_once") as measure:
            with self.assertRaisesRegex(ValueError,"signed snapshot"):
                c.measure_group(None,self.primary,self.isolated,self.group,
                                signed=c.signed_proofs(r))
            measure.assert_not_called()

    def fit_refusal(self):
        return {**self.fresh,"implementation":m.PRE_CANCELLATION_SCIENCE,
                "status":"uncertified","fit_nll":None,"fit_gap_total_nats":1e-5,
                "held_out_nll":None,"fold_gaps_total_nats":[]}

    def test_measure_and_import_older_uncertified_fit_explicitly(self):
        old=self.fit_refusal()
        primary=m.Cache(self.root/"fit-primary")
        primary.put(self.b,"covered",old)
        r=self.archive.public()
        self.archive.registry().apply(r)
        m.apply(r,primary)
        before=primary.path(self.b,"covered").read_bytes()
        with patch.object(c.fitted_worker,"measure_once",return_value=[{"covered":self.fresh}]) as measure:
            self.assertEqual(c.measure(r,None,primary,self.isolated,limit=1),[])
            measure.assert_not_called()
            result=c.measure(r,None,primary,self.isolated,limit=1,recover_uncertified=True)
            self.assertEqual(len(result),1)
            self.assertEqual(result[0]["status"],"verified")
            self.assertEqual(result[0]["proof"]["schema"],m.FIT_COMPLETION_SCHEMA)
            self.assertEqual([call.kwargs for call in measure.call_args_list],
                             [{"histogram":True},{}])
        self.assertEqual(primary.get(self.b,"covered"),old)
        self.assertEqual(c.import_completions(r,self.isolated,primary),
                         {"verified":1,"imported":1})
        self.assertEqual(c.import_completions(r,self.isolated,primary),
                         {"verified":1,"imported":0})
        self.assertEqual(primary.path(self.b,"covered").read_bytes(),before)
        self.assertEqual(primary.get(self.b,"covered"),result[0]["proof"])

    def test_fit_recovery_refuses_changed_uniform_or_uncertified_result(self):
        old=self.fit_refusal()
        primary=m.Cache(self.root/"fit-primary")
        primary.put(self.b,"covered",old)
        for new in ({**self.fresh,"uniform_nll":old["uniform_nll"]+1},
                    {**old,"implementation":m.SCIENCE}):
            with self.subTest(new_status=new["status"]), \
                    patch.object(c.fitted_worker,"measure_once",return_value=[{"covered":new}]):
                rows=c.measure_group(None,primary,self.isolated,self.group,recover_uncertified=True)
                self.assertEqual(rows[0]["status"],"still_incomplete")
                self.assertIsNone(self.isolated.get(self.b,"covered"))
        with patch.object(c.fitted_worker,"measure_once") as measure:
            with self.assertRaisesRegex(ValueError,"no longer eligible"):
                c.measure_group(None,primary,self.isolated,self.group)
            measure.assert_not_called()

    def test_fit_import_rejects_duplicate_directories_before_writing(self):
        old=self.fit_refusal()
        primary=m.Cache(self.root/"fit-primary")
        primary.put(self.b,"covered",old)
        r=self.archive.public()
        self.archive.registry().apply(r)
        m.apply(r,primary)
        self.isolated.put(self.b,"covered",old)
        self.isolated.put(self.b,"covered",m.complete_fit(old,self.fresh,self.b,"covered"))
        wrong=self.isolated.path(self.b,"covered",completion=True)
        wrong.write_bytes(self.isolated.path(self.b,"covered",fit_completion=True).read_bytes())
        wrong.chmod(0o600)
        with self.assertRaisesRegex(ValueError,"multiple abundance completion"):
            c.import_completions(r,self.isolated,primary)
        self.assertEqual(primary.get(self.b,"covered"),old)

    def test_measure_selects_only_incomplete_stages(self):
        sources=object()
        with patch.object(c.fitted_worker,"measure_once",return_value=[{"covered":self.fresh}]):
            result=c.measure(self.r,sources,self.primary,self.isolated,limit=1)
        self.assertEqual(len(result),1)
        self.assertEqual(result[0]["status"],"verified")
        with patch.object(c.fitted_worker,"measure_once") as measure:
            self.assertEqual(c.measure(self.r,sources,self.primary,self.isolated,limit=1),[])
            measure.assert_not_called()
