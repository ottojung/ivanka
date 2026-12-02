"""Conservative paired geometry diagnostics do not choose among placements."""
import random
import unittest
from benchmarks.expanded import paired_path_geometry as g


def seq(seed,n):
    rng=random.Random(seed)
    return "".join(rng.choice("ACGT") for _ in range(n))


def read(s,q="I"):
    return s,q*len(s)


def pair(path,left,right,n=70):
    return read(path[left:left+n]),read(g.reverse(path[right:right+n]))


class PairedPathGeometry(unittest.TestCase):
    def test_indel_between_reads_changes_span_not_observations(self):
        a,b=seq(1,150),seq(2,160)
        left=a+seq(3,55)+b
        right=a+b
        result=g.compare(left,right,[pair(left,20,230)],k=21)
        self.assertEqual(result["cross_geometry_counts"],{"inward:inward":1})
        self.assertEqual(result["left"]["inward_span"]["p50"],280)
        self.assertEqual(result["right"]["inward_span"]["p50"],225)
        self.assertEqual(result["left_minus_right_inward_span"]["p50"],55)
        self.assertEqual(result["large_span_deltas"][0]["pairs"],1)
        self.assertEqual(result["shifted_span_groups"][0]["left"]["p50"],280)
        self.assertEqual(result["shifted_span_groups"][0]["right"]["p50"],225)
        result=g.compare(left,g.reverse(right),[pair(left,20,230)],k=21)
        self.assertEqual(result["left_minus_right_inward_span"]["p50"],55)

    def test_ambiguous_or_conflicting_offsets_do_not_become_placements(self):
        s=seq(20,300)
        k=21
        lookup=g.index(s,k)
        w=[(0,s[0:k]),(k,s[2*k:3*k])]
        self.assertEqual(g.locate(w,3*k,k,lookup),("conflict",None))
        self.assertEqual(g.locate([(0,s[:k])],60,k,lookup),
                         ("insufficient_anchor_span",None))
        self.assertEqual(g.index("A"*100,k),{})
        self.assertEqual(g.locate([],60,k,lookup),("no_unique_anchor",None))

    def test_quality_and_geometry_states(self):
        path=seq(14,300)
        a,b=pair(path,20,100)
        result=g.compare(path,path,[(a,read(b[0],"!"))],k=21)
        self.assertEqual(result["cross_geometry_counts"],{"unresolved:unresolved":1})
        self.assertEqual(g.geometry((10,1),(20,1),(70,70),300),("same_strand",None))
        self.assertEqual(g.geometry((100,1),(10,-1),(70,70),300),("outward",None))
        self.assertEqual(g.geometry((-1,1),(10,-1),(70,70),300),("overhang",None))
        self.assertEqual(g.geometry((20,-1),(10,1),(70,70),300),("inward",80))
        self.assertEqual(g.summary({})["p50"],None)
        with self.assertRaises(ValueError):
            g.compare(path,path,[])
