import unittest
import json
import tempfile
from pathlib import Path
from unittest.mock import patch
from benchmarks.expanded import p1_selected_readback as r


class SelectedReadbackTests(unittest.TestCase):
    def test_replacement_never_inherits_original_rivals(self):
        inv={"original_candidate_cases":["a"],"replacement_candidate_cases":[
            {"parent":"b","case":"b-replaced","input_sha256":"b"*64,"plan_sha256":"c"*64}]}
        frozen={"b":{"family":"mixed","truth_validation":{"parent_only":True}}}
        original={"a":{"id":"a","results":{"ivanka":{}}},"b":{"id":"b","results":{"iva":{}}}}
        arms={("b","ivanka"):{"result":{"status":"success"},"evidence":{}}}
        rows=r.build_rows(inv,original,arms,frozen)
        self.assertEqual(set(rows[1]["results"]),{"ivanka"})
        self.assertEqual(rows[1]["input_sha256"],"b"*64)
        self.assertFalse(rows[1]["provenance"]["parent_rival_reuse"])
        self.assertNotIn("truth_validation",rows[1])

    def test_pending_candidate_not_counted_as_measured_failure(self):
        inv={"original_candidate_cases":["a"],"replacement_candidate_cases":[{"parent":"b"}]}
        rows=[{"id":"b","results":{"iva":{"status":"failed"}}}]
        with patch.object(r.original,"sample_progress",return_value={}) as progress:
            out=r.progress(inv,rows)
        progress.assert_called_once_with([],None,project=False)
        self.assertEqual(out["candidate_observed"],0)
        self.assertEqual(out["arm_counts"]["iva"],{"observed":2,"pending":0})
        self.assertEqual(out["arm_counts"]["ivanka"],{"observed":0,"pending":2})

    def test_missing_evidence_requires_wholly_absent_nonlink_folder(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t).resolve()
            entry={"evidence_root":str(root/"missing")}
            self.assertTrue(r.missing_existing_folder(entry))
            (root/"missing").mkdir()
            self.assertFalse(r.missing_existing_folder(entry))
            (root/"link").symlink_to(root/"not-there")
            self.assertFalse(r.missing_existing_folder({"evidence_root":str(root/"link")}))
            self.assertFalse(r.missing_existing_folder({"evidence_root":str(root/"link"/"child")}))
            self.assertFalse(r.missing_existing_folder({"evidence_root":"relative"}))

    def test_duplicate_measurement_refused(self):
        arms={}
        r.add(arms,("a","iva"),{"status":"failed"},{})
        with self.assertRaisesRegex(ValueError,"duplicate"):
            r.add(arms,("a","iva"),{"status":"success"},{})


    def test_partial_snapshot_only_reads_terminal_attempts(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)
            b={"kind":"original","tool":"ivanka","source":"a"*40,"image":"b"*64,
               "runner_sha256":"c"*64,"receipt_sha256":"d"*64,"cases":["a","b"]}
            campaign={"schema":"ivanka.core.parallel-campaign.v1","owner":"x-0000",
                      "armed":True,"candidate_image":b["image"],
                      "candidate_source_commit":b["source"],
                      "runner_sha256":b["runner_sha256"],
                      "receipt_sha256":b["receipt_sha256"],"explicit_case_list":b["cases"]}
            (root/"campaign.json").write_text(json.dumps(campaign))
            (root/"a/result").mkdir(parents=True)
            (root/"b/result").mkdir(parents=True)
            with patch.object(r.queue.core,"terminal_summary_valid",side_effect=lambda path,case:case=="a"), patch.object(r.original,"collect",return_value=([{"id":"a"}],{})) as collect:
                result=r.partial_batch({"owner":"x"},b,root,0)
                self.assertEqual(result["records"],[{"id":"a"}])
                collect.assert_called_once_with([str(root/"a/result")],b["source"],b["image"],evaluate=False)
            self.assertFalse((root/"receipt-0000.json").exists())
            (root/"a/retry-0001/result").mkdir(parents=True)
            with patch.object(r.queue.core,"terminal_summary_valid",return_value=True):
                with self.assertRaisesRegex(ValueError,"duplicate terminal"):
                    r.partial_batch({"owner":"x"},b,root,0)
            campaign["candidate_image"]="e"*64
            (root/"campaign.json").write_text(json.dumps(campaign))
            with self.assertRaisesRegex(ValueError,"identity drift"):
                r.partial_batch({"owner":"x"},b,root,0)
