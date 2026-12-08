"""Matched input, stage, cohort and missingness regressions."""
from copy import deepcopy
import unittest

from benchmarks.assembler_bench import likelihood_comparison as audit
from benchmarks.assembler_bench import abundance_likelihood as m
from benchmarks.assembler_bench import exact_likelihood as e
from benchmarks.test_exact_likelihood_publication import base, proof


def case(alias, tools, *, cohort="real", changed_sample=(), alignment=True):
    """Synthetic proof-shaped fixtures for the comparison arithmetic."""
    row={"alias":alias,"failures":[],"score":{},"diagnostics":{},e.archive.KEY:{},e.KEY:{},m.KEY:{}}
    for tool,values in tools.items():
        b=base(tool=tool)
        b["source"].update(alias=alias,cohort=cohort)
        if tool in changed_sample:
            b["source"]["reads"]["R1"]="9"*64
        row[e.archive.KEY][tool]=b
        row["diagnostics"][tool]={}
        for stage in e.STAGES:
            v=values.get(stage)
            if v is None:
                b["stages"][stage]={"status":"unavailable","source_sha256":{},"counts":{},
                                     "values":{},"provenance":"no_verified_retained_stage"}
                continue
            seeded,exact,uniform,fit,held,align=v
            b["stages"][stage]["values"]["seeded_mean_pair_nll_upper_bound"]=seeded
            if exact is not None:
                p=proof(b,stage,value=exact)
                row[e.KEY].setdefault(tool,{})[stage]=p
                row["diagnostics"][tool][stage+"_"+e.METRIC]=exact
            if fit is not None:
                p={"schema":m.SCHEMA,"policy":m.POLICY,
                   "binding_sha256":e.digest(m.binding(b,stage)),
                   "implementation":m.SCIENCE,"fit_policy":m.FIT_POLICY,
                   "pairs":2,"components":1,"matrix_entries":2,"charged_cells":100,
                   "status":"measured","fit_nll":fit,"fit_gap_total_nats":0.,
                   "uniform_nll":uniform,"held_out_nll":held,
                   "fold_gaps_total_nats":[0.,0.] if held is not None else [None,0.]}
                row[m.KEY].setdefault(tool,{})[stage]=p
                row["diagnostics"][tool][stage+"_"+m.FIT]=fit
                if held is not None:
                    row["diagnostics"][tool][stage+"_"+m.HELD]=held
            if alignment and align is not None:
                if stage=="covered":
                    row["diagnostics"][tool]["covered_alignment_score"]=align
                else:
                    row["score"][tool]=align
    return row


def report(rows, *, cohort="real", revision="uncovered_whole_seed_max_v1", combined=True):
    tools=sorted({t for row in rows for t in row[e.archive.KEY]})
    run={"cohort":cohort,"tools":tools,"images":dict.fromkeys(tools,"a"*64),
         "samples":rows,"alignment_revision":revision}
    result={"runs":[run]}
    if combined:
        other=deepcopy(run)
        other["cohort"]="combined"
        for row in other["samples"]:
            row["alias"]=("R-" if cohort=="real" else "S-")+row["alias"]
        result["runs"].append(other)
    return result


class ComparisonTests(unittest.TestCase):
    def test_rank_reversal_and_within_arm_differences(self):
        # Seeded favors Ivanka, exact favors IVA; fitted favors Ivanka
        # again, held-out ties. Alignment is higher-is-better.
        r=case("R001",{"ivanka":{"covered":(4.,3.5,3.4,2.2,3.1,9000.)},
                       "iva":{"covered":(5.,2.,3.,2.5,3.1,8000.)}})
        s=audit.summarize(report([r]))["cohorts"]["real"]["covered"]
        self.assertEqual(s["source_bound_stages"],2)
        self.assertEqual(s["metrics"]["fixed"],{"arms":2,"cases":1})
        self.assertEqual(s["within_arm_differences"]["seeded_minus_fixed"]["median"],1.75)
        self.assertEqual(s["within_arm_differences"]["uniform_minus_fitted"]["n"],2)
        self.assertEqual(s["ordering"]["seeded_vs_fixed"]["outcomes"]["reversed"],1)
        self.assertEqual(s["ordering"]["fixed_vs_fitted"]["outcomes"]["reversed"],1)
        self.assertEqual(s["ordering"]["fixed_vs_held_out"]["outcomes"]["right_tie"],1)
        self.assertEqual(s["ordering"]["alignment_vs_fixed"]["outcomes"]["reversed"],1)
        self.assertEqual(s["ivanka_vs_original_rivals"]["fixed"]["iva"]["losses"],1)
        self.assertEqual(s["ivanka_vs_original_rivals"]["fitted"]["iva"]["wins"],1)
        self.assertEqual(s["ivanka_vs_original_rivals"]["held_out"]["iva"]["ties"],1)
        self.assertEqual(s["ivanka_vs_original_rivals"]["fixed"]["iva"]["mean"],-1.5)

    def test_missing_measurements_do_not_form_cross_case_pairs(self):
        r1=case("R001",{"ivanka":{"covered":(4.,3.,None,None,None,9000.)},
                         "iva":{"covered":(5.,None,3.,2.,None,8000.)}})
        r2=case("R002",{"ivanka":{"covered":(4.,None,3.,2.,2.2,9000.)},
                         "iva":{"covered":(5.,2.,None,None,None,8000.)}})
        s=audit.summarize(report([r1,r2]))["cohorts"]["real"]["covered"]
        self.assertEqual(s["metrics"]["fixed"],{"arms":2,"cases":2})
        self.assertEqual(s["metrics"]["fitted"],{"arms":2,"cases":2})
        self.assertEqual(s["ordering"]["fixed_vs_fitted"]["eligible_cases"],0)
        self.assertEqual(s["ivanka_vs_original_rivals"]["fixed"]["iva"]["n"],0)
        self.assertIsNone(s["ivanka_vs_original_rivals"]["fixed"]["iva"]["mean"])

    def test_incompatible_read_sample_excluded_and_counted(self):
        r=case("R001",{"ivanka":{"covered":(4.,3.,3.5,2.,2.1,9000.)},
                       "iva":{"covered":(5.,2.,3.,2.5,2.6,8000.)}},
               changed_sample=("iva",))
        s=audit.summarize(report([r]))["cohorts"]["real"]["covered"]
        self.assertEqual(s["ordering"]["fixed_vs_held_out"]["outcomes"]["incompatible_input"],1)
        self.assertEqual(s["ordering"]["fixed_vs_held_out"]["comparable_cases"],0)
        self.assertEqual(s["ivanka_vs_original_rivals"]["fixed"]["iva"]["incompatible_input"],1)
        self.assertEqual(s["ivanka_vs_original_rivals"]["fixed"]["iva"]["n"],0)
        # Within-arm differences still have valid same-source comparisons.
        self.assertEqual(s["within_arm_differences"]["seeded_minus_fixed"]["n"],2)

    def test_stage_and_cohort_separation(self):
        v=(4.,3.,3.5,2.,2.1,9000.)
        r=case("H001",{"ivanka":{"covered":v,"uncovered":v}},cohort="synthetic")
        s=audit.summarize(report([r],cohort="synthetic"))["cohorts"]["synthetic"]
        self.assertEqual(s["covered"]["metrics"]["fixed"]["arms"],1)
        self.assertEqual(s["uncovered"]["metrics"]["fixed"]["arms"],1)
        self.assertNotIn("alignment",s["covered"]["metrics"])
        self.assertNotIn("alignment_vs_fixed",s["covered"]["ordering"])
        physical=case("R001",{"ivanka":{"covered":v,"uncovered":v}})
        q=audit.summarize(report([physical],revision="historical"))["cohorts"]["real"]
        self.assertEqual(q["covered"]["metrics"]["alignment"]["arms"],0)
        self.assertEqual(q["uncovered"]["metrics"]["alignment"]["arms"],0)

    def test_tampered_or_duplicate_evidence_fails_closed(self):
        v=(4.,3.,3.5,2.,2.1,9000.)
        r=case("R001",{"ivanka":{"covered":v}})
        bad=report([r])
        bad["runs"][0]["samples"][0][e.KEY]["ivanka"]["covered"]["value"]=1.
        with self.assertRaises(ValueError):
            audit.summarize(bad)
        with self.assertRaises(ValueError):
            audit.summarize(report([r,deepcopy(r)],combined=False))

    def test_zero_and_ties_are_not_missing(self):
        cases={"one":{"ivanka":{"sample":"same","fixed":0.,"fitted":0.},
                       "iva":{"sample":"same","fixed":0.,"fitted":1e-9}}}
        s=audit.summarize_stage(cases,"real")
        self.assertEqual(s["ordering"]["fixed_vs_fitted"]["outcomes"]["both_tied"],1)
        self.assertEqual(s["ivanka_vs_original_rivals"]["fixed"]["iva"]["ties"],1)


if __name__=="__main__":
    unittest.main()


class CommonPanelTests(unittest.TestCase):
    def test_complete_arms_and_compatible_pairs(self):
        from benchmarks.assembler_bench.likelihood_comparison import common_panel
        a=dict(sample="x",seeded=3,fixed=2,fitted=1,held_out=2,alignment=10)
        b=dict(a,fixed=1,alignment=9)
        cases={"case":{"ivanka":a,"iva":b,"abyss":dict(a,sample="y"),
                       "velvet":{k:v for k,v in a.items() if k!="held_out"},
                       "spades":{k:v for k,v in a.items() if k!="alignment"}}}
        p=common_panel(cases,"real")
        self.assertEqual((p["complete_arms"],p["eligible_pairs"],p["comparable_pairs"],p["incompatible_pairs"]),(3,3,1,2))
        self.assertEqual(len(p["ordering"]),10)
        for order in p["ordering"].values():
            self.assertEqual(sum(order["outcomes"].values()),3)
            self.assertEqual(order["outcomes"]["incompatible_input"],2)
        self.assertEqual(p["ordering"]["fixed_vs_alignment"]["outcomes"]["reversed"],1)
        q=common_panel(cases,"synthetic")
        self.assertEqual(q["complete_arms"],4)
        self.assertEqual(len(q["ordering"]),6)
        self.assertEqual(common_panel({},"real")["comparable_pairs"],0)


class CaseBalancedTests(unittest.TestCase):
    def test_equal_case_weight_not_equal_pair_weight(self):
        # Six agreeing pairs in a four-arm case; one reversal in a
        # two-arm case; one incomparable case and one all-tie case.
        cases = {
            "large": {str(i): {"sample":"x","fixed":i,"fitted":i}
                      for i in range(4)},
            "small": {"a":{"sample":"x","fixed":0,"fitted":1},
                      "b":{"sample":"x","fixed":1,"fitted":0}},
            "incompatible": {"a":{"sample":"x","fixed":0,"fitted":0},
                             "b":{"sample":"y","fixed":1,"fitted":1}},
            "ties": {"a":{"sample":"x","fixed":0,"fitted":0},
                     "b":{"sample":"x","fixed":0,"fitted":0}}}
        r=audit.compare_orders(cases,"fixed","fitted")
        self.assertEqual(r["outcomes"]["same"],6)
        self.assertEqual(r["outcomes"]["reversed"],1)
        q=r["case_balanced"]
        self.assertEqual(q["comparable_cases"],3)
        self.assertEqual(q["decisive_cases"],2)
        self.assertEqual(q["mean_fraction_by_outcome"]["reversed"],1/3)
        self.assertEqual(q["mean_fraction_by_outcome"]["both_tied"],1/3)
        self.assertEqual(q["mean_reversal_fraction_among_decisive_pairs"],.5)
        empty=audit.compare_orders({},"fixed","fitted")["case_balanced"]
        self.assertEqual(empty["comparable_cases"],0)
        self.assertIsNone(empty["mean_fraction_by_outcome"]["reversed"])
        self.assertIsNone(empty["mean_reversal_fraction_among_decisive_pairs"])
