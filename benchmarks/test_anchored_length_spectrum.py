"""Direct flanking read spans with explicit length opportunity and conflicts."""
import random
import unittest
from benchmarks.expanded import anchored_length_spectrum as s


def seq(seed,n):
    rng=random.Random(seed)
    return "".join(rng.choice("ACGT") for _ in range(n))


def read(word,q="I"):
    return word,q*len(word)


class AnchoredLengthSpectrum(unittest.TestCase):
    def test_length_eligibility_is_direction_aware(self):
        a,b=seq(10,25),seq(11,25)
        long=a+seq(12,55)+b
        short=a+b
        words=(long,short)
        self.assertEqual(s.observed_spans(*read(short),words,25,20),{(50,"right",False)})
        self.assertEqual(s.observed_spans(*read(short+seq(14,55)),words,25,20),{(50,"right",True)})
        self.assertEqual(s.observed_spans(*read(s.reverse(short)+seq(14,55)),words,25,20),{(50,"right",True)})
        self.assertEqual(s.observed_spans(*read(long),words,25,20),{(105,"left",True)})
        self.assertEqual(s.observed_spans(*read(a+seq(15,55)+b),words,25,20),{(105,"other",True)})
        self.assertEqual(s.observed_spans(*read(long,"!"),words,25,20),set())
        self.assertIsNone(s.observed_spans(*read(a+long),words,25,20))

    def test_conflict_and_observed_sequence_pair_signatures(self):
        p,q=seq(4,100),seq(5,100)
        left=p+seq(6,55)+q
        right=p+q
        from benchmarks.expanded.anchored_allele_support import discover
        events,_=discover(left,right,25)
        self.assertEqual(len(events),1)
        _,(long,short)=events[0]
        one=(read(long),read("NNNN"))
        two=(read(short),read("NNNN"))
        result=s.compare(left,right,[one,one,two,(read(long),read(short))])
        block=result["blocks"][0]
        self.assertEqual(block["pair_records"]["all"]["categories"],
                         {"left":2,"right":1,"conflicting_lengths":1})
        self.assertEqual(block["pair_records"]["length_eligible"]["categories"],
                         {"left":2,"insufficient_opportunity":1,"conflicting_lengths":1})
        self.assertEqual(block["distinct_observed_sequence_pair_signatures"]["all"]["categories"],
                         {"left":1,"right":1,"conflicting_lengths":1})
