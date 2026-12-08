"""Synthetic-only tests; no biological archive or production side effects."""
from dataclasses import replace
import json
import math
import random
import unittest

from benchmarks import read_metrics_stage_diagnostics as d
from benchmarks import read_metrics_oracle as o


def fixture():
    rng = random.Random(82517)
    a, b = ("".join(rng.choices("ACGT", k=160)) for _ in range(2))
    pairs = []
    for genome, count in ((a, 10), (b, 6)):
        for i in range(count):
            start = 5*i
            left, right = genome[start:start+20], o.rc(genome[start+40:start+60])
            pairs.append(((left,"I"*len(left)),(right,"I"*len(right))))
    cfg = replace(o.Config(), k=9, min_pairs=2, insert_min=40, insert_max=70,
                  max_pairs=16, adapter_trim_min=0, likelihood_base_budget=0)
    return a,b,pairs,cfg


class StageDiagnosticsTests(unittest.TestCase):
    def test_mixture_loss_is_visible_and_one_shot_sample_shared(self):
        a,b,pairs,cfg = fixture()
        report = d.evaluate({"native":(s for s in (a,b)),
                             "covered":[a], "uncovered":[b,a,o.rc(a)],
                             "raw_proxy":None}, (p for p in pairs), cfg)
        stages = report["stages"]
        self.assertEqual(report["sampled_pairs"],16)
        self.assertFalse(report["source_authenticated"])
        self.assertFalse(report["publication_eligible"])
        self.assertFalse(report["qualification_claim"])
        self.assertEqual(stages["raw_proxy"], {
            "provenance":d.STAGES["raw_proxy"], "artifact_status":"unavailable",
            "fixed":None,"fitted":None,"seeded":None,"support":None})
        for k in ("native","covered","uncovered"):
            r = stages[k]
            self.assertEqual(r["fixed"]["status"], "measured")
            self.assertEqual(r["fitted"]["status"], "measured")
            self.assertEqual(r["fixed"]["pairs"],16)
            self.assertEqual(r["fitted"]["pairs"],16)
            self.assertEqual(r["seeded"]["pairs"],16)
            self.assertLessEqual(r["fixed"]["mean_pair_nll"],
                                 r["seeded"]["mean_pair_nll_upper_bound"]+1e-8)
            self.assertLessEqual(r["fitted"]["fit_gap_total_nats"],report["fit_tolerance_total_nats"])
            for f in r["support"].values():
                self.assertEqual(f["counts"]["pairs"],16)
            self.assertTrue(math.isfinite(r["fitted"]["held_out_nll"]))
        for k in ("fixed","fitted","seeded"):
            self.assertEqual(stages["native"][k],stages["uncovered"][k])
        self.assertLess(stages["native"]["fixed"]["mean_pair_nll"],
                        stages["covered"]["fixed"]["mean_pair_nll"])
        self.assertLess(stages["native"]["fitted"]["held_out_nll"],
                        stages["covered"]["fitted"]["held_out_nll"])
        self.assertGreater(stages["native"]["support"]["kmer"]["values"]["molecule_kmer_recall"],
                           stages["covered"]["support"]["kmer"]["values"]["molecule_kmer_recall"])
        raw = json.dumps(report, sort_keys=True, allow_nan=False)
        for seq in (a,b,pairs[0][0][0],pairs[0][1][0]):
            self.assertNotIn(seq,raw)

    def test_proxy_label_and_missing_are_not_native_or_empty(self):
        a,b,pairs,cfg = fixture()
        r = d.evaluate({"native":None,"raw_proxy":[a,b],"covered":[]}, pairs,cfg)["stages"]
        self.assertEqual(r["native"]["artifact_status"],"unavailable")
        self.assertEqual(r["raw_proxy"]["provenance"],"caller_declared_historical_prestitch_csv_proxy")
        self.assertEqual(r["covered"]["artifact_status"],"supplied")
        self.assertEqual(r["covered"]["fixed"]["status"],"measured")
        self.assertAlmostEqual(r["covered"]["fixed"]["mean_pair_nll"],40*math.log(4))
        self.assertAlmostEqual(r["covered"]["fitted"]["fit_nll"],40*math.log(4))
        self.assertEqual(r["covered"]["support"]["paired"]["values"]["joint_placement_fraction"],0.)
        self.assertIsNone(r["covered"]["support"]["kmer"]["values"]["molecule_kmer_precision"])

    def test_no_reads_and_one_pair_have_distinct_missingness(self):
        a,_,pairs,cfg = fixture()
        r = d.evaluate({"native":[a],"covered":[]},[],cfg)["stages"]
        for value in r.values():
            for name in ("fixed","fitted","seeded"):
                self.assertEqual(value[name]["status"],"no_reads")
            self.assertIsNone(value["fitted"]["fit_nll"])
            self.assertIsNone(value["fitted"]["held_out_nll"])
            self.assertTrue(all(x is None for f in value["support"].values() for x in f["values"].values()))
        one = d.evaluate({"native":[a]},pairs[:1],cfg)["stages"]["native"]
        self.assertEqual(one["fitted"]["status"],"measured")
        self.assertIsNone(one["fitted"]["held_out_nll"])
        self.assertEqual(one["fitted"]["fold_gaps_total_nats"],[])

    def test_work_or_matrix_refusal_does_not_fall_back_to_seeded(self):
        a,b,pairs,cfg = fixture()
        r = d.evaluate({"native":[a,b],"covered":[]},pairs,cfg,cell_budget=0)["stages"]
        for family,field in (("fixed","mean_pair_nll"),("fitted","fit_nll")):
            self.assertEqual(r["native"][family]["status"],"budget_exceeded")
            self.assertIsNone(r["native"][family][field])
            self.assertEqual(r["covered"][family]["status"],"measured")
        self.assertEqual(r["native"]["seeded"]["status"],"measured")
        self.assertIsNone(r["native"]["fitted"]["held_out_nll"])
        mat = d.evaluate({"native":[a,b]},pairs,cfg,matrix_limit=0)["stages"]["native"]
        self.assertEqual(mat["fitted"]["status"],"matrix_exceeded")
        self.assertIsNone(mat["fitted"]["fit_nll"])
        self.assertEqual(mat["fitted"]["charged_cells"],0)
        self.assertEqual(mat["fixed"]["status"],"measured")

    def test_fit_and_training_certification_required(self):
        raw = {"fitted":{"converged":False,"gradient_gap_upper_bound_nats":2.,
                          "mean_log_likelihood":-3.},
               "uniform_same_model_mean_log_likelihood":-4.,"cross_fitted":None}
        opts = dict(n=2,charge=100,cell_budget=200,matrix_limit=10)
        fit = d.fit_summary(raw,1,**opts)
        self.assertEqual(fit["status"],"uncertified")
        self.assertIsNone(fit["fit_nll"])
        self.assertIsNone(fit["held_out_nll"])
        raw["fitted"].update(converged=True,gradient_gap_upper_bound_nats=0.)
        raw["cross_fitted"] = {"all_training_fits_converged":False,
                               "mean_held_out_log_likelihood":-3.5,
                               "per_fold":[{"fit":{"gradient_gap_upper_bound_nats":0.}},
                                           {"fit":{"gradient_gap_upper_bound_nats":2.}}]}
        fit = d.fit_summary(raw,1,**opts)
        self.assertEqual(fit["fit_nll"],3.)
        self.assertIsNone(fit["held_out_nll"])

    def test_bad_input_is_never_silently_truncated(self):
        a,_,pairs,cfg = fixture()
        for stages,bad_pairs,config,kwargs in (
                ({"truth":[a]},pairs,cfg,{}),
                ({"native":a},pairs,cfg,{}),
                ({"native":[""]},pairs,cfg,{}),
                ({"native":[a]},pairs,replace(cfg,max_assembly_bases=5),{}),
                ({"native":[a]},pairs+[pairs[0]],cfg,{}),
                ({"native":None},[(( "A",""),("A","I"))],cfg,{}),
                ({"native":[a]},pairs,cfg,{"cell_budget":-1}),
                ({"native":[a]},pairs,cfg,{"matrix_limit":1_000_001})):
            with self.subTest(stages=list(stages),kwargs=kwargs), self.assertRaises(ValueError):
                d.evaluate(stages,bad_pairs,config,**kwargs)

    def test_seed_truncation_is_not_an_exact_value(self):
        # All exact 5-base seed blocks are interrupted by one low-quality
        # substitution, but the true full fragment remains probable.
        a,_,pairs,cfg = fixture()
        left,right = pairs[0]
        def damage(read):
            bases,quals = map(list,read)
            for i in (2,7,12,17):
                bases[i] = next(b for b in "ACGT" if b != bases[i])
                quals[i] = "#"
            return "".join(bases),"".join(quals)
        cfg = replace(cfg,likelihood_base_budget=2_000_000)
        r = d.evaluate({"native":[a]},[(damage(left),damage(right))],cfg)["stages"]["native"]
        self.assertEqual(r["fixed"]["status"],"measured")
        self.assertEqual(r["seeded"]["status"],"measured")
        self.assertLess(r["fixed"]["mean_pair_nll"]+1.,r["seeded"]["mean_pair_nll_upper_bound"])

    def test_negative_or_nonfinite_fit_gap_is_not_a_certificate(self):
        for gap in (-1., float("nan"),float("inf")):
            raw = {"fitted":{"converged":True,"gradient_gap_upper_bound_nats":gap,
                             "mean_log_likelihood":-3.},
                   "uniform_same_model_mean_log_likelihood":-4.,"cross_fitted":None}
            with self.subTest(gap=gap), self.assertRaisesRegex(ValueError,"invalid stage fit certificate"):
                d.fit_summary(raw,1,n=1,charge=100,cell_budget=200,matrix_limit=10)
