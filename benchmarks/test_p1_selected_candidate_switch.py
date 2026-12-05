import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import p1_selected_candidate_switch as s


class CandidateSwitchTests(unittest.TestCase):
    def fixture(self,p):
        def save(name,doc):
            f=p/name
            f.write_text(json.dumps(doc))
            return str(f),s.q.core.sha(f)
        r, rp=save("runner",{})
        row={"source_commit":"b"*40,"portable_binary_sha256":"d"*64,
             "native_binary_sha256":"e"*64,"portable_binary_path":r}
        pp,ph=save("portable-plan",{"candidates":[row]})
        receipt, receipt_pin=save("receipt",{**row,
            "schema":s.runner.PORTABLE_POSTBUILD_SCHEMA,"build_executed":True,
            "image_identity_verified":True,"source_commit":"b"*40,
            "image_digest":"2"*64,"portable_image":"2"*64,
            "prebuild_plan_sha256":ph,"copy_overlay_result":{"path":r,"sha256":rp,"plan_sha256":"f"*64}})
        with patch.object(s.runner,"verify_portable_plan"), \
             patch.object(s.runner,"verify_portable_binary") as binary, \
             patch.object(s.runner,"expected_portable_labels",return_value={}), \
             patch.object(s.runner,"verify_copy_overlay_result") as verified:
            new=s.candidate(receipt,receipt_pin,r,rp,
                            portable_plan_path=pp,portable_plan_pin=ph)
            binary.assert_called_once()
            verified.assert_called_once()
        old={**new,"source":"a"*40,"image":"1"*64}
        plan,planpin=save("calibration",{})
        inv={"schema":s.q.selected.SCHEMA,"all_witnessed":True,"cohort_adopted":False,
             "original_candidate_cases":["a","b"],
             "replacement_candidate_cases":[{"case":"c-replacement","parent":"c",
                 "plan_path":plan,"plan_sha256":planpin}],
             "replacement_rival_pending_groups":[{"tool":"spades","plan_path":plan,
                 "plan_sha256":planpin,"cases":["c-replacement"],"source":"c"*40,
                 "image":"3"*64,"receipt_path":receipt,"receipt_sha256":receipt_pin}]}
        ip,ih=save("inventory",inv)
        base={"schema":s.q.SCHEMA,"qualification_claim":False,"slots":1,
              "inventory_path":ip,"inventory_sha256":ih}
        ob={**old,"kind":"original","cases":["a","b"]}
        rb={**old,"kind":"replacement","tool":"spades","source":"c"*40,"image":"3"*64,
            "plan_path":plan,"plan_sha256":planpin,"cases":["c-replacement"]}
        paths=[]
        for name,batches in (("old",[ob]),("rival",[rb])):
            f,h=save(name,{**base,"owner":name,"batches":batches})
            paths.append({"plan_path":f,"plan_sha256":h,"out":str(p/(name+"-queue"))})
        c,cp=save("old-calibration",{"schema":s.calibration.SCHEMA,"tool":"ivanka",
            "records":[{"source_commit":old["source"],"image":old["image"]}]})
        prior={"schema":s.rb.SCHEMA,"qualification_claim":False,
               "inventory_path":ip,"inventory_sha256":ih,
               "candidate_source":old["source"],"candidate_image":old["image"],
               "lanes":paths,"original_batches":["old-result"],
               "calibration_readbacks":[{"path":c,"sha256":cp}]}
        return prior,inv,new

    def test_fresh_candidate_and_rivals_preserved(self):
        with tempfile.TemporaryDirectory() as t, patch.object(s.q.selected,"comparator_contracts",
                return_value={"spades":{}}):
            p=Path(t);prior,inv,new=self.fixture(p)
            spec,o,r=s.plan(prior,inv,new,"next",["b"],["c-replacement"])
            self.assertEqual(o["batches"][0]["cases"],["b","a"])
            self.assertEqual(r["batches"][0]["cases"],["c-replacement"])
            self.assertEqual(spec["lanes"],prior["lanes"][1:])
            self.assertEqual(spec["original_batches"],[])
            self.assertEqual(spec["calibration_readbacks"],[])
            self.assertEqual(spec["candidate_source"],new["source"])
            self.assertEqual(prior["original_batches"],["old-result"])
            pin=s.write_prepared(p/"next",spec,o,r)
            actual=s.q.pinned(p/"next/selected-readback-spec.json",pin)
            self.assertEqual(len(actual["lanes"]),3)
            self.assertFalse((p/"next/original-queue").exists())
            with self.assertRaisesRegex(ValueError,"fresh"):
                s.write_prepared(p/"next",spec,o,r)

    def test_reject_same_identity_and_wrong_roster(self):
        with tempfile.TemporaryDirectory() as t, patch.object(s.q.selected,"comparator_contracts",
                return_value={"spades":{}}):
            prior,inv,new=self.fixture(Path(t))
            with self.assertRaisesRegex(ValueError,"distinct"):
                s.plan(prior,inv,{**new,"source":prior["candidate_source"]},"next")
            with self.assertRaisesRegex(ValueError,"priority roster"):
                s.plan(prior,inv,new,"next",["absent"])
            with self.assertRaisesRegex(ValueError,"owner collision"):
                prior["lanes"][0]["out"]="/unused"
                # Existing owner collision is checked without dispatch.
                old=s.q.pinned(prior["lanes"][0]["plan_path"],prior["lanes"][0]["plan_sha256"])
                old["owner"]="next-original"
                f=Path(prior["lanes"][0]["plan_path"])
                f.write_text(json.dumps(old));prior["lanes"][0]["plan_sha256"]=s.q.core.sha(f)
                s.plan(prior,inv,new,"next")
