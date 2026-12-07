"""Small independent fixtures for canonical mixed/unchanged/variant views."""
import copy
import unittest

from benchmarks.assembler_bench import mixture_canonical as c
from benchmarks.assembler_bench.mixture_publication import base_key


class CanonicalViewTests(unittest.TestCase):
    def setUp(self):
        self.run={"id":"fixture","cohort":"synthetic","tools":["a","b"],
                  "images":{"a":"aa","b":"bb"},"samples":[
            {"alias":"x","family":"equal_strains","score":{"a":99,"b":88},
             "diagnostics":{"a":{c.COVERED:99,c.MINIMUM:.25},
                            "b":{c.COVERED:88}},
             "measurement_evidence":{"a":{"image_sha256":"aa","output_sha256":"out"},
                                     "b":{"image_sha256":"bb","output_sha256":"missing"}}},
            {"alias":"y","family":"single","score":{"a":50,"b":30},
             "diagnostics":{"a":{c.COVERED:25,c.MINIMUM:.25},"b":{c.COVERED:20}}}]}
        self.registry={"base":{base_key("x","a","aa","out"):{
            "alias":"x","tool":"a","image_sha256":"aa","covered_sha256":"out",
            "covered":{"score":70},"uncovered":{"score":80}}},
            "versions":{"sha":{"identity":"cc","tool":"a","alias":"x--variant",
                               "input_sha256":"input","covered":{"score":8},
                               "uncovered":{"score":9}}}}
        self.evidence={"assemblers":[],"mixture_alignment":self.registry,
            "image_versions":[{"tool":"a","identity":"cc","container_image_id":"cc",
                 "kind":"image","preferred":True,"source_epoch":1,"cases":[{
                     "cohort":"synthetic","canonical_alias":"x--variant","family":"equal_strains",
                     "input_variant":"calibrated","input_sha256":"input","evidence_sha256":"sha",
                     "outcome":"success"}]}]}

    def test_no_max_fallback_and_distinct_variant(self):
        rows,entries,default=c.all_values(self.run,self.evidence,self.registry,{})
        self.assertEqual(rows["x"]["values"],{"a":[80,70]})
        self.assertEqual(rows["y"]["values"],{"a":[50,25],"b":[30,20]})
        self.assertEqual(rows["x--variant"]["values"],{"a--cc":[9,8]})
        self.assertEqual(default,["a--cc","b"])
        self.assertIn("a--cc",entries)
        self.assertEqual(c.deltas(rows,"a","b","alignment"),[20])
        self.assertEqual(c.deltas(rows,"a","b",c.METRICS[2],scale_tools={"a","b"}),[.037500000000000006])

    def test_weighted_delta_matches_binding_shared_q(self):
        # The mixture certificate consumer must use the same Q as the gate:
        # Q=(1-UM)*(C_i-C_r)/M, with zero UM giving full weight.
        from benchmarks.weighted_alignment import weighted_difference
        rows = {"x": {"values": {"a": [0, 120], "b": [0, 80]},
                      "minimum": 0.1, "base_scale": 120}}
        self.assertEqual(c.deltas(rows, "a", "b", c.METRICS[2],
                                  scale_tools={"a", "b"}),
                         [weighted_difference(120, 80, 0.1, 120)])
        rows["x"]["minimum"] = 0
        self.assertEqual(c.deltas(rows, "a", "b", c.METRICS[2],
                                  scale_tools={"a", "b"}),
                         [weighted_difference(120, 80, 0, 120)])

    def test_certificate_validation_rejects_tampering(self):
        report={"runs":[self.run]}
        canonical=c.build(report,self.evidence,{})
        self.registry["canonical"]=canonical
        c.validate(report,self.evidence,{})
        self.assertEqual(canonical,c.build(copy.deepcopy(report),copy.deepcopy(self.evidence),{}))
        canonical["views"]["fixture"]["rows"]["x"]["values"]["a"][0]=100
        with self.assertRaisesRegex(ValueError,"canonical mixture"):
            c.validate(report,self.evidence,{})

    def test_version_input_mismatch_fails(self):
        self.registry["versions"]["sha"]["input_sha256"]="wrong"
        with self.assertRaisesRegex(ValueError,"version binding"):
            c.all_values(self.run,self.evidence,self.registry,{})

    def test_physical_only_untouched(self):
        self.run["cohort"]="real"
        self.assertEqual(c.build({"runs":[self.run]},self.evidence,{})["views"],{})
