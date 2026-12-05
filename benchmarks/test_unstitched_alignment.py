import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from benchmarks import mixture_alignment as m
from benchmarks import unstitched_alignment as u
from benchmarks.retention_policy import UNSTITCHED_SCORING, allowed
from benchmarks.retained_artifacts import seal_terminal_evidence, terminal_retire

class UnstitchedTests(unittest.TestCase):
    def test_numbered_paths_remain_independent(self):
        def row(seed,c):
            return {"seed":seed,"genome.pos":"2","q-cutoff":"15","A":str(c),
                    "C":"0","G":str(100-c),"T":"0","del":"0","coverage":"100"}
        rows=[row("1-HIV-a",100),row("2-HIV-a",0),row("1-HIV-a",100),row(m.G2P,0)]
        best,conf=m.read_counts(rows,10,seed_key=u.numbered_hiv)
        self.assertEqual(len(best),2)
        self.assertEqual(conf,set())
        self.assertEqual(m.stage_calls(best,conf,100),{2:m.bits("AG")})
        # Existing final score semantics are unchanged.
        old,old_conf=m.read_counts(rows[:3],10)
        self.assertEqual(old_conf,{("HIV-a",2)})
        self.assertEqual(m.stage_calls(old,old_conf,100),{})
    def test_no_auxiliary_assembly_credit(self):
        raw=b"region,q-cutoff,consensus-percent-cutoff,offset,sequence\n1-HIV-a,15,MAX,0,ACGT\nHIV1-CON-XX-Consensus-seed,15,MAX,0,TTTT\n"
        self.assertEqual(u.read_max(raw,uncovered=False),["ACGT"])
    def test_single_truth_not_redirected(self):
        with TemporaryDirectory() as t:
            p=Path(t)/"truth.fa";p.write_text(">a\nACGT\n>b\nACGG\n")
            self.assertFalse(u.required({"family":"minority_5pct","nominal_fractions":[.95,.05]},p))
            self.assertTrue(u.required({"family":"equal_strains","nominal_fractions":[.5,.5]},p))
    def test_missing_report_never_falls_back(self):
        with TemporaryDirectory() as t:
            root=Path(t);p=root/"truth.fa";p.write_text(">a\nACGT\n>b\nACGG\n")
            manifest={"family":"equal_strains","nominal_fractions":[.5,.5],"hidden_truth_file":p.name,
                      "sha256":{p.name:hashlib.sha256(p.read_bytes()).hexdigest()}}
            (root/"conseq.csv").write_text("final")
            with self.assertRaises(FileNotFoundError):
                u.evaluate(root,manifest,p,final_pin=hashlib.sha256(b"final").hexdigest())
    def test_exact_retention(self):
        with TemporaryDirectory() as t:
            root=Path(t).resolve(); scratch=root/"scratch";scratch.mkdir()
            hashes={}
            for name in UNSTITCHED_SCORING:
                self.assertTrue(allowed(name))
                self.assertTrue(allowed("scratch_"+name))
                (scratch/name).write_bytes(b"test\n")
                hashes[name]={"sha256":hashlib.sha256(b"test\n").hexdigest()}
            (scratch/"unstitched_remap.csv").write_bytes(b"large temporary")
            (scratch/"unstitched_aligned.csv").write_bytes(b"large temporary")
            source={"image":"a"*64}
            seal,_=seal_terminal_evidence(root,{"metrics":{"outputs":hashes}},source)
            terminal_retire(root,evidence_path=seal,source_hashes=source,container_dead=True,compress_tables=False)
            self.assertTrue(all((root/name).read_bytes()==b"test\n" for name in UNSTITCHED_SCORING))
            self.assertFalse((root/"scratch").exists())
            self.assertFalse(allowed("unstitched_remap.csv"))
            self.assertFalse(allowed("unstitched_aligned.csv"))
    def test_source_digest_mismatch(self):
        with TemporaryDirectory() as t:
            root=Path(t); (root/"unstitched_conseq.csv").write_bytes(b"x")
            with self.assertRaisesRegex(ValueError,"digest differs"):
                u.read_bound(root,"unstitched_conseq.csv","0"*64)
    def test_supported_exact_two_truths(self):
        ref="ACGTACCTGGATC"
        a,b=ref,ref[:4]+"G"+ref[5:]
        profile=m.truth_profile(a,b,ref)
        rows=[]
        for i,(x,y) in enumerate(zip(a,b),1):
            for j,z in enumerate((x,y),1):
                rows.append({"seed":f"{j}-HIV-a","genome.pos":str(i),"q-cutoff":"15",
                    **{k:str(100 if k==z else 0) for k in "ACGT"},"del":"0","coverage":"100"})
        best,conf=m.read_counts(rows,len(ref),seed_key=u.numbered_hiv)
        self.assertEqual(m.score(profile,m.stage_calls(best,conf,100),{})["score"],10000)
        best,conf=m.read_counts(rows[::2],len(ref),seed_key=u.numbered_hiv)
        self.assertLess(m.score(profile,m.stage_calls(best,conf,100),{})["score"],10000)

    def test_low_depth_minor_truth_not_silently_called_covered(self):
        ref="ACGTACCTGGATC"; b=ref[:4]+"G"+ref[5:]
        profile=m.truth_profile(ref,b,ref)
        best={}
        for i,(x,y) in enumerate(zip(ref,b),1):
            for k,z,n in (("1-HIV-a",x,180),("2-HIV-a",y,70)):
                counts=tuple(n if c==z else 0 for c in m.BASES)
                best[k,i]=(n,counts)
        self.assertEqual(m.score(profile,m.stage_calls(best,set(),1),{})["score"],10000)
        self.assertLess(m.score(profile,m.stage_calls(best,set(),100),{})["score"],10000)

    def test_no_multiplication_of_duplicate_depth(self):
        best={("1-HIV-a",1):(70,(70,0,0,0)),("2-HIV-a",1):(70,(70,0,0,0))}
        self.assertEqual(m.stage_calls(best,set(),100),{})
        self.assertEqual(m.stage_calls(best,set(),1),{1:1})

    def test_raw_assembly_preserved_independently(self):
        from benchmarks.retention_policy import RAW_ASSEMBLY_FILES
        with TemporaryDirectory() as t:
            root=Path(t).resolve(); scratch=root/"scratch";scratch.mkdir()
            name,=RAW_ASSEMBLY_FILES
            (scratch/name).write_bytes(b">a\nACGT\n")
            (scratch/"combined_contigs.fasta").write_bytes(b">a\nACGT\n>b\nTTTT\n")
            source={"image":"a"*64}
            seal,_=seal_terminal_evidence(root,{"metrics":{"outputs":{name:{"sha256":hashlib.sha256(b">a\nACGT\n").hexdigest()}}}},source)
            terminal_retire(root,evidence_path=seal,source_hashes=source,container_dead=True,compress_tables=False)
            self.assertEqual((root/name).read_bytes(),b">a\nACGT\n")
            self.assertFalse((root/"combined_contigs.fasta").exists())
