"""Private inspection does not transfer candidate measurements or work facts."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from benchmarks import work_candidate_inspection as inspection
from benchmarks.test_work_evidence import VERSION, SCHEMA, SNAPSHOT
from benchmarks.test_workplan import good_panel


def metric(sample, tool, name, value, evidence="/fixture/retained.json"):
    return {"kind": "metric", "sample": sample, "tool": tool, "metric": name,
            "value": value, "evidence": evidence}


class CandidateInspectionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def bundle(self, name, records, **binding):
        root = self.root / name
        root.mkdir()
        (root / "current.json").write_text(json.dumps({
            "schema": SCHEMA, "snapshot": "0" * 40, "identity": VERSION["identity"],
            "source": VERSION["source_commit"], "records": records, **binding}))
        return root

    def test_rival_filter_does_not_transfer_facts_noise_or_mixed_batches(self):
        rival = metric("p", "iva", "likelihood", "20")
        resolution = {"kind": "resolution", "sample": "s", "tool": "iva"}
        batch = {"kind": "resolution_batch", "members": [{"tool": "iva"}]}
        mixed = {"kind": "resolution_batch", "members": [{"tool": "iva"}, {"tool": "ivanka"}]}
        own = metric("p", "ivanka", "likelihood", "11")
        doc = {"records": [rival, own, resolution, batch, mixed,
                            {"kind": "fact"}, {"kind": "tag_baseline"}, {"kind": "repeat_noise"}]}
        self.assertEqual(inspection.rival_records(doc), [rival, resolution, batch])

    def test_readback_reuses_exact_candidate_and_deduplicates_equal_report(self):
        rival = metric("p", "iva", "likelihood", "20")
        old_candidate = metric("p", "ivanka", "likelihood", "10")
        fresh = metric("s", "ivanka", "likelihood", "10")
        unrelated = metric("s", "ivanka", "likelihood", "99")
        rr = self.bundle("rivals", [rival, unrelated, {"kind": "fact"}],
                         identity="9"*64, source="9"*40)
        cr = self.bundle("candidate", [rival, old_candidate])
        report = self.root / "report.json"
        report.write_text("{}")
        before = [(r / "current.json").read_bytes() for r in (rr, cr)]
        kwargs = {"snapshot": SNAPSHOT, "identity": VERSION["identity"], "rival_root": rr,
                  "candidate_root": cr, "reports": [report], "aligner_sha": "a"*64,
                  "aligner_version": "test", "out": self.root / "out"}
        with patch.object(inspection, "revalidate_records") as verify, \
                patch.object(inspection, "records", return_value=[
                    {**old_candidate, "evidence": str(report)}, fresh]), \
                patch.object(inspection, "panel_from_snapshot", return_value=good_panel()):
            result = inspection.prepare({}, {"image_versions": [VERSION]}, {}, **kwargs)
        self.assertEqual(verify.call_args.args[1], [rival, old_candidate])
        self.assertEqual(verify.call_args.kwargs["version"], VERSION)
        doc = inspection.read_bundle(kwargs["out"])
        self.assertEqual(doc["records"], [rival, old_candidate, fresh])
        self.assertEqual(result["candidate_record_count"], 2)
        self.assertEqual(result["new_candidate_records"], 1)
        self.assertEqual(result["ignored_rival_bundle_records"], 2)
        self.assertTrue(result["inspection_only"])
        self.assertFalse(result["qualification_claim"])
        self.assertEqual(before, [(r / "current.json").read_bytes() for r in (rr, cr)])

    def test_rival_report_is_validated_against_its_own_frozen_image(self):
        rival_version = {"tool": "megahit", "kind": "image", "identity": "e"*64,
                         "container_image_id": "e"*64, "source_commit": "f"*40}
        rr = self.bundle("rivals", [], identity="9"*64, source="9"*40)
        cr = self.bundle("candidate", [])
        report = self.root / "report.json"
        report.write_text(json.dumps({"binding": {
            "tool": "megahit", "identity": "e"*64, "source_commit": "f"*40}}))
        kwargs = {"snapshot": SNAPSHOT, "identity": VERSION["identity"], "rival_root": rr,
                  "candidate_root": cr, "reports": [report], "aligner_sha": "a"*64,
                  "aligner_version": "test", "out": self.root / "out"}
        evidence = {"image_versions": [VERSION, rival_version]}
        with patch.object(inspection, "revalidate_records"), \
                patch.object(inspection, "records", return_value=[]) as rec, \
                patch.object(inspection, "panel_from_snapshot", return_value=good_panel()):
            inspection.prepare({}, evidence, {}, **kwargs)
        self.assertEqual(rec.call_args.args[0], rival_version)
        bad = self.root / "bad.json"
        bad.write_text(json.dumps({"binding": {
            "tool": "megahit", "identity": VERSION["identity"],
            "source_commit": VERSION["source_commit"]}}))
        with patch.object(inspection, "revalidate_records"), \
                patch.object(inspection, "panel_from_snapshot", return_value=good_panel()), \
                self.assertRaisesRegex(ValueError, "no unique signed version"):
            inspection.prepare({}, evidence, {}, **{**kwargs, "reports": [bad],
                                                    "out": self.root / "out2"})

    def test_preserve_candidate_counter_absence_only_on_exact_identity(self):
        own = {"kind": "resolution_batch", "metric": "retired_instructions",
               "members": [{"tool": "ivanka", "sample": "p"}]}
        mixed = {**own, "members": own["members"] + [{"tool": "iva", "sample": "p"}]}
        rival = {**own, "members": [{"tool": "iva", "sample": "p"}]}
        root = self.bundle("candidate-absence", [own, mixed, rival])
        doc = inspection.read_bundle(root)
        self.assertEqual(inspection.candidate_records(doc, VERSION), [own])
        self.assertEqual(inspection.rival_records(doc), [rival])
        with self.assertRaisesRegex(ValueError, "another image or source"):
            inspection.candidate_records(doc, {**VERSION, "identity": "9"*64})

    def test_wrong_identity_and_conflicting_measurements_refused(self):
        prior = metric("p", "ivanka", "likelihood", "10")
        rr = self.bundle("rivals", [])
        cr = self.bundle("wrong", [prior], source="9"*40)
        kwargs = {"snapshot": SNAPSHOT, "identity": VERSION["identity"], "rival_root": rr,
                  "candidate_root": cr, "aligner_sha": "a"*64,
                  "aligner_version": "test", "out": self.root / "out"}
        with self.assertRaisesRegex(ValueError, "another image or source"):
            inspection.prepare({}, {"image_versions": [VERSION]}, {}, **kwargs)
        cr = self.bundle("right", [prior])
        report = self.root / "report.json"
        report.write_text("{}")
        with patch.object(inspection, "revalidate_records"), \
                patch.object(inspection, "panel_from_snapshot", return_value=good_panel()), \
                patch.object(inspection, "records", return_value=[{**prior, "value": "99"}]):
            with self.assertRaisesRegex(ValueError, "conflicting existing metric"):
                inspection.prepare({}, {"image_versions": [VERSION]}, {}, **{
                    **kwargs, "candidate_root": cr, "reports": [report]})
        self.assertFalse(kwargs["out"].exists())

    def test_adopted_cohort_panel_drops_superseded_batch_members_before_revalidation(self):
        panel = good_panel()
        replaced = panel.rows[0].id
        kept_sample = panel.rows[1].id
        batch = {"kind": "resolution_batch", "metric": "peak_ram", "reason": "historical_unrecoverable",
                 "evidence": "/fixture/ram.json",
                 "members": [{"sample": replaced, "tool": "iva"},
                             {"sample": kept_sample, "tool": "iva"}]}
        rr = self.bundle("rivals", [batch])
        kwargs = {"snapshot": SNAPSHOT, "identity": VERSION["identity"], "rival_root": rr,
                  "aligner_sha": "a"*64, "aligner_version": "test", "out": self.root / "out"}
        with patch.object(inspection, "revalidate_records") as verify, \
                patch.object(inspection, "read_cohort", return_value={replaced: "f"*64}), \
                patch.object(inspection, "load_bundle", return_value=(set(), {}, {}, panel, None)), \
                patch.object(inspection, "panel_from_snapshot", return_value=panel) as build:
            result = inspection.prepare({}, {"image_versions": [VERSION]}, {}, **kwargs)
        self.assertEqual(build.call_args.args[3], {replaced: "f"*64})
        self.assertEqual(verify.call_args.kwargs["cohort"], {replaced: "f"*64})
        self.assertIs(verify.call_args.kwargs["panel"], panel)
        reused = verify.call_args.args[1]
        self.assertEqual([m["sample"] for m in reused[0]["members"]], [kept_sample])
        self.assertEqual(result["superseded_records"],
                         {"metric_records": 0, "resolution_records": 0, "batch_members": 1})
        self.assertEqual(result["cohort_replaced_parents"], 1)


if __name__ == "__main__":
    unittest.main()
