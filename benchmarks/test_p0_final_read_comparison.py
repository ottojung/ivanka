"""Final-consensus diagnostics never infer values from absent or native data."""
import json
import random
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from benchmarks import read_metrics_oracle as oracle
from benchmarks.expanded import p0_final_read_comparison as compare


class FinalComparisonTests(unittest.TestCase):
    def setUp(self):
        rng=random.Random(41)
        self.seq="".join(rng.choice("ACGT") for _ in range(180))
        self.pairs=[((self.seq[i:i+60],"I"*60),
                     (oracle.rc(self.seq[i+65:i+125]),"I"*60))
                    for i in range(20)]
        self.cfg=oracle.Config()

    def test_identical_and_absent_stage_not_measured(self):
        a=("a"*64,[self.seq])
        with patch.object(compare.oracle,"evaluate",side_effect=AssertionError("not needed")):
            self.assertEqual(compare.compare_stages(a,a,self.pairs)["status"],"identical_bytes")
            self.assertEqual(compare.compare_stages(a,None,self.pairs),{"status":"unavailable"})

    def test_final_pair_metrics_have_correct_direction_and_same_reads(self):
        old=("a"*64,[self.seq[:80]])
        new=("b"*64,[self.seq])
        result=compare.compare_stages(old,new,self.pairs,self.cfg)
        self.assertEqual(result["status"],"measured")
        self.assertEqual(result["incumbent_sha256"],old[0])
        self.assertGreater(result["improvement"]["read_kmer_recall"],0)
        self.assertGreater(result["improvement"]["paired_read_consistency"],0)
        self.assertGreater(result["improvement"]["seeded_mean_pair_nll_upper_bound"],0)
        self.assertEqual(result["improvement"]["seeded_mean_pair_nll_upper_bound"],
            result["incumbent"]["seeded_mean_pair_nll_upper_bound"]-
            result["experiment"]["seeded_mean_pair_nll_upper_bound"])

    def test_recomputation_disagreement_is_refused(self):
        reports=[{"values":{k:0.0 for k in compare.PUBLIC_VALUES}},
                 {"values":{k:1.0 for k in compare.PUBLIC_VALUES}},
                 {"values":{k:2.0 for k in compare.PUBLIC_VALUES}}]
        with patch.object(compare.oracle,"evaluate",side_effect=reports):
            with self.assertRaisesRegex(ValueError,"recomputation differs"):
                compare.compare_stages(("a"*64,[self.seq]),("b"*64,[self.seq]),self.pairs)

    def test_only_exact_final_table_is_accepted(self):
        with TemporaryDirectory() as d:
            root=Path(d)
            p=root/"conseq.csv"
            p.write_text("region,q-cutoff,consensus-percent-cutoff,offset,sequence\n"
                         "seed,15,MAX,0,"+self.seq+"\n")
            (root/"contigs.fasta").write_text(">native\nACGT\n")
            pin=compare.core.sha(p)
            arm={"output_sha256":{"conseq.csv":pin}}
            self.assertEqual(compare.stage(root,arm,"covered"),(pin,[self.seq]))
            self.assertIsNone(compare.stage(root,arm,"uncovered"))
            p.write_text(p.read_text()+"\n")
            with self.assertRaisesRegex(ValueError,"missing or changed"):
                compare.stage(root,arm,"covered")

    def test_pinned_diagnostic_document(self):
        with TemporaryDirectory() as d:
            p=Path(d)/"doc.json"
            p.write_text(json.dumps({"schema":"test"}))
            pin=compare.core.sha(p)
            self.assertEqual(compare.pinned(p,pin),{"schema":"test"})
            p.write_text("{}")
            with self.assertRaisesRegex(ValueError,"digest differs"):
                compare.pinned(p,pin)

    def test_reviewed_retry_must_bind_original_and_fresh_case(self):
        with TemporaryDirectory() as d:
            root=Path(d)
            case="physical-canary-R001"
            old=root/"old"/case/"result"
            new=root/"new"/case/"result"
            for p in (old,new):
                (p/case).mkdir(parents=True)
                (p/case/"case.json").write_text("{}")
                (p/"results.jsonl").write_text("{}\n")
            proof={"alias":"R001","batch":str(old),"case_sha256":compare.core.sha(old/case/"case.json"),
                   "retry_batch":str(new),"retry_ledger_sha256":compare.core.sha(new/"results.jsonl"),
                   "retry_case_sha256":compare.core.sha(new/case/"case.json"),"input_sha256":"a"*64}
            report={"incumbent_image":"b"*64,"incumbent_commit":"c"*40,
                    "identity_failure_recoveries":[proof]}
            def readback(path,*args):
                yield "R001","a"*64,{"status":"success" if path==new else "failed"}
            with patch.object(compare,"batch_rows",side_effect=readback):
                self.assertEqual(compare.source_batch(report,"incumbent","R001",[old])[0],new/case)
                proof["retry_ledger_sha256"]="0"*64
                with self.assertRaisesRegex(ValueError,"retry source differs"):
                    compare.source_batch(report,"incumbent","R001",[old])
                with self.assertRaisesRegex(ValueError,"duplicate"):
                    compare.source_batch(report,"incumbent","R001",[old,old])
