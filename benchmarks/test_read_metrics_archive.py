"""Hermetic archive stage, public proof and immutable join regression tests."""
from copy import deepcopy
import json
from pathlib import Path
import random
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from benchmarks.read_metrics_oracle import Config, rc
from benchmarks.assembler_bench import read_metrics_core as core
from benchmarks.assembler_bench import read_metrics_archive_publication as pub
from benchmarks.assembler_bench import current_publish
from benchmarks.assembler_bench.read_metrics_publication import KEY as PX_KEY


class ArchivedReadMetricTests(unittest.TestCase):
    _base=None

    @classmethod
    def _base_fixture(cls):
        if cls._base is None:
            rng=random.Random(12)
            seq="".join(rng.choice("ACGT") for _ in range(170))
            pairs=[((seq[i:i+60],"I"*60),(rc(seq[i+60:i+120]),"I"*60))
                        for i in range(20)]
            with TemporaryDirectory() as d:
                root=Path(d)
                covered=root/"conseq.csv"
                covered.write_text("region,q-cutoff,consensus-percent-cutoff,offset,sequence\n"
                                        "seed,15,MAX,0,"+seq+"\n")
                uncovered=root/"conseq_all.csv"
                uncovered.write_text("seed,region,q-cutoff,consensus-percent-cutoff,seed-offset,sequence\n"
                                          "seed,,15,MAX,0,"+seq+"\n")
                reads=[root/"r1.fq",root/"r2.fq"]
                for m,p in enumerate(reads):
                    p.write_text("".join(f"@id{i}/{m+1}\n{pair[m][0]}\n+\n{pair[m][1]}\n"
                                         for i,pair in enumerate(pairs)))
                pin=core.sha(covered)
                uncovered_pin=core.sha(uncovered)
                source={"tool":"ivanka","cohort":"real","alias":"R001","image_sha256":"a"*64,
                             "reads":{"R1":core.sha(reads[0]),"R2":core.sha(reads[1])},
                             "covered_sha256":pin,"receipt_file_sha256":"b"*64}
                archive={"kind":"physical_checkpoint","original_checkpoint_sha256":"b"*64,
                              "retry":None,"covered_score":100.0,"source_commit":"c"*40}
                pins={k:"d"*64 for k in pub.PIN_KEYS}
                pins.update(physical_data_manifest=pub.PHYSICAL_MANIFEST,
                                 synthetic_data_manifest=pub.COHORT_SHA,
                                 synthetic_matrix=core.PINS["phase-synthetic464/results.jsonl"],
                                 uncovered_registry=None,extended_registry=None)
                report={"schema":core.SCHEMA,"method":core.METHOD,"source":source,
                             "archive":archive,"global_pins":pins,
                             "implementation":core.code_identity(),"config":pub.asdict(Config()),
                             "sampling":{"method":"bottom-k","original_pair_count":20,"sampled_pairs":20},
                             "stages":core.stage_result(pairs,Config(),covered,pin,
                                      uncovered,uncovered_pin,"execution_pinned")}
                proof=pub.make_proof(report)
                cls._base={"seq":seq,"pairs":pairs,"pin":pin,"uncovered_pin":uncovered_pin,
                           "source":source,"archive":archive,"pins":pins,
                           "report":report,"proof":proof}
        return cls._base

    def setUp(self):
        base=type(self)._base_fixture()
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.seq=base["seq"]
        self.pairs=[((a,b),(c,d)) for (a,b),(c,d) in
                    [((p[0][0],p[0][1]),(p[1][0],p[1][1])) for p in base["pairs"]]]
        self.covered=self.root/"conseq.csv"
        self.covered.write_text("region,q-cutoff,consensus-percent-cutoff,offset,sequence\n"
                                "seed,15,MAX,0,"+self.seq+"\n")
        self.uncovered=self.root/"conseq_all.csv"
        self.uncovered.write_text("seed,region,q-cutoff,consensus-percent-cutoff,seed-offset,sequence\n"
                                  "seed,,15,MAX,0,"+self.seq+"\n")
        self.reads=[self.root/"r1.fq",self.root/"r2.fq"]
        for m,p in enumerate(self.reads):
            p.write_text("".join(f"@id{i}/{m+1}\n{pair[m][0]}\n+\n{pair[m][1]}\n"
                                 for i,pair in enumerate(self.pairs)))
        self.pin=base["pin"]
        self.uncovered_pin=base["uncovered_pin"]
        self.assertEqual(core.sha(self.covered),self.pin)
        self.assertEqual(core.sha(self.uncovered),self.uncovered_pin)
        self.source=deepcopy(base["source"])
        self.archive=deepcopy(base["archive"])
        self.pins=deepcopy(base["pins"])
        self.report=deepcopy(base["report"])
        self.proof=deepcopy(base["proof"])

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

    def test_carried_r001_row_binds_its_historical_receipt_digest(self):
        proof=deepcopy(self.proof)
        proof["source"]["tool"]=pub.REMAP
        proof["archive"]["receipt_sha256"]="e"*64
        src=proof["source"]
        evidence={"historical_original_receipt_sha256":"e"*64,
                  "original_receipt_sha256":src["receipt_file_sha256"],
                  "read_sha256":src["reads"],"output_sha256":src["covered_sha256"],
                  "image_sha256":src["image_sha256"]}
        row={"alias":"R001","score":{pub.REMAP:100.0},"failures":[],
             "diagnostics":{pub.REMAP:{"covered_alignment_score":100.0}},
             "measurement_evidence":{pub.REMAP:evidence}}
        run={"cohort":"real","images":{pub.REMAP:src["image_sha256"]}}
        with patch.object(pub,"values",return_value={}):
            self.assertEqual(pub.validate_row(run,row,pub.REMAP,proof),{})
            evidence["historical_original_receipt_sha256"]="f"*64
            with self.assertRaisesRegex(ValueError,"archive remap proof differs"):
                pub.validate_row(run,row,pub.REMAP,proof)

    def test_remap_uncovered_completion_preserves_exact_prior(self):
        from benchmarks.assembler_bench.read_metrics_cache import Cache
        report=deepcopy(self.report)
        report["source"].update(tool=pub.REMAP,image_sha256=pub.REMAP_IMAGE)
        report["archive"]={"kind":"remap_receipt","covered_score":100.,
                           "source_commit":pub.REMAP_COMMIT,"receipt_sha256":"1"*64,
                           "plan_sha256":"2"*64,"original_input_manifest_sha256":"3"*64}
        partial=deepcopy(report)
        partial["stages"]=core.stage_result(self.pairs,Config(),self.covered,self.pin)
        old=pub.make_proof(partial)
        report["global_pins"]["extended_registry"]="f"*64
        report["archive"]["uncovered_registry_sha256"]="f"*64
        report["stages"]["uncovered"]["provenance"]="retained_sibling_snapshot"
        new=pub.make_proof(report)
        self.assertTrue(pub.is_uncovered_completion(old,new))
        self.assertFalse(pub.is_uncovered_completion(new,old))
        wrong=deepcopy(new)
        wrong["source"]["receipt_file_sha256"]="0"*64
        self.assertFalse(pub.is_uncovered_completion(old,wrong))
        wrong=deepcopy(new)
        wrong["archive"]["covered_score"]=99.
        self.assertFalse(pub.is_uncovered_completion(old,wrong))
        wrong=deepcopy(new)
        wrong["global_pins"]["synthetic_run_manifest"]="e"*64
        self.assertFalse(pub.is_uncovered_completion(old,wrong))
        wrong=deepcopy(new)
        wrong["stages"]["covered"]["values"]["seeded_mean_pair_nll_upper_bound"]+=1
        self.assertFalse(pub.is_uncovered_completion(old,wrong))
        cache=Cache(self.root/"cache")
        self.assertTrue(cache.put("archive",old))
        token=pub.identity(old["source"])
        initial=cache.path("archive",token).read_bytes()
        self.assertTrue(cache.needs_measurement({"kind":"archive","token":token,"tool":pub.REMAP}))
        self.assertTrue(cache.put("archive",new))
        self.assertEqual(cache.get("archive",token),new)
        self.assertEqual(cache.path("archive",token).read_bytes(),initial)
        self.assertFalse(cache.needs_measurement({"kind":"archive","token":token,"tool":pub.REMAP}))
        self.assertFalse(cache.put("archive",new))
        with self.assertRaises(ValueError):
            cache.put("archive",old)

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

    def test_implementation_key_roster_reused_without_caching_hashes(self):
        pub.implementation_keys.cache_clear()
        self.addCleanup(pub.implementation_keys.cache_clear)
        expected=core.code_identity()
        with patch.object(core,"code_identity",wraps=core.code_identity) as identify:
            self.assertEqual(pub.implementation_keys(),set(expected))
            first=pub.values(self.proof)
            self.assertEqual(pub.values(deepcopy(self.proof)),first)
            for change in (
                lambda p:p["implementation"].pop("core_archive"),
                lambda p:p["implementation"].update(extra="a"*64),
                lambda p:p["implementation"].update(core_archive="bad"),
                lambda p:p["implementation"].update(
                    {"benchmarks.read_metrics_oracle":"0"*64}),
            ):
                bad=deepcopy(self.proof)
                change(bad)
                with self.assertRaises(ValueError):
                    pub.values(bad)
            self.assertEqual(identify.call_count,1)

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
        source.collect_many.return_value={"ivanka":self.report}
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

    def test_exact_likelihood_is_monotone_and_additive(self):
        from benchmarks.assembler_bench import exact_likelihood as exact
        from benchmarks import read_metrics_exact_factorized as evaluator
        old=self.public()
        self.registry().apply(old)
        result=evaluator.evaluate([self.seq],self.pairs,Config(),cell_budget=exact.CELL_BUDGET,
                                  compare_seeded=False)
        proof=exact.make_proof(self.proof,"covered",result)
        store=exact.Cache(self.root/"exact-cache")
        store.put(self.proof,"covered",proof)
        new=deepcopy(old)
        exact.apply(new,store)
        current_publish.monotone(old,new)
        current_publish.monotone(new,deepcopy(new))
        with self.assertRaisesRegex(ValueError,"exact likelihood"):
            current_publish.monotone(new,old)
        tampered=deepcopy(new)
        row=tampered["runs"][0]["samples"][0]
        row["diagnostics"]["ivanka"]["covered_exact_mean_pair_nll"]+=1
        with self.assertRaisesRegex(ValueError,"exact likelihood"):
            current_publish.monotone(new,tampered)

    def test_paired_v3_is_monotone_and_additive(self):
        from benchmarks.assembler_bench import paired_consistency as paired_v3
        from benchmarks import read_metrics_paired_consistency_v3 as evaluator_v3
        old=self.public()
        self.registry().apply(old)
        result=evaluator_v3.evaluate([self.seq],self.pairs,Config())
        proof=paired_v3.make_v3_proof(self.proof,"covered",result)
        store=paired_v3.Cache(self.root/"paired-v3-cache",revision="v3")
        store.put(self.proof,"covered",proof)
        new=deepcopy(old)
        paired_v3.apply(new,store)
        current_publish.monotone(old,new)
        current_publish.monotone(new,deepcopy(new))
        with self.assertRaisesRegex(ValueError,"paired consistency v3"):
            current_publish.monotone(new,old)
        tampered=deepcopy(new)
        row=tampered["runs"][0]["samples"][0]
        row.pop(paired_v3.V3_KEY)
        with self.assertRaisesRegex(ValueError,"paired consistency v3"):
            current_publish.monotone(new,tampered)
        tampered=deepcopy(new)
        row=tampered["runs"][0]["samples"][0]
        row[paired_v3.V3_KEY]["ivanka"]["covered"]["counts"]["pairs"]=999
        with self.assertRaisesRegex(ValueError,"paired consistency v3"):
            current_publish.monotone(new,tampered)

    def test_fitted_likelihood_is_monotone_and_additive(self):
        from benchmarks.assembler_bench import abundance_likelihood as mle
        old=self.public()
        self.registry().apply(old)
        p=mle.evaluate(self.proof,"covered",[self.seq],self.pairs)
        store=mle.Cache(self.root/"fitted-cache")
        store.put(self.proof,"covered",p)
        new=deepcopy(old)
        mle.apply(new,store)
        current_publish.monotone(old,new)
        current_publish.monotone(new,deepcopy(new))
        with self.assertRaisesRegex(ValueError,"abundance likelihood"):
            current_publish.monotone(new,old)
        for key in ("covered_"+mle.FIT,"covered_"+mle.HELD):
            bad=deepcopy(new)
            bad["runs"][0]["samples"][0]["diagnostics"]["ivanka"][key]+=1
            with self.assertRaisesRegex(ValueError,"abundance likelihood"):
                current_publish.monotone(new,bad)

    def test_fitted_crossfit_completion_is_monotone_and_additive(self):
        from benchmarks.assembler_bench import abundance_likelihood as mle
        old=self.public()
        self.registry().apply(old)
        fresh=mle.evaluate(self.proof,"covered",[self.seq],self.pairs)
        prior={**fresh,"implementation":mle.PRE_CANCELLATION_SCIENCE,
               "held_out_nll":None,"fold_gaps_total_nats":[None]*min(mle.FOLDS,len(self.pairs))}
        store=mle.Cache(self.root/"crossfit-cache")
        store.put(self.proof,"covered",prior)
        mle.apply(old,store)
        completion=mle.complete_crossfit(prior,fresh,self.proof,"covered")
        store.put(self.proof,"covered",completion)
        new=deepcopy(old)
        mle.apply(new,store)
        current_publish.monotone(old,new)
        with self.assertRaisesRegex(ValueError,"abundance likelihood"):
            current_publish.monotone(new,old)
        bad=deepcopy(new)
        bad["runs"][0]["samples"][0][mle.KEY]["ivanka"]["covered"]["prior_incomplete"]["fit_gap_total_nats"]+=1
        with self.assertRaisesRegex(ValueError,"abundance likelihood"):
            current_publish.monotone(old,bad)

    def test_uncertified_fit_completion_is_monotone_and_additive(self):
        from benchmarks.assembler_bench import abundance_likelihood as mle
        old=self.public()
        self.registry().apply(old)
        fresh=mle.evaluate(self.proof,"covered",[self.seq],self.pairs)
        prior={**fresh,"implementation":mle.PRE_CANCELLATION_SCIENCE,
               "status":"uncertified","fit_nll":None,"fit_gap_total_nats":1e-5,
               "held_out_nll":None,"fold_gaps_total_nats":[]}
        store=mle.Cache(self.root/"fit-completion-cache")
        store.put(self.proof,"covered",prior)
        mle.apply(old,store)
        completion=mle.complete_fit(prior,fresh,self.proof,"covered")
        store.put(self.proof,"covered",completion)
        new=deepcopy(old)
        mle.apply(new,store)
        current_publish.monotone(old,new)
        with self.assertRaisesRegex(ValueError,"abundance likelihood"):
            current_publish.monotone(new,old)
        bad=deepcopy(new)
        bad["runs"][0]["samples"][0][mle.KEY]["ivanka"]["covered"]["prior_incomplete"]["fit_gap_total_nats"]+=1
        with self.assertRaisesRegex(ValueError,"abundance likelihood"):
            current_publish.monotone(old,bad)

    def test_exact_budget_retry_is_monotone_only_from_matching_refusal(self):
        from benchmarks.assembler_bench import exact_likelihood as exact
        from benchmarks import read_metrics_exact_factorized as evaluator
        old=self.public()
        self.registry().apply(old)
        result={"schema":evaluator.SCHEMA,"config":pub.asdict(Config()),
                "cell_budget":exact.CELL_BUDGET,"seeded_status":"not_requested",
                "qualification_claim":False,"charged_cells":exact.CELL_BUDGET+1,
                "pairs":len(self.pairs),"exact_status":"budget_exceeded",
                "exact_mean_pair_nll":None}
        prior=exact.make_proof(self.proof,"covered",result)
        store=exact.Cache(self.root/"retry-cache")
        store.put(self.proof,"covered",prior)
        exact.apply(old,store)
        retry=exact.make_proof(self.proof,"covered",
            {**result,"cell_budget":exact.RETRY_CELL_BUDGET,
             "charged_cells":exact.CELL_BUDGET+2,"exact_status":"measured",
             "exact_mean_pair_nll":0.0},prior_refusal=prior)
        store.put(self.proof,"covered",retry)
        new=deepcopy(old)
        exact.apply(new,store)
        current_publish.monotone(old,new)
        with self.assertRaisesRegex(ValueError,"exact likelihood"):
            current_publish.monotone(new,old)
        bad=deepcopy(new)
        bad["runs"][0]["samples"][0][exact.KEY]["ivanka"]["covered"]["prior_refusal"]["charged_cells"]+=1
        with self.assertRaisesRegex(ValueError,"exact likelihood"):
            current_publish.monotone(old,bad)

    def test_empty_pinned_stage_not_missing(self):
        self.uncovered.write_text("seed,region,q-cutoff,consensus-percent-cutoff,seed-offset,sequence\n")
        stages=core.stage_result(self.pairs,Config(),self.covered,self.pin,
                                self.uncovered,core.sha(self.uncovered),"execution_pinned")
        self.assertEqual(stages["uncovered"]["status"],"measured")
        self.assertEqual(stages["uncovered"]["report"]["values"]["read_kmer_recall"],0)

    def test_batch_shares_sample_and_rebinds_all_sources(self):
        archive = object.__new__(core.CoreArchive)
        archive.images = {"ivanka": "a"*64, "iva": "e"*64}
        archive.global_pins = self.pins
        archive._global_pins = Mock(return_value=self.pins)
        def bound(alias, tool):
            source = {**self.source, "tool": tool,
                      "image_sha256": archive.images[tool]}
            return (source, self.archive, self.reads, self.covered,
                    self.uncovered, self.uncovered_pin, "execution_pinned")
        archive.sources = Mock(side_effect=bound)
        # Compare the exact reports, not just public scalar scores.
        single = {tool: archive.collect("R001", tool) for tool in archive.images}
        with patch.object(core.oracle, "original_pair_sample",
                          wraps=core.oracle.original_pair_sample) as sample:
            batch = archive.collect_many("R001", list(archive.images))
            self.assertEqual(sample.call_count, 1)
        self.assertEqual(batch, single)
        self.assertEqual(archive.sources.call_count, 8)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            archive.collect_many("R001", ["iva", "iva"])
        with self.assertRaisesRegex(ValueError, "empty"):
            archive.collect_many("R001", [])

        def wrong_input(alias, tool):
            result = list(bound(alias, tool))
            if tool == "iva":
                result[0] = {**result[0], "reads": {"R1":"f"*64,"R2":"e"*64}}
            return tuple(result)
        archive.sources.side_effect = wrong_input
        with patch.object(core.oracle, "original_pair_sample") as sample:
            with self.assertRaisesRegex(ValueError, "exact original input"):
                archive.collect_many("R001", ["ivanka","iva"])
            sample.assert_not_called()

        def drift(alias, tool):
            result = bound(alias, tool)
            if tool == "iva" and archive.sources.call_count >= 4:
                result = ({**result[0],"receipt_file_sha256":"f"*64}, *result[1:])
            return result
        archive.sources.reset_mock()
        archive.sources.side_effect = drift
        with self.assertRaisesRegex(ValueError, "changed during grouped"):
            archive.collect_many("R001", ["ivanka","iva"])

    def test_registry_groups_recomputation_by_original_case(self):
        archive = Mock()
        other = deepcopy(self.report)
        other["source"]["tool"] = "iva"
        other["source"]["image_sha256"] = "e"*64
        archive.collect_many.return_value = {"ivanka":self.report, "iva":other}
        result = pub.build(archive, [other, self.report])
        archive.collect_many.assert_called_once_with("R001", ["iva","ivanka"])
        self.assertEqual(set(result["entries"]), {"real:R001:iva","real:R001:ivanka"})
        with self.assertRaisesRegex(ValueError, "duplicate"):
            pub.build(archive, [self.report, self.report])

    def test_batch_container_roster_is_exact(self):
        path = self.root/"batch.json"
        other = deepcopy(self.report)
        other["source"]["tool"] = "iva"
        batch = {"schema":core.BATCH_SCHEMA,"alias":"R001",
                 "tools":["ivanka","iva"],"reports":[self.report,other]}
        path.write_text(json.dumps(batch))
        self.assertEqual(pub.read_reports(path),[self.report,other])
        for mutate in (
                lambda d:d["tools"].reverse(),
                lambda d:d["tools"].append("iva"),
                lambda d:d.update(alias="R002"),
                lambda d:d["reports"].pop(),
                lambda d:d["reports"][0].update(schema="unrecognized")):
            bad = deepcopy(batch)
            mutate(bad)
            path.write_text(json.dumps(bad))
            with self.assertRaises(ValueError):
                pub.read_reports(path)
        path.write_text(json.dumps(self.report))
        self.assertEqual(pub.read_reports(path),[self.report])

    def test_extension_preserves_verified_proofs_and_checks_prior(self):
        prior = self.root/"prior.json"
        prior.write_text(json.dumps({"schema":pub.SCHEMA,
                                     "entries":{"real:R001:ivanka":self.proof}}))
        pin = core.sha(prior)
        archive = Mock()
        archive.sources.return_value=(self.source,self.archive,self.reads,self.covered,
                    self.uncovered,self.uncovered_pin,"execution_pinned")
        archive.global_pins=self.pins
        archive._global_pins.return_value=self.pins
        other=deepcopy(self.report)
        other["source"]["tool"]="iva"
        other["source"]["image_sha256"]="e"*64
        archive.collect_many.return_value={"iva":other}
        new=pub.extend(archive,[other],prior,pin)
        self.assertEqual(new["entries"]["real:R001:ivanka"],self.proof)
        self.assertEqual(new["entries"]["real:R001:iva"],pub.make_proof(other))
        archive.collect_many.assert_called_once_with("R001",["iva"])
        self.assertEqual(core.sha(prior),pin)
        with self.assertRaisesRegex(ValueError,"digest"):
            pub.extend(archive,[other],prior,"0"*64)
        with self.assertRaisesRegex(ValueError,"path and digest"):
            pub.extend(archive,[other],prior,None)
        changed=deepcopy(self.report)
        changed["archive"]["covered_score"]=99
        archive.collect_many.return_value={"ivanka":changed}
        with self.assertRaisesRegex(ValueError,"replace"):
            pub.extend(archive,[changed],prior,pin)
        self.assertEqual(core.sha(prior),pin)


if __name__=="__main__":
    unittest.main()
