"""Advisory triage excludes matching historical single-case grants."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from benchmarks.expanded import p1_witness_triage as t
from scripts.core_parallel_campaign import require_new_frozen_rival, PriorCalibrationGrant


class GrantAwareTests(unittest.TestCase):
    def test_screen_matches_live_guard_and_keeps_px_options(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            case="hcv_hiv_15pct-s003-bg180"
            row={"case":case,"candidate_tools_for_further_review":["haploflow","iva","skesa"],
                 "first_review_option":"haploflow","execution_authority":False}
            image={"haploflow":{"image_digest":"a"*64,"source_commit":"b"*40},
                   "iva":{"image_digest":"c"*64,"source_commit":"d"*40}}
            pin=hashlib.sha256(json.dumps([case],sort_keys=True).encode()).hexdigest()
            # No rival label, expired grant: same source remains ambiguous.
            grant={"schema":"ivanka.p1.operator-slot.v1","slot":"old","cases_sha256":pin,
                   "image":"e"*64,"source_commit":"b"*40,"expires_utc":0}
            identity=hashlib.sha256(b"old").hexdigest()
            file=root/(identity+".json")
            file.write_text(json.dumps(grant))
            result,meta=t.screen_issuance([row],image,root)
            self.assertEqual(meta["records"],1)
            self.assertEqual(result[0]["candidate_tools_for_further_review"],["iva","skesa"])
            self.assertEqual(result[0]["first_review_option"],"iva")
            self.assertEqual(result[0]["prior_single_case_grants"],
                             {"haploflow":{identity:hashlib.sha256(file.read_bytes()).hexdigest()}})
            self.assertFalse(result[0]["execution_authority"])
            self.assertEqual(row["first_review_option"],"haploflow")
            with self.assertRaises(PriorCalibrationGrant):
                require_new_frozen_rival(root,{"calibration_rival":{"tool":"haploflow"},
                    "cases_sha256":pin,"image":"a"*64,"source_commit":"b"*40})

    def test_malformed_history_is_not_empty_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for raw in ("[]","{}",'{"schema":"ivanka.p1.operator-slot.v1","slot":"x"}'):
                (root/(hashlib.sha256(b"x").hexdigest()+".json")).write_text(raw)
                with self.assertRaisesRegex(ValueError,"invalid historical"):
                    t.screen_issuance([],{},root)
            with self.assertRaisesRegex(ValueError,"unsafe historical"):
                t.screen_issuance([],{},root/"missing")
