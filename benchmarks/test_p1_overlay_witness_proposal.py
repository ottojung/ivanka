import copy
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from benchmarks.expanded import p1_overlay_witness_proposal as p


class ProposalTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.parent = "hcv_hiv_15pct-s002"
        self.case = self.parent+"-bg180"
        self.old = {p.TRUTH:"a"*64, "reads/R1.fastq.gz":"b"*64, "reads/R2.fastq.gz":"c"*64}
        self.hashes = {p.TRUTH:"a"*64, "reads/R1.fastq.gz":"d"*64, "reads/R2.fastq.gz":"e"*64}
        self.rows = {self.parent:{"status":"outstanding", "parent_sha256":self.old}}
        self.plan = {"case":self.case, "source_commit":"1"*40, "artifact_sha256":"2"*64,
                     "base_image":"3"*64, "calibration_plan_sha256":"4"*64,
                     "evidence_root":str(self.root/"evidence")}
        self.folder = Path(self.plan["evidence_root"])
        (self.folder/"outputs").mkdir(parents=True)
        self.item = {"path":str(self.root/"plan.json"),
                     "sha256":self.write(self.root/"plan.json", self.plan)}
        self.entry = {"parent_id":self.parent, "case_id":self.case,
                      "candidate_sha256":self.hashes, "parent_sha256":self.old,
                      "candidate_manifest_sha256":"5"*64, "background_target_x":180}
        self.prepared = {"calibration":{"plan_sha256":"4"*64, "cases":{self.case:self.entry}}}
        prepared_pin = self.write(self.folder/"prepared.json", self.prepared)
        self.outputs = {"conseq.csv":"6"*64, "timing.json":"7"*64}
        self.raw = {"prepared_sha256":prepared_pin, "output_sha256":self.outputs}
        diag_pin = self.write(self.folder/"diagnostic.json", self.raw)
        self.admission = {"method":p.admission.METHOD, "truth_panel":[{"length":100, "truth_sha256":"a"*64}],
                          "truth_file_sha256":"a"*64, "output_sha256":"6"*64, "pass":True}
        self.registry = SimpleNamespace(cases={self.parent:copy.deepcopy(self.admission)})
        self.result = {"parent_id":self.parent, "case":self.case, "source_commit":"1"*40,
                       "artifact_sha256":"2"*64, "plan_sha256":self.item["sha256"],
                       "diagnostic_sha256":diag_pin, "calibration_plan_sha256":"4"*64,
                       "manifest_sha256":"5"*64, "input_sha256":p.input_fingerprint(self.hashes),
                       "qualification_claim":False, "canonical_admission_witness":False,
                       "admission":self.admission}
        self.aliases = {self.parent:("H163",None,None)}
        fingerprint = self.result["input_sha256"]
        self.version = {"tool":"ivanka", "kind":"overlay", "preferred":False, "source_commit":"1"*40,
                        "container_image_id":"3"*64, "artifact_sha256":"2"*64,
                        "identity":p.v.digest(p.v.encode(["3"*64,"2"*64])),
                        "cases":[{"evidence_sha256":diag_pin, "input_sha256":fingerprint,
                                  "canonical_alias":"H163-"+fingerprint[:16],
                                  "input_variant":fingerprint, "cohort":"synthetic","outcome":"success"}]}
        self.seal = {"schema":"ivanka.retention.terminal.v1","sealed":True,"development_only":True,
                     "qualification_claim":False,
                     "source_hashes":{**self.outputs,"plan_sha256":self.item["sha256"],"diagnostic_sha256":diag_pin},
                     "metrics":{"outputs":{k:{"sha256":x} for k,x in self.outputs.items()}}}
        self.seal_write()

    def write(self, path, obj):
        path.write_bytes(p.v.encode(obj))
        return p.v.digest(path.read_bytes())

    def seal_write(self):
        path = self.folder/"outputs"/"terminal_evidence.json"
        pin = self.write(path, self.seal)
        path.with_suffix(".json.sha256").write_text(pin+"\n")

    def replay(self, versions=None):
        with patch.object(p.diagnostic, "verify", return_value=self.result) as verify:
            result = p.replay(self.item, [self.version] if versions is None else versions,
                              self.aliases, self.rows, self.registry)
        verify.assert_called_once_with(Path(self.item["path"]), self.item["sha256"])
        return result

    def test_review_only_binds_overlay_identity(self):
        row = self.replay()
        self.assertTrue(row["review_candidate"])
        self.assertFalse(row["formal_comparison_eligible"])
        self.assertEqual(row["version_identity"], self.version["identity"])
        self.assertEqual(row["base_image_sha256"], self.plan["base_image"])
        self.assertEqual(row["artifact_sha256"], self.plan["artifact_sha256"])
        self.assertNotIn("image_sha256", row)
        self.assertNotIn("case_sha256", row)
        self.rows[self.parent]["status"] = "replacement_witness"
        self.assertFalse(self.replay()["review_candidate"])

    def test_alternate_source_is_bound_to_exact_diagnostic(self):
        merged=copy.deepcopy(self.version)
        merged["source_commit"]="a"*40
        merged["cases"][0]["source_commit"]=self.plan["source_commit"]
        self.assertTrue(self.replay([merged])["review_candidate"])
        merged["cases"][0]["source_commit"]="b"*40
        with self.assertRaisesRegex(ValueError,"published overlay input"):
            self.replay([merged])

    def test_failed_thresholds_do_not_propose(self):
        self.admission["pass"] = False
        self.assertFalse(self.replay()["review_candidate"])

    def test_publication_drift_refused(self):
        for field in ("source_commit","artifact_sha256","container_image_id","kind","preferred"):
            with self.subTest(field=field):
                bad = copy.deepcopy(self.version)
                bad[field] = "wrong"
                with self.assertRaises(ValueError):
                    self.replay([bad])
        for field in ("evidence_sha256","input_sha256","input_variant","canonical_alias","outcome"):
            with self.subTest(field=field):
                bad = copy.deepcopy(self.version)
                bad["cases"][0][field] = "wrong"
                with self.assertRaises(ValueError):
                    self.replay([bad])
        with self.assertRaises(ValueError):
            self.replay([])
        with self.assertRaises(ValueError):
            self.replay([self.version,self.version])

    def test_seal_drift_refused_even_if_resigned_locally(self):
        self.seal["source_hashes"]["diagnostic_sha256"] = "9"*64
        self.seal_write()
        with self.assertRaisesRegex(ValueError,"terminal seal does not bind"):
            self.replay()

    def test_parent_or_truth_drift_refused(self):
        self.rows[self.parent]["parent_sha256"] = {**self.old,p.TRUTH:"9"*64}
        with self.assertRaisesRegex(ValueError,"does not bind selected parent"):
            self.replay()
        self.rows[self.parent]["parent_sha256"] = self.old
        self.admission["truth_panel"] = []
        with self.assertRaisesRegex(ValueError,"covered admission identity"):
            self.replay()

    def test_registration_and_archived_campaign(self):
        root = self.root/"registry"
        (root/"requests").mkdir(parents=True)
        (root/"source-specs").mkdir()
        path = self.root/"campaign.json"
        pin = self.write(path, {"schema":p.CAMPAIGN,"plans":[self.item]})
        request = {"schema":p.v.REQUEST,"kind":"overlay","preferred":False,
                   "path":str(path),"sha256":pin}
        data = p.v.encode(request)
        request_pin = p.v.digest(data)
        (root/"requests"/(request_pin+".json")).write_bytes(data)
        self.assertEqual(p.registered_plans(root, request_pin), ([self.item],pin))
        path.rename(root/"source-specs"/(pin+".json"))
        self.assertEqual(p.registered_plans(root, request_pin), ([self.item],pin))
        # A present corrupt source cannot fall back to a valid archive.
        path.write_text("{}")
        with self.assertRaises(ValueError):
            p.registered_plans(root, request_pin)

    def test_frozen_base_preserves_original_assembler_identity(self):
        roster = {t: "3"*64 for t in p.frozen.ROSTER}
        row = {"image_sha256":"3"*64, "baseline_commit":p.frozen.BASELINE,
               "source_commit":"4"*40, "assembler_sha256":"5"*64}
        doc = {"baseline_commit":p.frozen.BASELINE,
               "images":{t:row.copy() for t in roster}}
        with patch.object(p.v,"pinned",side_effect=[roster,doc]):
            base = p.frozen_base()
        self.assertEqual(base["image_sha256"], "3"*64)
        self.assertEqual(base["installed_assembler_sha256_before_overlay"], "5"*64)
        self.assertEqual(base["micall_source_commit"], "4"*40)
        doc["images"]["ivanka"]["image_sha256"] = "8"*64
        with patch.object(p.v,"pinned",side_effect=[roster,doc]):
            with self.assertRaisesRegex(ValueError,"frozen base attestation differs"):
                p.frozen_base()

    def test_proposal_counts_parents_not_attempts(self):
        rows = [{"parent":f"p{i}", "status":"outstanding" if i < 2 else "original_witness"}
                for i in range(464)]
        doc = {"rows":rows,"parent_cohort_sha256":p.selected.calibration.PARENT,
               "original_admission_sha256":"f"*64}
        proposals = [{"parent":"p0","review_candidate":True,"diagnostic_sha256":"1"*64,
                      "base_image_sha256":"3"*64},
                     {"parent":"p0","review_candidate":True,"diagnostic_sha256":"2"*64,
                      "base_image_sha256":"3"*64}]
        with patch.object(p.v,"pinned",return_value={"schema":p.selected.inventory.SCHEMA}), \
                patch.object(p.selected,"selection",return_value=doc), \
                patch.object(p.admission,"AdmissionRegistry"), \
                patch.object(p,"registered_plans",return_value=([{},{}],"b"*64)), \
                patch.object(p.triage,"verified_snapshot",return_value=([],{})), \
                patch.object(p.v,"canonical",return_value={}), \
                patch.object(p,"frozen_base",return_value={"image_sha256":"3"*64}), \
                patch.object(p,"replay",side_effect=proposals):
            out = p.build(selection_path=None,selection_pin="c"*64,original=None,parent=None,
                          registry=None,request_pin="d"*64,snapshot_commit="e"*40)
        self.assertEqual(out["review_candidate_parents"],["p0"])
        self.assertEqual(out["outstanding_if_approved"],["p1"])
        for flag in ("cohort_adopted","qualification_claim","execution_authority",
                     "canonical_admission_witness"):
            self.assertIs(out[flag],False)
