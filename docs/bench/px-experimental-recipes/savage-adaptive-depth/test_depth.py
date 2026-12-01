"""Independent artificial data: no cohort truth, no benchmark execution."""
import gzip, tempfile, unittest
from pathlib import Path
from random import Random
from depth import plan, read_sequences


def fixture(length, depth, error=0., mixture=False, seed=1):
    rng=Random(seed)
    genome=bytes(rng.choices(b"ACGT",k=length))
    second=bytearray(genome)
    for i in range(0,length,11):
        second[i]=rng.choice([b for b in b"ACGT" if b!=second[i]])
    second=bytes(second)
    rc=bytes.maketrans(b"ACGT",b"TGCA")
    reads=[]
    for _ in range(round(length*depth/125)):
        g=second if mixture and rng.random()<.2 else genome
        start=rng.randrange(length-124)
        seq=bytearray(g[start:start+125])
        for j in range(len(seq)):
            if rng.random()<error:
                seq[j]=rng.choice([b for b in b"ACGT" if b!=seq[j]])
        seq=bytes(seq)
        reads.append(seq.translate(rc)[::-1] if rng.random()<.5 else seq)
    return reads


class Tests(unittest.TestCase):
    def test_deterministic_mixed_coverage(self):
        for depth, error, mixed in [(100,0,False),(500,0,False),
                                    (1500,.01,True),(3000,.03,True)]:
            reads=fixture(1200,depth,error,mixed)
            value=plan(lambda:iter(reads))
            self.assertEqual(value,plan(lambda:iter(reads)))
            self.assertGreaterEqual(value["patches"],1 if depth<1000 else 2)
            self.assertLessEqual(value["patches"],1 if depth<1000 else 5)
            print("ARTIFICIAL",depth,error,mixed,value,flush=True)
    def test_repeat_counts_reads_not_occurrences(self):
        seqs=[b"A"*150]*3000
        value=plan(lambda:iter(seqs))
        self.assertGreaterEqual(value["patches"],3)
        self.assertLessEqual(value["patches"],4)
    def test_empty_and_ambiguous(self):
        self.assertEqual(plan(lambda:iter([]))["patches"],1)
        self.assertEqual(plan(lambda:iter([b"N"*100]*10))["patches"],1)
    def test_fastq_plain_gzip_and_malformed(self):
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp)/"reads.fastq"
            data=b"@a\nACGT\n+\n!!!!\n"
            p.write_bytes(data)
            q=p.with_suffix(".gz")
            q.write_bytes(gzip.compress(data))
            self.assertEqual(list(read_sequences([p,q])),[b"ACGT"]*2)
            p.write_bytes(data[:-3])
            with self.assertRaises(ValueError):
                list(read_sequences([p]))


class AdapterTests(unittest.TestCase):
    def test_replaces_only_frozen_default(self):
        from adaptive import adapt
        from unittest.mock import patch
        args=["-p1","first","-p2","second","--split","1","-t","2","-o","work"]
        with patch("adaptive.plan", return_value={"patches":4}) as choose:
            new, data=adapt(args)
            self.assertEqual(new,args[:5]+["4"]+args[6:])
            self.assertEqual(data,{"patches":4})
            choose.assert_called_once()
        explicit=args[:5]+["3"]+args[6:]
        self.assertEqual(adapt(explicit),(explicit,None))
        self.assertEqual(adapt(["--split","1"]),(["--split","1"],None))
