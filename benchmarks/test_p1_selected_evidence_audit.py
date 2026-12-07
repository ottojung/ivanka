import unittest
from unittest.mock import Mock, patch
from benchmarks.expanded import p1_selected_evidence_audit as a


class EvidenceAudit(unittest.TestCase):
    def fixture(self):
        chosen={"parent":"p","case":"c","plan_sha256":"plan","input_sha256":"reads",
                "candidate_sha256":{"hidden-truth/haplotypes.fasta":"truth"},
                "candidate_manifest_sha256":"manifest","candidate_root":"/data"}
        witness={"case":"c","tool":"ivanka","image_sha256":"image","case_sha256":"case",
                 "terminal_sha256":"terminal","evidence_root":"/evidence/c",
                 "plan_sha256":"plan","input_sha256":"reads","sha256":chosen["candidate_sha256"],
                 "candidate_manifest_sha256":"manifest","output_sha256":"output","truths":["truth"]}
        record={**witness,"parent":"p","image":"image","source_commit":"source",
                "status":"verified","candidate_sha256":chosen["candidate_sha256"],
                "admission":{"pass":True,"truths":["truth"]}}
        return chosen,witness,record

    def test_exact_source_replayed(self):
        chosen,witness,row=self.fixture()
        verify=Mock(return_value={"evidence_root":"/evidence/c","status":"verified"})
        assess=Mock(return_value=row["admission"])
        result=a.verify_witness(chosen,witness,[row],verify=verify,assess=assess)
        self.assertEqual(result["status"],"verified")
        verify.assert_called_once_with(row,chosen,{"source":"source","image":"image"})
        assess.assert_called_once()
        with self.assertRaisesRegex(ValueError,"alignment differs"):
            a.verify_witness(chosen,witness,[row],verify=verify,assess=Mock(return_value={"pass":False}))

    def test_no_substitution_or_duplicate(self):
        chosen,witness,row=self.fixture()
        self.assertEqual(a.checked_match(chosen,witness,[row,dict(row)]),row)
        for rows in ([],[row,{**row,"source_commit":"other"}],
                     [{**row,"case_sha256":"other"}],[{**row,"status":"failed"}]):
            with self.assertRaisesRegex(ValueError,"absent or ambiguous"):
                a.checked_match(chosen,witness,rows)
        with self.assertRaisesRegex(ValueError,"exact input"):
            a.checked_match({**chosen,"input_sha256":"different"},witness,[row])

class PartialEvidenceAudit(unittest.TestCase):
    def fixtures(self):
        chosen,witness,record=EvidenceAudit().fixture()
        doc={"all_witnessed":False,"parent_cohort_sha256":"cohort","original_admission_sha256":"original",
             "calibration_readback_sha256":{"/readback":"pin"},
             "rows":[{"parent":"o","status":"original_witness"},
                     {"parent":"p","status":"replacement_witness","replacement":witness},
                     {"parent":"u","status":"outstanding"}]}
        inv={"schema":a.selected.SCHEMA,"parent_cohort_sha256":"cohort","selection_sha256":"selection",
             "all_witnessed":False,"cohort_adopted":False,"qualification_claim":False,
             "original_candidate_cases":["o"],"replacement_candidate_cases":[chosen],
             "unresolved_parents":["u"],"replacement_rival_completed":[]}
        return doc,inv,record

    def run_audit(self,doc,inv,record,**kwargs):
        with patch.object(a.selected,"selection",return_value=doc), \
                patch.object(a.queue,"pinned",return_value=inv), \
                patch.object(a.inventory,"read_pinned",return_value={"records":[record]}), \
                patch.object(a.selected,"comparator_contracts",return_value={}), \
                patch.object(a,"verify_witness",return_value={"status":"verified"}) as verify:
            result=a.audit("/selection","selection","/inventory","inventory","/original",**kwargs)
        verify.assert_called_once()
        return result

    def test_partial_requires_explicit_opt_in(self):
        doc,inv,record=self.fixtures()
        with self.assertRaisesRegex(ValueError,"inventory differs"):
            self.run_audit(doc,inv,record)
        result=self.run_audit(doc,inv,record,allow_incomplete=True)
        self.assertEqual(result["schema"],a.PARTIAL_SCHEMA)
        self.assertFalse(result["all_witnessed"])
        self.assertEqual(result["outstanding_parents"],["u"])
        self.assertEqual(result["replacement_witness_counts"],{"verified":1})
        self.assertFalse(result["qualification_claim"])
        self.assertFalse(result["cohort_adopted"])
        self.assertFalse(result["original_witnesses_replayed_here"])

    def test_inconsistent_outstanding_roster_refused(self):
        doc,inv,record=self.fixtures()
        for bad in ({**inv,"all_witnessed":True},
                    {**inv,"parent_cohort_sha256":"other"},
                    {**inv,"unresolved_parents":[]},
                    {**inv,"unresolved_parents":["u","u"]},
                    {**inv,"qualification_claim":True},
                    {**inv,"original_candidate_cases":["o","o"]}):
            with self.subTest(inv=bad),self.assertRaises(ValueError):
                self.run_audit(doc,bad,record,allow_incomplete=True)

    def test_completed_selection_keeps_default_schema(self):
        doc,inv,record=self.fixtures()
        doc["rows"].pop()
        doc["all_witnessed"]=True
        inv.update(all_witnessed=True,unresolved_parents=[])
        result=self.run_audit(doc,inv,record)
        self.assertEqual(result["schema"],a.SCHEMA)
        self.assertNotIn("all_witnessed",result)
        self.assertNotIn("outstanding_parents",result)

    def test_overlay_inventory_must_rebind_pinned_candidate_root(self):
        from benchmarks.expanded import p1_overlay_admission_selection as overlay
        doc,inv,record=self.fixtures()
        doc["schema"]=overlay.SCHEMA
        choice=inv["replacement_candidate_cases"][0]
        choice["plan_path"]="/plan"
        verified={k:v for k,v in choice.items() if k!="parent"}
        with patch.object(a.selected,"verified_inputs",return_value={"p":verified}) as check:
            result=self.run_audit(doc,inv,record,allow_incomplete=True)
            self.assertEqual(result["replacement_witness_counts"],{"verified":1})
            check.assert_called_once()
        bad={**inv,"replacement_candidate_cases":[{**choice,"candidate_root":"/substituted"}]}
        with patch.object(a.selected,"verified_inputs",return_value={"p":verified}):
            with self.assertRaisesRegex(ValueError,"input differs from pinned plan"):
                self.run_audit(doc,bad,record,allow_incomplete=True)
