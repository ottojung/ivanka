"""Receipt-bound read metric collection and fail-closed provenance tests."""
import hashlib
import json
from pathlib import Path
import random
from tempfile import TemporaryDirectory
import unittest

from benchmarks.read_metrics_oracle import Config, rc
from benchmarks.assembler_bench import px_cohort_scheduler as sched
from benchmarks.assembler_bench import read_metrics_sidecar as sidecar
from benchmarks.assembler_bench import read_metrics_publication as pub


class ReadMetricSidecarTest(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / "px"
        self.folder = self.root / "outputs" / "test-PX-H001"
        self.folder.mkdir(parents=True)
        rng = random.Random(81)
        self.genome = "".join(rng.choice("ACGT") for _ in range(60))
        self.reads = [Path(self.tmp.name)/("mate%d.fq" % i) for i in (1,2)]
        for mate, path in enumerate(self.reads, 1):
            seqs = [self.genome[i:i+10] if mate == 1
                    else rc(self.genome[i+6:i+16]) for i in range(45)]
            path.write_text("".join(
                f"@id{i}/{mate}\n{s}\n+\nIIIIIIIIII\n" for i,s in enumerate(seqs)))
        self.covered = self.folder / "conseq.csv"
        self.covered.write_text("region,q-cutoff,consensus-percent-cutoff,offset,sequence\n"
                                "seed,15,MAX,0," + self.genome + "\n")
        self.uncovered = self.folder / "conseq_all.csv"
        self.uncovered.write_text("seed,region,q-cutoff,consensus-percent-cutoff,seed-offset,sequence\n"
                                  "seed,,15,MAX,0," + self.genome + "\n")
        self.arm = {"tool_id":"test", "cohort":"synthetic", "alias":"PX-H001",
                    "source_commit":"a"*40, "adapter_commit":"b"*40,
                    "image_sha256":"c"*64,
                    "input_sha256":{"R1":sidecar.sha(self.reads[0]),
                                    "R2":sidecar.sha(self.reads[1])}}
        self.identifier = sched.receipt_id(self.arm)
        sched.record_outcome(self.root,self.arm,self.covered,"success",
                             seconds=1,runner_receipt_sha256="d"*64)
        self.cfg = Config(k=7,min_pairs=1,insert_min=16,insert_max=16,max_pairs=50)

    def seal(self, native=True):
        seal = {"schema":"ivanka.retention.terminal.v1", "sealed":True,
                "source_hashes":{"receipt":sidecar.sha(sched.receipt_path(self.root,self.arm))},
                "metrics":{"outputs":{"conseq.csv":{"sha256":sidecar.sha(self.covered)},
                                      "conseq_all.csv":{"sha256":sidecar.sha(self.uncovered)}}}}
        if native:
            p = self.folder/"assembly_0"/"contigs.fasta"
            p.parent.mkdir(exist_ok=True)
            p.write_text(">candidate\n" + self.genome + "\n")
            seal["native_outputs"] = {"assembly_0/contigs.fasta":sidecar.sha(p)}
        path = self.folder/"terminal_evidence.json"
        raw = json.dumps(seal).encode()
        path.write_bytes(raw)
        (self.folder/"terminal_evidence.json.sha256").write_text(
            hashlib.sha256(raw).hexdigest()+"\n")

    def collect(self):
        return sidecar.collect(self.root,self.identifier,*self.reads,self.cfg)

    def test_unsealed_stages_stay_unavailable(self):
        report = self.collect()
        values = sidecar.public_values(report)
        self.assertEqual(values["covered_read_kmer_recall"],1)
        self.assertIsNone(values["uncovered_read_kmer_recall"])
        self.assertNotIn("native_read_kmer_recall",values)
        self.assertEqual(report["sampling"]["sampled_pairs"],45)
        self.assertNotIn(str(self.tmp.name),json.dumps(report))
        self.assertNotIn(self.genome,json.dumps(report))

    def test_verified_stages_and_independent_recomputation(self):
        self.seal()
        report = self.collect()
        for stage in sidecar.STAGES:
            self.assertEqual(report["stages"][stage]["status"],"measured")
            self.assertEqual(report["stages"][stage]["report"]["values"]["read_kmer_recall"],1)
        self.assertEqual(sidecar.verify(report,self.root,self.identifier,*self.reads,self.cfg),
                         sidecar.public_values(report))
        report["stages"]["covered"]["report"]["values"]["read_kmer_recall"] = .1
        with self.assertRaises(ValueError):
            sidecar.verify(report,self.root,self.identifier,*self.reads,self.cfg)

    def test_publication_identity_idempotence_and_tamper(self):
        self.seal()
        report = sidecar.collect(self.root,self.identifier,*self.reads)
        case = {"cohort":"synthetic","canonical_alias":"H001","outcome":"success",
                "image_sha256":self.arm["image_sha256"],
                "input_sha256":self.arm["input_sha256"],
                "output_sha256":sidecar.sha(self.covered),
                "source_commit":self.arm["source_commit"],
                "adapter_commit":self.arm["adapter_commit"],
                "score":18.0,"diagnostics":{"original":5}}
        self.assertTrue(pub.attach(case,"test",report,self.root,self.identifier,*self.reads))
        self.assertEqual(case["score"],18.0)
        self.assertEqual(case["diagnostics"]["original"],5)
        self.assertEqual(case["diagnostics"]["covered_paired_read_consistency"],0)
        pub.validate(case,"test")
        from copy import deepcopy
        from benchmarks.assembler_bench.read_metrics_policy import SCIENCE
        for key in SCIENCE:
            wrong=deepcopy(case)
            wrong[pub.KEY]["implementation"][key]="0"*64
            with self.assertRaisesRegex(ValueError,"scientific implementation"):
                pub.validate(wrong,"test")
        for key in ("pairs","shared_kmers","tolerant_compatible_pairs"):
            wrong=deepcopy(case)
            wrong[pub.KEY]["stages"]["covered"]["counts"][key]=9999
            with self.assertRaises(ValueError):
                pub.validate(wrong,"test")
        wrong=deepcopy(case)
        wrong[pub.KEY]["stages"]["covered"]["values"]["seeded_mean_pair_nll_upper_bound"]=None
        wrong["diagnostics"].pop("covered_seeded_mean_pair_nll_upper_bound",None)
        with self.assertRaisesRegex(ValueError,"missingness"):
            pub.validate(wrong,"test")
        self.assertFalse(pub.attach(case,"test",report,self.root,self.identifier,*self.reads))
        with self.assertRaises(ValueError):
            pub.validate(case,"other")
        case["diagnostics"]["covered_paired_read_consistency"] = 0.9
        with self.assertRaises(ValueError):
            pub.validate(case,"test")

    def test_publication_rejects_unbound_and_nonstandard_policy(self):
        with self.assertRaises(ValueError):
            pub.validate({"diagnostics":{"native_read_kmer_recall":1}},"test")
        report = self.collect()
        with self.assertRaises(ValueError):
            pub.attach({},"test",report,self.root,self.identifier,*self.reads)

    def test_changed_artifact_rejected(self):
        self.seal()
        self.covered.write_text(self.covered.read_text().replace("MAX","FIRST"))
        with self.assertRaises(ValueError):
            self.collect()

    def test_changed_original_read_rejected(self):
        with self.reads[0].open("a") as stream:
            stream.write("\n")
        with self.assertRaises(ValueError):
            self.collect()

    def test_native_fasta_never_evaluated(self):
        self.seal()
        before = self.collect()
        (self.folder/"assembly_0"/"contigs.fasta").write_text(">x\nACGT\n")
        self.assertEqual(before,self.collect())
        self.assertEqual(set(before["stages"]),{"covered","uncovered"})

    def test_verified_empty_uncovered_not_missing(self):
        self.uncovered.write_text(
            "seed,region,q-cutoff,consensus-percent-cutoff,seed-offset,sequence\n")
        self.seal(native=False)
        report = self.collect()
        self.assertEqual(report["stages"]["uncovered"]["status"],"measured")
        self.assertEqual(sidecar.public_values(report)["uncovered_read_kmer_recall"],0)

    def test_sibling_provenance_and_cached_attachment(self):
        from benchmarks.assembler_bench import uncovered_extended as extended
        from copy import deepcopy
        # No execution seal. A verified retained-sibling registry binds the
        # exact same receipt and both final consensus tables instead.
        self.assertFalse((self.folder/"terminal_evidence.json").exists())
        report=self.collect()
        source=report["source"]
        entry={"source":source,"archive_provenance":"retained_sibling_snapshot",
               "rescore":{"covered":{"output_sha256":source["covered_sha256"]},
                          "uncovered":{"output_sha256":sidecar.sha(self.uncovered)}}}
        registry=Path(self.tmp.name)/"sibling.json"
        registry.write_text(json.dumps({"schema":extended.SCHEMA,"method":extended.METHOD,
            "low_coverage_method":extended.LOW_COVERAGE_METHOD,
            "entries":{extended.token("synthetic","H001","test"):entry}}))
        sibling=sidecar.SiblingRegistry(registry,sidecar.sha(registry))
        report=sidecar.collect(self.root,self.identifier,*self.reads,sibling=sibling)
        proof=pub.make_proof(report)
        self.assertEqual(proof["stages"]["uncovered"]["provenance"],"retained_sibling_snapshot")
        self.assertIsNone(proof["terminal_seal_sha256"])
        self.assertEqual(proof["sibling_registry_sha256"],sidecar.sha(registry))
        case={"cohort":"synthetic","canonical_alias":"H001","outcome":"success",
              "image_sha256":self.arm["image_sha256"],"input_sha256":self.arm["input_sha256"],
              "output_sha256":sidecar.sha(self.covered),"source_commit":self.arm["source_commit"],
              "adapter_commit":self.arm["adapter_commit"]}
        receipt=sched.verify_receipt(self.root,self.arm)
        self.assertTrue(pub.attach_cached(case,"test",proof,self.root,self.identifier,receipt,sibling))
        self.assertFalse(pub.attach_cached(case,"test",proof,self.root,self.identifier,receipt,sibling))
        self.assertFalse(any(k.startswith("native_") for k in case["diagnostics"]))
        wrong=deepcopy(proof)
        wrong["source"]["covered_sha256"]="0"*64
        with self.assertRaises(ValueError):
            pub.attach_cached(case,"test",wrong,self.root,self.identifier,receipt,sibling)
        self.uncovered.write_text(self.uncovered.read_text()+"\n")
        with self.assertRaises(ValueError):
            pub.attach_cached(case,"test",proof,self.root,self.identifier,receipt,sibling)


if __name__ == "__main__":
    unittest.main()
