"""Whole-allele spanning evidence, no reference and no arbitrary path choice."""
import random
import unittest

from benchmarks.expanded import anchored_allele_support as a


def seq(seed,n):
    rng=random.Random(seed)
    return "".join(rng.choice("ACGT") for _ in range(n))


def read(s,q="I"):
    return s,q*len(s)


class AnchoredAlleleSupport(unittest.TestCase):
    def test_indel_direct_full_spans_both_strands_and_quality(self):
        prefix,suffix=seq(12,100),seq(21,100)
        left=prefix+seq(31,55)+suffix
        right=prefix+suffix
        events,_=a.discover(left,right,25)
        self.assertEqual(len(events),1)
        info,(long,short)=events[0]
        self.assertEqual(info["left_minus_right_bases"],55)
        pairs=[(read(long),read(a.reverse(long))),
               (read(short),read("NNNN")),
               (read(long),read(short)),
               (read(long,"!"),read("NNNN")),
               (read(long[:25]),read(long[-25:]))]
        report=a.compare(left,right,pairs)
        self.assertEqual(report["blocks"][0]["pair_categories"],
                         {"left_only":1,"right_only":1,"both":1,"neither":2})
        self.assertTrue(report["blocks"][0]["left_spannable"])
        # Different presentation orientations preserve the actual allele counts.
        rc=a.compare(left,a.reverse(right),pairs)
        self.assertEqual(rc["blocks"][0]["pair_categories"],
                         report["blocks"][0]["pair_categories"])

    def test_different_path_ties_and_repeats_fail_closed(self):
        with self.assertRaises(ValueError):
            a.longest_path(["AAAA","CCCC"])
        self.assertEqual(a.longest_path(["AAAA","TTTT"]),"AAAA")
        self.assertEqual(a.unique_anchors("A"*100,25),{})
        self.assertEqual(a.discover("A"*100,"A"*200,25)[0],[])
        with self.assertRaises(ValueError):
            a.compare("AAAA","CCCC",[])

    def test_unspannable_allele_is_explicit_not_negative_proof(self):
        prefix,suffix=seq(12,100),seq(21,100)
        left=prefix+seq(31,400)+suffix
        right=prefix+suffix
        events,_=a.discover(left,right,25)
        self.assertEqual(len(events),1)
        _,(long,short)=events[0]
        report=a.compare(left,right,[(read(short),read(long[:50]))])
        row=report["blocks"][0]
        self.assertFalse(row["left_spannable"])
        self.assertTrue(row["right_spannable"])
        self.assertEqual(row["pair_categories"]["right_only"],1)

    def test_short_offset_change_with_overlapping_anchors(self):
        # Two unique collinear anchors may overlap on one allele around
        # a short homopolymer; widening must keep the same offset runs.
        prefix,suffix=seq(41,120),seq(42,120)
        left=prefix+"AAA"+suffix
        right=prefix+"AA"+suffix
        events,_=a.discover(left,right,25)
        self.assertEqual(len(events),1)
        info,(long,short)=events[0]
        self.assertEqual(info["left_minus_right_bases"],1)
        result=a.compare(left,right,[(read(long),read("NNNN")),(read(short),read("NNNN"))])
        self.assertEqual(result["blocks"][0]["pair_categories"]["left_only"],1)
        self.assertEqual(result["blocks"][0]["pair_categories"]["right_only"],1)
