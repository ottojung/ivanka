import unittest
from benchmarks import mixture_alignment as m

class Mixtures(unittest.TestCase):
    def test_jaccard_exact_integer(self):
        self.assertEqual(m.points(m.bits("AG"),m.bits("AG")),30)
        self.assertEqual(m.points(m.bits("AG"),m.bits("A")),0)
        self.assertEqual(m.points(m.bits("AG"),m.bits("AGT")),10)
        self.assertEqual(m.points(m.bits("AG"),m.bits("ACGT-")),-6)
        self.assertEqual(m.points(m.bits("AG"),0),-30)
        self.assertEqual(m.points(m.bits("A-"),m.bits("A-")),30)
    def test_exact_and_missing_variant(self):
        ref="ACGTACCTGGATC"
        a=ref; b=ref[:4]+"G"+ref[5:]
        p=m.truth_profile(a,b,ref)
        self.assertEqual(m.score(p,p[0],{})["score"],10000)
        self.assertLess(m.score(p,m.project(a,ref)[0],{})["score"],10000)
        self.assertEqual(m.score(p,{},{})["score"],0)
    def test_deletion_mixture_and_shared_deletion(self):
        ref="ACGTACCTGGATC"
        a=ref;b=ref[:5]+ref[6:]
        p=m.truth_profile(a,b,ref)
        self.assertIn(m.bits("C-"),p[0].values())
        self.assertEqual(m.score(p,p[0],{})["score"],10000)
        self.assertLess(m.score(p,m.project(a,ref)[0],{})["score"],10000)
        p=m.truth_profile(b,b,ref)
        self.assertEqual(p[2],len(b))
        self.assertEqual(m.score(p,p[0],{})["score"],10000)
    def test_insertion_mixture(self):
        ref="ACGTACCTGGATC"; a=ref; b=ref[:5]+"TTT"+ref[5:]
        p=m.truth_profile(a,b,ref)
        self.assertEqual(p[2],len(b))
        ins={i:(v,) for i,v in p[1].items()}
        self.assertEqual(m.score(p,p[0],ins)["score"],10000)
        self.assertLess(m.score(p,p[0],{})["score"],10000)
        self.assertEqual(m.insertion_masks("AtR-"),(1,24,5,16))
    def test_extra_insertions_reduce_score(self):
        ref="ACGTACCTGGATC"
        p=m.truth_profile(ref,ref,ref)
        self.assertLess(m.score(p,p[0],{5:((1,1,1),)})["score"],10000)
    def row(self,seed,pos,c):
        return {"seed":seed,"q-cutoff":"15","genome.pos":str(pos),
                **dict(zip(("A","C","G","T","del"),map(str,c),strict=True)),
                "coverage":str(sum(c))}
    def test_count_union_and_overlap(self):
        rows=[self.row("HIV-a",2,(70,0,30,0,0)),
              self.row("HIV-a",2,(70,0,30,0,0)),
              self.row("HIV-b",2,(0,0,0,100,0)),
              self.row(m.G2P,2,(0,100,0,0,0)),
              self.row("HIV-a",3,(7,0,0,0,3))]
        best,conflicts=m.read_counts(rows,10)
        self.assertEqual(len(best),4)
        self.assertFalse(conflicts)
        self.assertEqual(m.stage_calls(best,conflicts,100),{2:m.bits("AGT")})
        self.assertEqual(m.stage_calls(best,conflicts,1),{2:m.bits("AGT"),3:m.bits("A-")})
    def test_equal_depth_conflict_not_union(self):
        rows=[self.row("HIV-a",2,(100,0,0,0,0)),self.row("HIV-a",2,(0,100,0,0,0))]
        best,conflicts=m.read_counts(rows,10)
        self.assertEqual(conflicts,{("HIV-a",2)})
        self.assertEqual(m.stage_calls(best,conflicts,1),{})
        self.assertEqual(m.stage_calls(*m.read_counts(list(reversed(rows)),10),1),{})
    def test_tie_conflict_replaced_by_greater_depth(self):
        rows=[self.row("HIV-a",2,(100,0,0,0,0)),self.row("HIV-a",2,(0,100,0,0,0)),
              self.row("HIV-a",2,(200,0,0,0,0))]
        self.assertEqual(m.stage_calls(*m.read_counts(rows,10),1),{2:1})
    def test_exact_cutoff(self):
        rows=[self.row("HIV-a",2,(91,0,9,0,0)),self.row("HIV-a",3,(90,0,10,0,0))]
        self.assertEqual(m.stage_calls(*m.read_counts(rows,10),100),{2:1,3:5})
    def test_invalid_coverage(self):
        row=self.row("HIV-a",2,(100,0,0,0,0));row["coverage"]="99"
        with self.assertRaisesRegex(ValueError,"counts/depth"):
            m.read_counts([row],10)
    def test_insertion_dedup_and_conflict(self):
        def row(seed,s):
            return {"seed":seed,"ref_genome_pos":"3","mixture_cutoff":"0.100","insertion":s}
        rows=[row("1-HIV-a","aT"),row("1-HIV-a","aT"),row("2-HIV-b","GT")]
        result,conflicts=m.read_insertions(rows,10)
        self.assertEqual(result,{3:((4,8),(17,8))})
        self.assertEqual(conflicts,0)
        result,conflicts=m.read_insertions(rows+[row("1-HIV-a","GG")],10)
        self.assertEqual(result,{3:((4,8),)})
        self.assertEqual(conflicts,1)

    def test_truth_order_is_irrelevant(self):
        a="ACGTACCTGGATC"
        b="ACGTTTACCTGGCTC"
        self.assertEqual(m.truth_profile(a,b,a),m.truth_profile(b,a,a))

    def test_full_set_is_not_wildcard(self):
        ref="ACGTACCTGGATC"
        profile=m.truth_profile(ref,ref,ref)
        all_calls={i:m.bits("ACGT-") for i in profile[0]}
        self.assertEqual(m.score(profile,all_calls,{})["score"],0)

    def test_affine_coordinate_scan_against_brute_force(self):
        from itertools import product
        profile=({i+1:1 for i in range(5)}, {}, 5)
        for calls in product((0,1,4,5),repeat=5):
            columns=[(1,x) for x in calls]
            expected=0
            for a in range(len(columns)):
                for b in range(a+1,len(columns)+1):
                    score=0
                    missing=False
                    for t,x in columns[a:b]:
                        score+=m.points(t,x) if x else -m.SCALE*(1 if missing else 2)
                        missing=not x
                    expected=max(expected,score)
            actual=m.score(profile,{i+1:x for i,x in enumerate(calls)}, {})["score"]
            self.assertAlmostEqual(actual,10000*expected/(m.SCALE*5))

    def test_related_selection_and_source_drift(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from hashlib import sha256
        from unittest.mock import patch
        with TemporaryDirectory() as temp:
            path=Path(temp)/"truth.fasta"
            path.write_text(">a\nACGTACCTGGATC\n>b\nACGTGCCTGGATC\n")
            manifest={"family":"equal_strains","nominal_fractions":[0.5,0.5],
                      "hidden_truth_file":"truth.fasta","sha256":{"truth.fasta":"0"*64}}
            self.assertTrue(m.related(manifest,path))
            with self.assertRaisesRegex(ValueError,"truth hash mismatch"):
                m.evaluate(Path(temp),manifest,path,covered_pin="0"*64)
            self.assertFalse(m.related({**manifest,"nominal_fractions":[.9,.1]},path))
            self.assertFalse(m.related({**manifest,"family":"hcv_hiv_30pct"},path))
            with self.assertRaisesRegex(ValueError,"unreviewed"):
                m.related({**manifest,"family":"unrecognized"},path)
            manifest["sha256"]["truth.fasta"]=sha256(path.read_bytes()).hexdigest()
            with patch.object(m,"hxb2",return_value="ACGTACCTGGATC"):
                with self.assertRaises(FileNotFoundError):
                    m.evaluate(Path(temp),manifest,path,covered_pin="0"*64)

    def test_monotonic_extension_never_rewrites_score(self):
        from benchmarks.assembler_bench.mixture_publication import merge_measurement
        before={"covered":{"score":10},"uncovered":None}
        after={**before,"uncovered":{"score":20}}
        self.assertEqual(merge_measurement(before,after),after)
        with self.assertRaisesRegex(ValueError,"immutable"):
            merge_measurement(after,{**after,"covered":{"score":11}})
