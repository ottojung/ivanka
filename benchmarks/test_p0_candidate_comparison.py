import unittest
from unittest.mock import patch

from benchmarks.expanded import p0_candidate_comparison as c
from benchmarks.uncovered_consensus import COVERED_PHYSICAL_ORIGIN


class CandidateComparisonTests(unittest.TestCase):
    def test_shared_scale_uses_both_candidate_versions(self):
        def arm(score,digest):
            return {"status":"success","score":score,"score_origin":COVERED_PHYSICAL_ORIGIN,
                    "output_sha256":{"conseq.csv":digest}}
        row={"id":"R001","input_sha256":"a"*64,"results":{"ivanka":arm(120,"b"*64),"iva":arm(100,"c"*64)}}
        old={"read_fingerprint":"a"*64,"score":200,"conseq_sha256":"d"*64}
        with patch.object(c,"row_weight",return_value=(.25,{"ivanka":.75})):
            result=c.compare_one(row,old)
        self.assertNotIn("common_scale", result)
        self.assertAlmostEqual(result["delta"], (120-200)/(0.25*0.25))
        self.assertFalse(result["final_bytes_equal"])
        with self.assertRaisesRegex(ValueError,"input differs"):
            c.compare_one(row,dict(old,read_fingerprint="0"*64))

    def test_unavailable_weight_not_a_zero(self):
        row={"id":"R001","input_sha256":"a"*64,"results":{
            "ivanka":{"status":"success","score":10,"score_origin":COVERED_PHYSICAL_ORIGIN}}}
        old={"read_fingerprint":"a"*64,"score":10}
        with patch.object(c,"row_weight",return_value=(None,{})):
            self.assertEqual(c.compare_one(row,old)["status"],"shared_weight_unavailable")
        row["results"]["ivanka"]={"status":"failed"}
        self.assertEqual(c.compare_one(row,old)["status"],"current_not_success")
