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

    def bindings(self, grant):
        return {"cases_sha256": grant["cases_sha256"],
                "calibration_rival": grant["calibration_rival"],
                "image": grant["image"], "source_commit": grant["source_commit"],
                "calibration_plan_sha256": grant["calibration_plan_sha256"]}

    def test_sanctioned_retry_is_forwarded_for_exactly_one_prior_grant(self):
        class Retry:
            def __init__(self): self.calls=[]
            def verify(self, match, bindings):
                self.calls.append((match, bindings))
                return {"schema": "proof"}
        first=self.issue("first")
        grant=json.loads(first.read_text())
        retry=Retry()
        self.assertEqual(c.require_new_frozen_rival(first.parent,self.bindings(grant),
                                                    sanctioned_retry=retry),
                         {"schema":"proof"})
        self.assertEqual(len(retry.calls),1)
        with self.assertRaisesRegex(ValueError,"no prior grant"):
            empty=self.root/"empty-grants"; empty.mkdir()
            c.require_new_frozen_rival(empty,
                                       self.bindings(grant),sanctioned_retry=retry)

    def test_second_retry_and_terminal_grant_still_refuse(self):
        class Retry:
            def __init__(self): self.calls=0
            def verify(self, match, bindings):
                self.calls+=1
                return {"schema":"proof"}
        first=self.issue("first")
        grant=json.loads(first.read_text())
        second=dict(grant,slot="second-slot")
        (first.parent/(hashlib.sha256(b"second-slot").hexdigest()+".json")).write_text(
            json.dumps(second))
        retry=Retry()
        with self.assertRaises(c.PriorCalibrationGrant):
            c.require_new_frozen_rival(first.parent,self.bindings(grant),
                                       sanctioned_retry=retry)
        self.assertEqual(retry.calls,0)

    def retry_issue(self, retry, slot="retry"):
        return c.issue_grant(self.manifest,slot=slot,case=self.case,
                             out=self.root/slot,expires=time.time()+3600,
                             require_novel=True,auth_root=self.root,
                             sanctioned_retry=retry)

    def test_a_sanctioned_retry_is_verified_before_the_global_slot_lock(self):
        lock=self.root/"slot.lock"
        test=self
        class Retry:
            calls=[]
            def verify(self, match, bindings):
                # Another launcher can take the lock meanwhile: the slow read
                # of every publication readback must not hold it.
                with open(lock,"a+") as f:
                    import fcntl
                    fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
                    fcntl.flock(f,fcntl.LOCK_UN)
                self.calls.append(match[0])
                return {"schema":"proof","prior_grant_id":match[0],
                        "expires_utc":time.time()+60}
        first=self.issue("first")
        retry=Retry()
        record=json.loads(self.retry_issue(retry).read_text())
        test.assertEqual(record["sanctioned_retry"]["prior_grant_id"],first.stem)
        self.assertEqual(retry.calls,[first.stem])

    def test_a_grant_for_another_case_meanwhile_keeps_the_early_proof(self):
        test=self
        class Retry:
            calls=0
            def verify(self, match, bindings):
                self.calls+=1
                if self.calls==1:
                    test.issue("other-case",case="hcv_hiv_30pct-s006-bg180",novel=False)
                return {"schema":"proof","prior_grant_id":match[0],
                        "expires_utc":time.time()+60}
        self.issue("first")
        retry=Retry()
        self.retry_issue(retry)
        self.assertEqual(retry.calls,1)

    def test_a_grant_for_the_same_arm_meanwhile_makes_the_retry_verify_again(self):
        test=self
        class Retry:
            calls=0
            def verify(self, match, bindings):
                self.calls+=1
                if self.calls==1:
                    grant=json.loads(next((test.root/"parallel-grants").glob("*.json")).read_text())
                    same=dict(grant,slot="same-arm")
                    (test.root/"parallel-grants"/(hashlib.sha256(b"same-arm").hexdigest()+".json")).write_text(
                        json.dumps(same))
                    return {"schema":"proof","prior_grant_id":match[0],"expires_utc":time.time()+60}
                raise c.PriorCalibrationGrant("prior frozen-rival calibration grant: two")
        self.issue("first")
        retry=Retry()
        with self.assertRaises(c.PriorCalibrationGrant):
            self.retry_issue(retry)

    def test_an_early_proof_that_has_expired_is_verified_again(self):
        class Retry:
            calls=0
            def now(self): return time.time()
            def verify(self, match, bindings):
                self.calls+=1
                return {"schema":"proof","prior_grant_id":match[0],
                        "expires_utc":time.time()-1 if self.calls==1 else time.time()+60}
        self.issue("first")
        retry=Retry()
        record=json.loads(self.retry_issue(retry).read_text())
        self.assertEqual(retry.calls,2)
        self.assertGreater(record["sanctioned_retry"]["expires_utc"],time.time())

    def test_an_early_refusal_is_raised_under_the_lock(self):
        class Retry:
            calls=0
            def verify(self, match, bindings):
                self.calls+=1
                raise ValueError("sanctioned retry authorization expired")
        self.issue("first")
        retry=Retry()
        with self.assertRaisesRegex(ValueError,"expired"):
            self.retry_issue(retry)
        self.assertEqual(retry.calls,2)
        self.assertEqual(len(list((self.root/"parallel-grants").glob("*.json"))),1)

    def test_issue_grant_records_the_verified_retry_proof(self):
        class Retry:
            def verify(self, match, bindings):
                return {"schema":"proof","prior_grant_id":match[0]}
        first=self.issue("first")
        new=c.issue_grant(self.manifest,slot="retry",case=self.case,
                          out=self.root/"retry",expires=time.time()+3600,
                          require_novel=True,auth_root=self.root,
                          sanctioned_retry=Retry())
        record=json.loads(new.read_text())
        self.assertEqual(record["sanctioned_retry"],
                         {"schema":"proof","prior_grant_id":first.stem})
        self.assertEqual(len(list(first.parent.glob("*.json"))),2)
