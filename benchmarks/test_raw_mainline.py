"""Integration regressions for the active mixed raw/final score policy."""
import copy
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from benchmarks import raw_multitruth_alignment as r
from benchmarks.assembler_bench import mixture_canonical as c, raw_publication as pub
from benchmarks.assembler_bench.mixture_publication import base_key
from benchmarks.expanded import p1_raw_readback as rb
from benchmarks.weighted_alignment import covered_arm
from benchmarks.uncovered_consensus import COVERED_SYNTHETIC_ORIGIN


class RawMainline(unittest.TestCase):
    def test_canonical_only_same_stage_and_no_remap_fallback(self):
        run={"id":"r","cohort":"synthetic","tools":["a","b","micall-remap"],
             "samples":[{"alias":"H001","family":"hcv_hiv_15pct",
                         "score":{"a":30,"b":40,"micall-remap":99},
                         "diagnostics":{"a":{c.COVERED:20},"b":{c.COVERED:25},"micall-remap":{c.COVERED:90}},
                         "measurement_evidence":{"a":{"image_sha256":"a","output_sha256":"o"},
                                                 "b":{"image_sha256":"b","output_sha256":"q"}}},
                        {"alias":"H002","family":"clonal","score":{"a":12,"b":22},
                         "diagnostics":{"a":{c.COVERED:11},"b":{c.COVERED:21}}}]}
        reg={"revision":pub.REVISION,"base":{base_key("H001","a","a","o"):{
            "alias":"H001","tool":"a","image_sha256":"a","covered_sha256":"o","score":8000}},
             "versions":{"ev":{"alias":"H001-variant","identity":"img","tool":"b","input_sha256":"input","score":9100}}}
        evidence={"assemblers":[],"raw_alignment":reg,"image_versions":[
            {"tool":"b","identity":"img","container_image_id":"img","kind":"image",
             "cases":[{"cohort":"synthetic","canonical_alias":"H001-variant","input_variant":"input",
                       "family":"hcv_hiv_15pct","input_sha256":"input","evidence_sha256":"ev","outcome":"success"}]}]}
        rows,_,_=c.all_values(run,evidence,reg,{},raw_mode=True)
        self.assertEqual(rows["H001"]["values"],{"a":[8000,8000]})
        self.assertEqual(rows["H002"]["values"],{"a":[12,11],"b":[22,21]})
        self.assertEqual(rows["H001-variant"]["values"],{"b--img":[9100,9100]})
        self.assertEqual(c.deltas(rows,"a","b","alignment"),[-10])
        reg["canonical"]=c.build({"runs":[run]},evidence,{},raw_mode=True)
        c.validate({"runs":[run]},evidence,{},raw_mode=True)
        reg["canonical"]["views"]["r"]["rows"]["H001"]["values"]["a"][1]=1
        with self.assertRaisesRegex(ValueError,"canonical mixture/raw"):
            c.validate({"runs":[run]},evidence,{},raw_mode=True)

    def test_readback_and_missing_evidence(self):
        with TemporaryDirectory() as t:
            root=Path(t).resolve(); case=root/"case";case.mkdir()
            truth=case/"truth.fa";truth.write_text(">a\nAACCGGTTAACC\n>b\nAACCGGCTAACC\n")
            sha=hashlib.sha256(truth.read_bytes()).hexdigest()
            hashes={"truth.fa":sha,"reads/R1.fastq.gz":"a"*64,"reads/R2.fastq.gz":"b"*64}
            manifest={"family":"equal_strains","nominal_fractions":[.5,.5],
                      "hidden_truth_file":"truth.fa","sha256":hashes}
            (case/"manifest.json").write_text(json.dumps(manifest))
            folder=root/"output";folder.mkdir()
            raw=folder/r.RAW_NAME;raw.write_bytes(truth.read_bytes())
            covered="d"*64
            proof=r.evaluate(folder,manifest,truth);proof.pop("qualification_claim")
            arm={"status":"success","score":777,"score_origin":COVERED_SYNTHETIC_ORIGIN,
                 "sha256":"c"*64,"argv":[str(folder)+":/results:rw"],
                 "final_dominant":{"conseq_csv_sha256":covered},
                 "source_hashes":{"image_id":"c"*64,**hashes},"peak_sampled_rss_bytes":100}
            row={"id":"case","family":"equal_strains","cohort":"synthetic",
                 "input_sha256":rb.input_fingerprint(hashes),"results":{"ivanka":arm,"iva":arm}}
            with patch.object(rb,"original_data",return_value=(root,{"case":hashes})), patch.object(rb,"derive",side_effect=[proof,FileNotFoundError("missing raw")]):
                out=rb.project_rows([row])[0]
            self.assertEqual(row["results"]["ivanka"]["score"],777)
            self.assertEqual(out["results"]["ivanka"]["score"],10000)
            self.assertEqual(out["results"]["iva"]["status"],"alignment_unavailable")
            self.assertIsNone(out["results"]["iva"]["score"])
            self.assertEqual(out["results"]["iva"]["peak_sampled_rss_bytes"],100)
            self.assertEqual(covered_arm(out["results"]["ivanka"],"synthetic")["score"],10000)
            bad=copy.deepcopy(out["results"]["ivanka"]);bad["raw_alignment"]["per_truth"]["truth_1"]["contig_sha256"]=bad["raw_alignment"]["per_truth"]["truth_0"]["contig_sha256"]
            with self.assertRaisesRegex(ValueError,"contig reused"):
                covered_arm(bad,"synthetic")
            with patch.object(rb,"original_data",return_value=(root,{"case":hashes})):
                with self.assertRaisesRegex(ValueError,"original verified"):
                    rb.project_rows([out])

    def test_archived_raw_receipt_allows_only_publication_history_augmentation(self):
        from benchmarks.assembler_bench.mixture_publication import matches_archive_snapshot
        original=[{"canonical_alias":"R001","score":100,"image_sha256":"a"*64}]
        public=[{**original[0],"previous_publication":{"case":{"score":80}}}]
        self.assertTrue(matches_archive_snapshot(original,public))
        self.assertFalse(matches_archive_snapshot(original,[{**public[0],"score":101}]))
        self.assertFalse(matches_archive_snapshot(original,[{**public[0],"new_field":1}]))
        self.assertFalse(matches_archive_snapshot(original,public+public))

    def test_legacy_raw_folder_uses_verified_pilot_not_replacement(self):
        from benchmarks.assembler_bench import mixture_publication as mp
        from benchmarks.assembler_bench import uncovered_legacy_pilots as legacy
        with TemporaryDirectory() as t:
            site=Path(t); (site/"data").mkdir()
            case={"canonical_alias":"H452"}
            item={"id":"minia","cases":[case]}
            (site/"data/assembler-evidence.json").write_text(json.dumps({"assemblers":[item]}))
            archived={"alias":"H452","tool":"minia","image_sha256":"a"*64,
                      "covered_sha256":"b"*64,"legacy_pilot":{"source_commit":"c"*40}}
            source={**archived,"reads":{"R1":"d"*64,"R2":"e"*64}}
            folder=site/"archived"
            with patch.object(legacy,"inspect",return_value=(archived,folder,None,None)):
                self.assertEqual(mp.legacy_raw_folder(site,source),folder)
                with self.assertRaisesRegex(ValueError,"legacy raw source differs"):
                    mp.legacy_raw_folder(site,{**source,"covered_sha256":"0"*64})

    def test_exact_prefix_source_audit_binds_every_enabled_image(self):
        from benchmarks.raw_csv_contract import CONTRACT_SHA256,IMAGE_SOURCE
        doc=json.loads((Path(__file__).resolve().parents[1]/
            "docs/bench/raw-csv-prefix-audit-20261206.json").read_bytes())
        pin=hashlib.sha256(json.dumps(doc["expected"],sort_keys=True,separators=(",",":")).encode()).hexdigest()
        self.assertEqual(pin,CONTRACT_SHA256)
        self.assertEqual(doc["contract_sha256"],pin)
        self.assertEqual({r["image"]:r["source_commit"] for r in doc["images"]},IMAGE_SOURCE)
        for row in doc["images"]:
            self.assertTrue(row["verified"])
            self.assertEqual(row["signature"],doc["expected"])
            self.assertEqual(len(row["sha256"]),5)
