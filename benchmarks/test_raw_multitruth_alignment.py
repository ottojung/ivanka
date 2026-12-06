import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from benchmarks.raw_multitruth_alignment import score_panel,raw_source,evaluate
from benchmarks.expanded.score import reverse_complement

A="ACGTCAGTCCGATGACCTGATCAGGACTTGCA"
B="ACGTCAGTCCGATGACCTGATCAGGACTAGCA"
P=(("a",A),("b",B))

class RawTests(unittest.TestCase):
    def test_perfect(self):
        self.assertEqual(score_panel(P,[A,B])["score"],10000)
        self.assertEqual(score_panel(P,[reverse_complement(B),A])["score"],10000)
    def test_one_truth_duplicates_and_orientation(self):
        for contigs in ([A],[A,A],[A,reverse_complement(A)]):
            self.assertEqual(score_panel(P,contigs)["score"],5000)
        self.assertEqual(score_panel(P,[])["score"],0)
    def test_near_duplicate_favoring_same_truth(self):
        # Error on a shared site does not turn a duplicate of A into B.
        self.assertEqual(score_panel(P,[A,A[:6]+"A"+A[7:]])["score"],5000)
    def test_fragmented_truth_and_mosaic(self):
        self.assertLess(score_panel(P,[A[:16],B[16:]])["score"],10000)
        self.assertLess(score_panel(P,[A+B])["score"],10000)
    def test_length_balance(self):
        p=(("long",A),("short","TTTTTT"))
        self.assertEqual(score_panel(p,[A,"TTTTTT"])["score"],10000)
        self.assertEqual(score_panel(p,["TTTTTT"])["score"],5000)
    def test_order_independent(self):
        self.assertEqual(score_panel(P,[A,B]),score_panel(P[::-1],[B,A]))
    def test_distinct_truth_required(self):
        with self.assertRaisesRegex(ValueError,"indistinguishable"):
            score_panel((("a",A),("b",reverse_complement(A))),[A])
    def test_historical_csv_fallback_and_native_preference(self):
        with TemporaryDirectory() as t:
            p=Path(t).resolve()
            (p/"unstitched_contigs.csv").write_text("contig\n"+A+"\n")
            self.assertEqual(raw_source(p)[0],[min(A,reverse_complement(A))])
            self.assertEqual(raw_source(p)[1]["unstitched_contigs.csv"]["provenance"],"historical_csv_proxy")
            (p/"unstitched_contigs.fasta").write_text(">a\n"+A+"\n")
            sub=p/"assembly_x";sub.mkdir()
            (sub/"contigs.fasta").write_text(">different header\n"+A+"\n")
            self.assertEqual(raw_source(p)[0],[A])
            (sub/"contigs.fasta").write_text(">b\n"+B+"\n")
            with self.assertRaisesRegex(ValueError,"conflicting"):raw_source(p)
    def test_csv_counts_and_conflicts(self):
        with TemporaryDirectory() as t:
            p=Path(t).resolve()
            f=p/"unstitched_contigs.csv"; f.write_text("contig\n"+A+"\n")
            (p/"podman.log").write_text("micall.core.denovo.denovo(): Assembled 1 contigs")
            self.assertEqual(raw_source(p)[1][f.name]["provenance"],"historical_csv_count_matched")
            (p/"scratch_unstitched_contigs.csv").write_text("contig\n"+reverse_complement(A)+"\n")
            self.assertEqual(len(raw_source(p)[0]),1)
            (p/"scratch_unstitched_contigs.csv").write_text("contig\n"+B+"\n")
            with self.assertRaisesRegex(ValueError,"conflicting"):raw_source(p)
            (p/"scratch_unstitched_contigs.csv").unlink()
            f.write_text("contig\n"+A+"\n"+B+"\n")
            with self.assertRaisesRegex(ValueError,"different number"):raw_source(p)
            f.write_text("contig\n"+A+"\n")
            with self.assertRaisesRegex(ValueError,"digest differs"):raw_source(p,pins={f.name:"0"*64})

    def test_pinned_source_and_empty_fasta(self):
        with TemporaryDirectory() as t:
            p=Path(t).resolve(); f=p/"unstitched_contigs.fasta";f.write_bytes(b"")
            self.assertEqual(raw_source(p)[0],[])
            with self.assertRaisesRegex(ValueError,"digest differs"):
                raw_source(p,pins={f.name:"0"*64})
            truth=p/"truth.fa";truth.write_text(">a\n"+A+"\n>b\n"+B+"\n")
            man={"hidden_truth_file":truth.name,"nominal_fractions":[.9,.1],"sha256":{truth.name:hashlib.sha256(truth.read_bytes()).hexdigest()}}
            with self.assertRaisesRegex(ValueError,"single qualifying"):
                evaluate(p,man,truth)

    def test_tied_path_can_only_be_used_once(self):
        p=(("a","AACCGGTA"),("b","AACCGGTC"))
        result=score_panel(p,["AACCGGT"])
        self.assertEqual(result["score"],4375)
        self.assertEqual(sum(x["contig_sha256"] is not None for x in result["per_truth"].values()),1)

    def test_partial_correct_second_truth(self):
        p=(("a","ACGTACGTAC"),("b","TTTTTTTTTT"))
        self.assertEqual(score_panel(p,["ACGTACGTAC","TTTTTT"])["score"],8000)

    def test_unassigned_noise_not_negative(self):
        self.assertEqual(score_panel(P,[A,B,"CCCCCC"])["score"],10000)
