from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, Mock

from benchmarks.expanded import p1_overlay_admission_selection as o
from benchmarks.expanded import p1_selected_execution as s
from benchmarks.expanded import p1_selected_evidence_audit as a


class OverlaySelectionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.base = {"schema":o.ordinary.SCHEMA,"cohort_adopted":False,"p1_pass":False,
                     "all_witnessed":False,"counts":{"original_witness":1,"replacement_witness":1,"outstanding":2},
                     "rows":[{"parent":"original","status":"original_witness","original_witnesses":["iva"],"replacement":None},
                             {"parent":"selected","status":"replacement_witness","original_witnesses":[],"replacement":{"depth":120}},
                             {"parent":"p","status":"outstanding","original_witnesses":[],"replacement":None},
                             {"parent":"q","status":"outstanding","original_witnesses":[],"replacement":None}]}
        self.spec = {"proposal_path":str(self.root/"proposal.json"),"proposal_sha256":"a"*64,
                     "publication_registry":str(self.root),"snapshot_repository":str(self.root),
                     "source_repository":str(self.root)}
        self.plan = {"calibration_plan_sha256":"b"*64,"calibration_plan_path":str(self.root/"cal.json")}
        self.plan_path = self.root/"plan.json"
        self.plan_path.write_bytes(o.v.encode(self.plan))
        self.record = {"parent":"p","case":"p-bg180","depth":180,"review_candidate":True,
                       "selection_status":"outstanding","tool":"ivanka","kind":"overlay",
                       "formal_comparison_eligible":False,"source_commit":o.PROMOTION["source_commit"],
                       "artifact_sha256":o.PROMOTION["artifact_sha256"],"base_image_sha256":"c"*64,
                       "version_identity":"d"*64,"development_plan_path":str(self.plan_path),
                       "development_plan_sha256":o.v.digest(self.plan_path.read_bytes()),
                       "calibration_plan_sha256":"b"*64,"candidate_sha256":{"reads":"e"*64},
                       "input_sha256":"f"*64,"candidate_manifest_sha256":"1"*64,
                       "diagnostic_sha256":"2"*64,"terminal_sha256":"3"*64,
                       "evidence_root":str(self.root/"output"),"admission":{"pass":True,"output_sha256":"4"*64,
                                                                           "truths":["truth"]}}
        self.att = {**o.PROMOTION,"kind":"historical_signed_promotion",
                    "contemporaneous_build_receipt":False}

    def extend(self, records, specs=None, base=None):
        with patch.object(o,"replay_source",return_value={"records":records}), \
                patch.object(o,"artifact_attestation",return_value=self.att):
            return o.extend(self.base if base is None else base,self.root/"base.json","5"*64,
                            [self.spec] if specs is None else specs,
                            parent=self.root,original=self.root/"original.json")

    def test_only_outstanding_extended_and_no_formal_identity(self):
        out = self.extend([self.record])
        self.assertEqual(out["schema"],o.SCHEMA)
        self.assertEqual(out["rows"][:2],self.base["rows"][:2])
        self.assertEqual(out["counts"],{"original_witness":1,"replacement_witness":2,"outstanding":1})
        self.assertFalse(out["cohort_adopted"])
        self.assertFalse(out["p1_pass"])
        self.assertFalse(out["all_witnessed"])
        self.assertEqual(self.base["rows"][2]["status"],"outstanding")
        w=out["rows"][2]["replacement"]
        self.assertEqual(w["witness_kind"],o.KIND)
        self.assertEqual(w["overlay"]["artifact_sha256"],self.record["artifact_sha256"])
        self.assertFalse(w["formal_comparison_eligible"])
        self.assertNotIn("image_sha256",w)
        self.assertNotIn("case_sha256",w)
        self.assertEqual(w["plan_sha256"],self.record["calibration_plan_sha256"])

    def test_preserve_existing_and_reject_formal_relabel(self):
        for bad in ({**self.record,"parent":"original"},
                    {**self.record,"parent":"selected"},
                    {**self.record,"formal_comparison_eligible":True},
                    {**self.record,"kind":"image"},
                    {**self.record,"artifact_sha256":"0"*64},
                    {**self.record,"admission":{"pass":False}}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.extend([bad])

    def test_deterministic_minimum_depth_and_duplicate_conflict(self):
        lower={**self.record,"depth":120,"case":"p-bg120","diagnostic_sha256":"8"*64}
        out=self.extend([self.record,lower])
        self.assertEqual(out["rows"][2]["replacement"]["depth"],120)
        self.assertEqual(out,self.extend([lower,self.record]))
        self.assertEqual(self.extend([self.record,self.record]),self.extend([self.record]))
        with self.assertRaisesRegex(ValueError,"conflicting duplicate"):
            self.extend([self.record,{**self.record,"terminal_sha256":"9"*64}])
        with self.assertRaisesRegex(ValueError,"duplicate overlay proposal"):
            self.extend([self.record],[self.spec,self.spec])

    def test_source_spec_and_attestation_refuse_unreviewed(self):
        for bad in ({**self.spec,"proposal_path":"relative.json"},
                    {**self.spec,"proposal_sha256":"bad"},
                    {**self.spec,"unexpected":True}):
            with self.assertRaises(ValueError):
                o.spec_paths(bad)
        with self.assertRaisesRegex(ValueError,"lacks reviewed"):
            o.artifact_attestation(self.root,"0"*40,"0"*64)
        raw=b"fixture"
        promotion={**o.PROMOTION,"document_sha256":o.v.digest(raw)}
        with patch.object(o,"PROMOTION",promotion),patch.object(o,"signed_commit"), \
                patch.object(o.subprocess,"check_output",return_value=raw):
            with self.assertRaisesRegex(ValueError,"document differs"):
                o.artifact_attestation(self.root,promotion["source_commit"],promotion["artifact_sha256"])

    def test_signer_verified_not_just_successful_exit(self):
        for stderr in (b"",b"[GNUPG:] VALIDSIG "+"0".encode()*40+b" rest"):
            with patch.object(o.subprocess,"run",return_value=Mock(stderr=stderr)):
                with self.assertRaisesRegex(ValueError,"unexpected source attestation signer"):
                    o.signed_commit(self.root,o.PROMOTION["source_commit"])
        stderr=b"[GNUPG:] VALIDSIG "+o.branch_data.SIGNER.encode()+b" rest"
        with patch.object(o.subprocess,"run",return_value=Mock(stderr=stderr)):
            o.signed_commit(self.root,o.PROMOTION["source_commit"])

    def test_replay_refuses_mutated_proposal_and_base(self):
        stored={"schema":o.proposal.SCHEMA,"selection_sha256":"5"*64,
                "publication_request_sha256":"6"*64,"snapshot":{"commit":"7"*40}}
        with patch.object(o.v,"pinned",return_value=stored), \
                patch.object(o.proposal,"build",return_value={**stored,"changed":True}):
            with self.assertRaisesRegex(ValueError,"differs from independent replay"):
                o.replay_source(self.spec,self.root/"base","5"*64,self.root,None)
        with patch.object(o.v,"pinned",return_value={**self.base,"schema":o.SCHEMA}):
            with self.assertRaisesRegex(ValueError,"requires ordinary"):
                o.build(self.root/"base","5"*64,[self.spec],parent=self.root,original=None)

    def test_selection_rebuild_must_match_and_old_schema_stays(self):
        out=self.extend([self.record])
        with patch.object(s.inventory,"read_pinned",return_value=out), \
                patch.object(o,"build",return_value=out):
            self.assertEqual(s.selection("/selection","pin",self.root,None),out)
        with patch.object(s.inventory,"read_pinned",return_value=out), \
                patch.object(o,"build",return_value={**out,"counts":{}}):
            with self.assertRaisesRegex(ValueError,"differs from independent reconstruction"):
                s.selection("/selection","pin",self.root,None)

    def test_overlay_audit_matches_input_not_oci(self):
        w=self.extend([self.record])["rows"][2]["replacement"]
        chosen={"case":w["case"],"plan_sha256":w["plan_sha256"],
                "plan_path":w["calibration_plan_path"],"input_sha256":w["input_sha256"],
                "candidate_sha256":{**w["sha256"],"hidden-truth/haplotypes.fasta":"truth"},
                "candidate_manifest_sha256":w["candidate_manifest_sha256"],"candidate_root":str(self.root)}
        w={**w,"sha256":chosen["candidate_sha256"]}
        with patch.object(a.admission,"assess",return_value={"pass":True,"truths":w["truths"]}) as assess:
            out=a.verify_overlay_witness(chosen,w)
        self.assertEqual(out["witness_kind"],o.KIND)
        self.assertFalse(out["formal_comparison_eligible"])
        self.assertNotIn("image",out)
        assess.assert_called_once()
        for change in ({"input_sha256":"wrong"},{"plan_path":"/different"},{"case":"different"}):
            with self.assertRaisesRegex(ValueError,"exact input"):
                a.verify_overlay_witness({**chosen,**change},w)
        with patch.object(a.admission,"assess",return_value={"pass":False,"truths":w["truths"]}):
            with self.assertRaisesRegex(ValueError,"alignment differs"):
                a.verify_overlay_witness(chosen,w)

    def test_execution_never_credits_overlay_to_formal_rival(self):
        w=self.extend([self.record])["rows"][2]["replacement"]
        chosen={"case":w["case"],"plan_sha256":w["plan_sha256"],
                "candidate_sha256":w["sha256"],"candidate_manifest_sha256":w["candidate_manifest_sha256"],
                "plan_path":w["calibration_plan_path"],"candidate_root":str(self.root),
                "input_sha256":w["input_sha256"]}
        out=s.plan_tasks([{"parent":"p","status":"replacement_witness","replacement":w}],
                         {"p":chosen},{"iva":{"source":"s","image":"i"}},{})
        self.assertEqual(out["replacement_rival_completed"],[])
        self.assertEqual(out["counts"]["pending_replacement_rivals"],1)
        self.assertEqual(out["replacement_rival_pending_groups"][0]["cases"],[w["case"]])
