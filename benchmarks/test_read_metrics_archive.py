"""Hermetic archive stage, public proof and immutable join regression tests."""
from copy import deepcopy
import json
from pathlib import Path
import random
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

from benchmarks.read_metrics_oracle import Config, rc
from benchmarks.assembler_bench import read_metrics_core as core
from benchmarks.assembler_bench import read_metrics_archive_publication as pub
from benchmarks.assembler_bench import current_publish
from benchmarks.assembler_bench.read_metrics_publication import KEY as PX_KEY


class ArchivedReadMetricTests(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        rng=random.Random(12)
        self.seq="".join(rng.choice("ACGT") for _ in range(170))
        self.covered=self.root/"conseq.csv"
        self.covered.write_text("region,q-cutoff,consensus-percent-cutoff,offset,sequence\n"
                                "seed,15,MAX,0,"+self.seq+"\n")
        self.uncovered=self.root/"conseq_all.csv"
        self.uncovered.write_text("seed,region,q-cutoff,consensus-percent-cutoff,seed-offset,sequence\n"
                                  "seed,,15,MAX,0,"+self.seq+"\n")
        self.pairs=[((self.seq[i:i+60],"I"*60),(rc(self.seq[i+60:i+120]),"I"*60))
                    for i in range(20)]
        self.reads=[self.root/"r1.fq",self.root/"r2.fq"]
        for m,p in enumerate(self.reads):
            p.write_text("".join(f"@id{i}/{m+1}\n{pair[m][0]}\n+\n{pair[m][1]}\n"
                                 for i,pair in enumerate(self.pairs)))
        self.pin=core.sha(self.covered)
        self.uncovered_pin=core.sha(self.uncovered)
        self.source={"tool":"ivanka","cohort":"real","alias":"R001","image_sha256":"a"*64,
                     "reads":{"R1":core.sha(self.reads[0]),"R2":core.sha(self.reads[1])},
                     "covered_sha256":self.pin,"receipt_file_sha256":"b"*64}
        self.archive={"kind":"physical_checkpoint","original_checkpoint_sha256":"b"*64,
                      "retry":None,"covered_score":100.0,"source_commit":"c"*40}
        self.pins={k:"d"*64 for k in pub.PIN_KEYS}
        self.pins.update(physical_data_manifest=pub.PHYSICAL_MANIFEST,
                         synthetic_data_manifest=pub.COHORT_SHA,
                         synthetic_matrix=core.PINS["phase-synthetic464/results.jsonl"],
                         uncovered_registry=None,extended_registry=None)
        self.report={"schema":core.SCHEMA,"method":core.METHOD,"source":self.source,
                     "archive":self.archive,"global_pins":self.pins,
                     "implementation":core.code_identity(),"config":pub.asdict(Config()),
                     "sampling":{"method":"bottom-k","original_pair_count":20,"sampled_pairs":20},
                     "stages":core.stage_result(self.pairs,Config(),self.covered,self.pin,
                              self.uncovered,self.uncovered_pin,"execution_pinned")}
        self.proof=pub.make_proof(self.report)

    def public(self):
        row={"alias":"R001","score":{"ivanka":100.0},"diagnostics":{"ivanka":{"original":7}},
             "seconds":{"ivanka":1.0},"failures":[]}
        run={"cohort":"real","id":"real","images":{"ivanka":"a"*64},
             "tools":["ivanka"],"expected_sample_count":1,
             "source_manifest_sha256":self.pins["physical_run_manifest"],
             "micall_fork_provenance":{"images":{"ivanka":{"image_sha256":"a"*64,
                                                        "source_commit":"c"*40}}},
             "samples":[row]}
        combined=deepcopy(run)
        combined.update(cohort="combined",id="combined")
        combined["samples"][0]["alias"]="R-R001"
        return {"runs":[run,combined]}

    def registry(self):
        registry=object.__new__(pub.Registry)
        registry.entries={"real:R001:ivanka":self.proof}
        return registry

    def test_measured_and_absent_stages(self):
        v=pub.values(self.proof)
        self.assertEqual(v["covered_read_kmer_recall"],1)
        self.assertEqual(v["covered_paired_read_consistency"],1)
        self.assertNotIn("native_read_kmer_recall",v)
        self.assertEqual(v["covered_read_kmer_recall"],v["uncovered_read_kmer_recall"])
        missing=deepcopy(self.report)
        missing["stages"]=core.stage_result(self.pairs,Config(),self.covered,self.pin)
        self.assertNotIn("uncovered_read_kmer_recall",pub.values(pub.make_proof(missing)))

    def test_exact_pinned_copy_and_tampering(self):
        (self.root/"scratch").mkdir()
        other=self.root/"scratch"/"conseq.csv"
        other.write_bytes(self.covered.read_bytes()+b"\n")
        self.assertEqual(core.select_pinned_table(self.root,"conseq.csv",self.pin),self.covered)
        self.assertEqual(core.select_pinned_table(self.root,"conseq.csv",core.sha(other)),other)
        self.covered.write_text(self.covered.read_text().replace("MAX","FIRST"))
        with self.assertRaises(ValueError):
            core.read_stage(self.covered,self.pin,uncovered=False)

    def test_symlinked_source_refused(self):
        p=self.root/"foreign.csv"
        p.symlink_to(self.covered)
        with self.assertRaises(ValueError):
            core.contained_file(self.root,"foreign.csv")
        with self.assertRaises(ValueError):
            core.contained_file(self.root,"../foreign.csv")

    def test_counts_and_provenance_tamper_rejected(self):
        for mutation in (
            lambda p:p["stages"]["covered"]["counts"].update(shared_kmers=99999),
            lambda p:p["stages"]["covered"]["values"].update(read_kmer_recall=.5),
            lambda p:p["stages"]["uncovered"].update(provenance="retained_sibling_snapshot"),
            lambda p:p["archive"].update(original_checkpoint_sha256="f"*64),
            lambda p:p["sampling"].update(sampled_pairs=19),
            lambda p:p["config"].update(k=5),
            lambda p:p["implementation"].update({"benchmarks.read_metrics_oracle":"0"*64}),
            lambda p:p["stages"]["covered"]["values"].update(seeded_mean_pair_nll_upper_bound=None),
            lambda p:p["stages"]["covered"]["values"].update(read_supported_continuity_nt=None),

        ):
            p=deepcopy(self.proof)
            mutation(p)
            with self.assertRaises(ValueError):
                pub.values(p)

    def test_join_preserves_scores_and_is_idempotent(self):
        doc=self.public()
        registry=self.registry()
        self.assertEqual(registry.apply(doc),1)
        for run in doc["runs"]:
            row=run["samples"][0]
            self.assertEqual(row["score"]["ivanka"],100)
            self.assertEqual(row["diagnostics"]["ivanka"]["original"],7)
            self.assertEqual(row["diagnostics"]["ivanka"]["covered_paired_read_consistency"],1)
        before=deepcopy(doc)
        self.assertEqual(registry.apply(doc),1)
        self.assertEqual(doc,before)
        pub.validate_report(doc)
        doc["runs"][1]["samples"][0][pub.KEY]["ivanka"]["archive"]["covered_score"]=90
        with self.assertRaises(ValueError):
            pub.validate_report(doc)

    def test_mismatched_row_is_not_partially_mutated(self):
        doc=self.public()
        doc["runs"][1]["samples"][0]["score"]["ivanka"]=99
        old=deepcopy(doc)
        with self.assertRaises(ValueError):
            self.registry().apply(doc)
        self.assertEqual(doc,old)

    def test_incomplete_combined_projection_does_not_mutate(self):
        doc=self.public()
        doc["runs"][1]["samples"]=[]
        before=deepcopy(doc)
        with self.assertRaises(ValueError):
            self.registry().apply(doc)
        self.assertEqual(doc,before)

    def test_px_proof_without_attested_case_refused(self):
        from benchmarks.assembler_bench.public_validation import check_joined_measurements
        doc=self.public()
        run=doc["runs"][0]
        run["samples"][0]["measurement_evidence"]={"ivanka":{PX_KEY:{}}}
        with self.assertRaisesRegex(ValueError,"attested case"):
            check_joined_measurements(run,{"assemblers":[]})

    def test_unbound_and_duplicate_proofs_refused(self):
        doc=self.public()
        doc["runs"][0]["samples"][0]["diagnostics"]["ivanka"]["covered_read_kmer_recall"]=1
        with self.assertRaises(ValueError):
            pub.validate_report(doc)
        doc["runs"][0]["samples"][0]["measurement_evidence"]={"ivanka":{PX_KEY:{}}}
        with self.assertRaises(ValueError):
            pub.validate_report(doc)
        doc=self.public()
        self.registry().apply(doc)
        del doc["runs"][1]["samples"][0][pub.KEY]
        with self.assertRaises(ValueError):
            pub.validate_report(doc)

    def test_build_recomputes_and_registry_rebinds(self):
        source=Mock()
        source.collect.return_value=self.report
        result=pub.build(source,[self.report])
        self.assertEqual(result["entries"]["real:R001:ivanka"],self.proof)
        bad=deepcopy(self.report)
        bad["stages"]["covered"]["report"]["values"]["read_kmer_recall"]=0
        with self.assertRaises(ValueError):
            pub.build(source,[bad])
        path=self.root/"registry.json"
        path.write_text(json.dumps(result))
        source.sources.return_value=(self.source,self.archive,self.reads,self.covered,
                        self.uncovered,self.uncovered_pin,"execution_pinned")
        source.global_pins=self.pins
        source._global_pins.return_value=self.pins
        r=pub.Registry(path,core.sha(path),source)
        self.assertEqual(r.apply(self.public()),1)
        with self.reads[0].open("a") as stream:
            stream.write("\n")
        with self.assertRaises(ValueError):
            pub.Registry(path,core.sha(path),source)

    def test_monotone_rejects_metric_disappearance(self):
        old=self.public()
        self.registry().apply(old)
        new=self.public()
        with self.assertRaisesRegex(ValueError,"read metric"):
            current_publish.monotone(old,new)
        self.registry().apply(new)
        current_publish.monotone(old,new)

    def test_empty_pinned_stage_not_missing(self):
        self.uncovered.write_text("seed,region,q-cutoff,consensus-percent-cutoff,seed-offset,sequence\n")
        stages=core.stage_result(self.pairs,Config(),self.covered,self.pin,
                                self.uncovered,core.sha(self.uncovered),"execution_pinned")
        self.assertEqual(stages["uncovered"]["status"],"measured")
        self.assertEqual(stages["uncovered"]["report"]["values"]["read_kmer_recall"],0)


if __name__=="__main__":
    unittest.main()
