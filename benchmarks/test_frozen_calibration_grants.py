"""Single-issuance frozen-rival grant semantics, including competing operators."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import tempfile
import threading
import time
import unittest

from scripts import core_parallel_campaign as c


class FrozenCalibrationGrantTests(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name).resolve()
        self.case = "hcv_hiv_30pct-s001-bg180"
        self.manifest = {
            "candidate_source_commit": "a"*40,
            "candidate_image": "b"*64,
            "candidate_image_contract": {"image_digest": "b"*64},
            "owner": "operator",
            "paths": {"evidence_root": str(self.root/"check")},
            "calibration": {"plan_sha256": "c"*64},
            "calibration_rival": {"tool": "haploflow", "attestation_sha256": "d"*64},
            "parallel_contract": {"priority": 1},
        }

    def issue(self, slot, *, manifest=None, case=None, novel=True):
        return c.issue_grant(manifest or self.manifest, slot=slot, case=case or self.case,
                             out=self.root/slot, expires=time.time()+3600,
                             require_novel=novel, auth_root=self.root)

    def test_expired_or_unconsumed_grant_still_blocks_reissue(self):
        first = self.issue("first")
        original = first.read_bytes()
        # No slot has been consumed. A new owner/plan cannot erase issuance.
        different = {**self.manifest, "owner": "other",
                     "calibration": {"plan_sha256": "e"*64}}
        with self.assertRaises(c.PriorCalibrationGrant):
            self.issue("second", manifest=different)
        self.assertEqual(first.read_bytes(),original)
        self.assertEqual(len(list(first.parent.glob("*.json"))),1)
        self.assertFalse((self.root/"slot-consumption.jsonl").exists())
        # Expiry is not a novelty criterion; check a historical record fixture.
        data=json.loads(original); data["expires_utc"]=0
        first.write_text(json.dumps(data))
        with self.assertRaises(c.PriorCalibrationGrant):
            self.issue("third")

    def test_other_case_and_other_frozen_tool_are_distinct(self):
        self.issue("first")
        self.issue("second",case="hcv_hiv_30pct-s006-bg180")
        other={**self.manifest,"candidate_source_commit":"f"*40,
               "candidate_image":"7"*64,"candidate_image_contract":{"image_digest":"7"*64},
               "calibration_rival":{"tool":"spades","attestation_sha256":"d"*64}}
        self.issue("third",manifest=other)
        self.assertEqual(len(list((self.root/"parallel-grants").glob("*.json"))),3)

    def test_ambiguous_unlabelled_frozen_identity_blocks(self):
        old={k:v for k,v in self.manifest.items() if k!="calibration_rival"}
        self.issue("legacy",manifest=old,novel=False)
        with self.assertRaises(c.PriorCalibrationGrant):
            self.issue("new")

    def test_concurrent_new_launchers_only_one_issues(self):
        barrier=threading.Barrier(2)
        def attempt(slot):
            barrier.wait(timeout=3)
            try:
                return self.issue(slot)
            except c.PriorCalibrationGrant:
                return None
        with ThreadPoolExecutor(max_workers=2) as workers:
            results=list(workers.map(attempt,["first","second"]))
        self.assertEqual(sum(r is not None for r in results),1)
        self.assertEqual(len(list((self.root/"parallel-grants").glob("*.json"))),1)

    def test_corrupt_grant_fails_closed_without_write(self):
        folder=self.root/"parallel-grants";folder.mkdir()
        path=folder/(hashlib.sha256(b"old").hexdigest()+".json")
        path.write_text("{}")
        with self.assertRaisesRegex(ValueError,"invalid historical parallel grant"):
            self.issue("new")
        self.assertEqual(list(folder.iterdir()),[path])

    def test_legacy_issuance_semantics_preserved(self):
        self.issue("first",novel=False)
        self.issue("second",novel=False)
        self.assertEqual(len(list((self.root/"parallel-grants").glob("*.json"))),2)
