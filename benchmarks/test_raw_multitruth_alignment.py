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
    def test_native_copies_may_differ_in_orientation_and_order(self):
        with TemporaryDirectory() as t:
            p=Path(t).resolve()
            f=p/"unstitched_contigs.fasta"
            f.write_text(">a\n"+A+"\n>b\n"+B+"\n>duplicate\n"+A+"\n")
            sub=p/"scratch";sub.mkdir()
            g=sub/f.name
            g.write_text(">c\n"+reverse_complement(B)+"\n>d\n"+A+"\n>e\n"+reverse_complement(A)+"\n")
            seq, proof = raw_source(p)
            self.assertEqual(seq, sorted([A,B,A]))
            self.assertEqual(set(proof), {f.name, "scratch/"+f.name})
            self.assertEqual(proof[f.name]["sha256"], hashlib.sha256(f.read_bytes()).hexdigest())
            self.assertEqual(proof["scratch/"+f.name]["sha256"], hashlib.sha256(g.read_bytes()).hexdigest())
            self.assertEqual(score_panel(P,seq),score_panel(P,[A,B,A]))
            # Orientation equality is not permission to replace a pinned file.
            with self.assertRaisesRegex(ValueError,"digest differs"):
                raw_source(p,pins={f.name:hashlib.sha256(f.read_bytes()).hexdigest()})
            # Same distinct set, different multiplicity remains a conflict.
            g.write_text(">a\n"+A+"\n>b\n"+B+"\n")
            with self.assertRaisesRegex(ValueError,"conflicting"):
                raw_source(p)
            # Same count and lengths, different sequence remains a conflict.
            g.write_text(">a\n"+A+"\n>b\n"+B+"\n>mut\n"+A[:-1]+"T\n")
            with self.assertRaisesRegex(ValueError,"conflicting"):
                raw_source(p)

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

    def test_native_csv_prefix_requires_audited_image_and_count(self):
        from benchmarks.raw_csv_contract import IMAGE_SOURCE,contract
        from benchmarks.raw_multitruth_alignment import validate_result
        image=next(iter(IMAGE_SOURCE))
        with TemporaryDirectory() as t:
            p=Path(t).resolve()
            f=p/"unstitched_contigs.csv"
            f.write_text("ref,match,group_ref,contig\nunknown,0,,"+A+"\nunknown,0,,"+B+"\n")
            log=p/"podman.log"
            log.write_text("micall.core.denovo.denovo(): Assembled 1 contigs")
            with self.assertRaisesRegex(ValueError,"different number"):
                raw_source(p,prefix_image="0"*64)
            seq,ev=raw_source(p,prefix_image=image)
            self.assertEqual(seq,[min(A,reverse_complement(A))])
            e=ev[f.name]
            self.assertEqual(e["provenance"],"historical_csv_native_prefix")
            self.assertEqual(e["csv_row_count"],2)
            self.assertEqual(e["original_contig_count"],1)
            self.assertEqual(e["prefix_contract"],contract(image))
            self.assertEqual(e["count_logs"][log.name],hashlib.sha256(log.read_bytes()).hexdigest())
            truth=p/"truth.fa";truth.write_text(">a\n"+A+"\n>b\n"+B+"\n")
            m={"family":"equal_strains","nominal_fractions":[.5,.5],
               "hidden_truth_file":truth.name,"sha256":{truth.name:hashlib.sha256(truth.read_bytes()).hexdigest()}}
            proof=evaluate(p,m,truth,prefix_image=image)
            self.assertEqual(proof["score"],5000)
            validate_result(proof)
            proof["raw_sources"][f.name]["prefix_contract"]["image_sha256"]="0"*64
            with self.assertRaisesRegex(ValueError,"historical CSV evidence"):
                validate_result(proof)
            with self.assertRaisesRegex(ValueError,"count log digest differs"):
                raw_source(p,prefix_image=image,pins={log.name:"0"*64})
            log.write_text("micall.core.denovo.denovo(): Assembled 3 contigs")
            with self.assertRaisesRegex(ValueError,"different number"):
                raw_source(p,prefix_image=image)
            f.write_text("sample,ref,match,group_ref,contig\nS,unknown,0,,"+A+"\nS,unknown,0,,"+B+"\n")
            log.write_text("micall.core.denovo.denovo(): Assembled 1 contigs")
            self.assertEqual(raw_source(p,prefix_image=image)[0],[min(A,reverse_complement(A))])
            f.write_text("sample,ref,match,group_ref,contig\nS,unknown,0,,"+A+"\nT,unknown,0,,"+B+"\n")
            with self.assertRaisesRegex(ValueError,"multiple or unnamed"):
                raw_source(p,prefix_image=image)
            f.write_text("sample,ref,match,group_ref,contig\nS,unknown,0,,"+A+"\nS,unknown,0,,"+B+"\n")
            log.write_text("micall.core.denovo.denovo(): Assembled 0 contigs")
            self.assertEqual(raw_source(p,prefix_image=image)[0],[])
            self.assertEqual(evaluate(p,m,truth,prefix_image=image)["score"],0)

    def test_singletruth_diagnostic_does_not_replace_default(self):
        from benchmarks.raw_multitruth_alignment import validate_result,SINGLE_REVISION
        with TemporaryDirectory() as t:
            p=Path(t).resolve();truth=p/"truth.fa";truth.write_text(">a\n"+A+"\n>b\n"+B+"\n")
            (p/"unstitched_contigs.fasta").write_text(">b\n"+B+"\n>a\n"+A+"\n")
            m={"family":"minority_5pct","nominal_fractions":[.95,.05],
               "hidden_truth_file":truth.name,"sha256":{truth.name:hashlib.sha256(truth.read_bytes()).hexdigest()}}
            with self.assertRaisesRegex(ValueError,"single qualifying"):
                evaluate(p,m,truth)
            proof=evaluate(p,m,truth,diagnostic=True)
            self.assertEqual(proof["revision"],SINGLE_REVISION)
            self.assertEqual(proof["score"],10000)
            self.assertEqual(len(proof["per_truth"]),1)
            validate_result(proof)
            proof["score"]=9999
            with self.assertRaisesRegex(ValueError,"combined score"):
                validate_result(proof)

    def test_physical_raw_diagnostic_bounded_and_empty(self):
        from unittest.mock import patch
        from benchmarks.assembler_bench.current_inputs import PANEL
        from benchmarks.raw_multitruth_alignment import evaluate_physical,validate_result,PHYSICAL_REVISION
        with TemporaryDirectory() as t, patch("benchmarks.reference_panel.panel_sha256",return_value=PANEL):
            p=Path(t).resolve();f=p/"unstitched_contigs.fasta"
            f.write_text(">a\n"+A+"\n>r\n"+reverse_complement(A)+"\n")
            proof=evaluate_physical(p,(("ref",A),))
            self.assertEqual(proof["revision"],PHYSICAL_REVISION)
            self.assertEqual(proof["score"],len(A))
            self.assertEqual(proof["unique_contigs"],1)
            validate_result(proof)
            proof["score"]=len(A)+1
            with self.assertRaisesRegex(ValueError,"physical raw score"):
                validate_result(proof)
            f.write_bytes(b"")
            proof=evaluate_physical(p,(("ref",A),))
            self.assertEqual(proof["score"],0)
            self.assertIsNone(proof["best_contig_sha256"])
            validate_result(proof)
