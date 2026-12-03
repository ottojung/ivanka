import unittest
from benchmarks.expanded import p0_risk_order as r
from benchmarks.weighted_alignment import WEIGHTED


class RiskOrderTests(unittest.TestCase):
    def test_aggregate_risk_only_prioritizes_missing(self):
        historical=[{"id":i,WEIGHTED:{"ivanka":.5,"iva":.5}} for i in sorted(r.ALIASES)]
        historical[1][WEIGHTED]["iva"]=.9
        historical[2][WEIGHTED]["iva"]=.6
        historical[3][WEIGHTED]["iva"]=.1
        observed=[{"id":"R001",WEIGHTED:{"ivanka":.6,"iva":.5}}]
        rows,margins=r.rank(historical,observed,r.ALIASES-{"R001"})
        self.assertEqual(rows[0]["alias"],"R002")
        self.assertEqual(rows[1]["alias"],"R003")
        self.assertEqual({row["alias"] for row in rows},r.ALIASES-{"R001"})
        self.assertTrue(all(m["observed_pairs"]==1 for m in margins))
        self.assertEqual(rows[0]["reason"]["rival"],"iva")
        with self.assertRaisesRegex(ValueError,"roster"):
            r.rank(historical,observed,r.ALIASES)

    def test_zero_is_not_a_gain_or_loss_at_zero_power(self):
        self.assertEqual(r.term(0,1,0),0)
        self.assertEqual(r.term(-.1,1,0),-1)
        self.assertEqual(r.term(.1,1,0),1)
