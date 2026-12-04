import unittest
from types import SimpleNamespace
from benchmarks.expanded.p1_original_order import rank
from benchmarks.uncovered_consensus import COVERED_SYNTHETIC_ORIGIN


class OriginalOrderTests(unittest.TestCase):
    def test_only_original_witnessed_unmeasured_and_priority(self):
        def arm(score):
            return {"status":"success","score":score,"score_origin":COVERED_SYNTHETIC_ORIGIN}
        def row(case,old,best):
            return {"id":case,"family":"test","input_sha256":case,
                    "results":{"ivanka":arm(old),"iva":arm(best)}}
        frozen={x["id"]:x for x in (row("a",90,100),row("b",50,100),
                row("c",1,100),row("d",10,100),row("e",80,100))}
        registry=SimpleNamespace(cases={k:{} for k in frozen},
                                 witness=lambda r:[] if r["id"]=="c" else ["iva"])
        actual=rank(frozen,{"d":frozen["d"]},registry)
        self.assertEqual([r["case"] for r in actual],["b","e","a"])
        self.assertEqual(actual[0]["historical_floor_deficit"],40)
        with self.assertRaisesRegex(ValueError,"input"):
            rank(frozen,{"d":{"input_sha256":"wrong"}},registry)
        with self.assertRaisesRegex(ValueError,"roster"):
            rank(frozen,{"unknown":{}},registry)

    def test_missing_score_not_inferred_loss(self):
        row={"id":"a","family":"test","input_sha256":"x","results":{}}
        registry=SimpleNamespace(cases={"a":{}},witness=lambda r:["iva"])
        self.assertIsNone(rank({"a":row},{},registry)[0]["historical_floor_deficit"])
