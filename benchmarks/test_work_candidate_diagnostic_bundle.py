"""Same-candidate append proposals preserve evidence and checkout-independent paths."""
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from benchmarks import work_candidate_diagnostic_bundle as bundle
from benchmarks.test_work_evidence import BINDING, SCHEMA, SNAPSHOT, VERSION
from benchmarks.test_qualification_dsl import panel, row
from benchmarks.test_workplan import good_arms


class CandidateDiagnosticBundle(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.existing = self.root / "existing"
        self.existing.mkdir()
        self.current = self.existing / "current.json"
        self.old_records = [
            {"kind": "fact", "name": "synthetic_admitted", "verified": True,
             "evidence": "admission-check"},
            {"kind": "metric", "tool": "iva", "sample": "p", "metric": "likelihood",
             "value": "20", "evidence": "/retained/rival.json"},
            {"kind": "repeat_noise", "axis": "ram", "sample": "p", "span": 10,
             "evidence": "repeat-check"},
            {"kind": "tag_baseline", "tag": "v0.1.0-alpha.8", "evidence": "tag-check"},
        ]
        self.old = {"schema": SCHEMA, **BINDING, "records": self.old_records}
        self.current.write_text(json.dumps(self.old))
        arms = good_arms()
        del arms["ivanka"]["metrics"]["likelihood"]
        self.panel = panel(physical=("p",), synthetic=("s",),
                           rows=(row("p", arms), row("s", good_arms())))
        self.report = self.root / "report.json"
        self.report.write_text('{}')
        self.metric = {"kind": "metric", "tool": "ivanka", "sample": "p", "metric": "likelihood",
                       "value": "10", "evidence": str(self.report)}
        self.kwargs = dict(snapshot=SNAPSHOT, identity=VERSION["identity"],
                           existing_root=self.existing, reports=[Path(os.path.relpath(self.report))],
                           aligner_sha="a"*64, aligner_version="test", out=self.root / "out")

    def prepare(self, **changes):
        with patch.object(bundle, "panel_from_snapshot", return_value=self.panel), \
                patch.object(bundle, "records", return_value=[self.metric]) as reader:
            result = bundle.prepare({}, {"image_versions": [VERSION]}, **(self.kwargs | changes))
        return result, reader

    def test_additive_and_absolute_path(self):
        original = self.current.read_bytes()
        report, reader = self.prepare(reports=[self.report, Path(os.path.relpath(self.report))])
        reader.assert_called_once_with(VERSION, {}, str(self.report),
                                       aligner_sha="a"*64, aligner_version="test")
        proposed = self.kwargs["out"] / "current.json"
        self.assertEqual(json.loads(proposed.read_bytes()),
                         {**self.old, "records": self.old_records + [self.metric]})
        self.assertEqual(report["new_metrics"], {"likelihood": 1})
        self.assertEqual(report["pending_before"] - report["pending_after"], 1)
        self.assertEqual(report["report_count"], 1)
        self.assertEqual(report["existing_sha256"], hashlib.sha256(original).hexdigest())
        self.assertEqual(report["proposal_sha256"], hashlib.sha256(proposed.read_bytes()).hexdigest())
        self.assertFalse(report["qualification_claim"])
        self.assertEqual(self.current.read_bytes(), original)
        self.assertEqual(json.loads((self.kwargs["out"] / "readback.json").read_bytes()), report)

    def test_duplicate_and_conflict(self):
        old = {**self.old, "records": self.old_records + [self.metric]}
        self.current.write_text(json.dumps(old))
        report, _ = self.prepare()
        self.assertEqual(report["new_metrics"], {})
        self.assertEqual(report["record_count"], len(old["records"]))
        self.metric = {**self.metric, "value": "11"}
        with self.assertRaisesRegex(ValueError, "conflicting existing metric"):
            self.prepare(out=self.root / "conflict")
        self.assertFalse((self.root / "conflict").exists())

    def test_stale_and_resolution_conflict(self):
        with self.assertRaisesRegex(ValueError, "stale or incompatible"):
            self.prepare(snapshot="9"*40)
        old = {**self.old, "records": self.old_records + [
            {"kind": "resolution", "sample": "p", "tool": "ivanka", "metric": "likelihood",
             "reason": "historical_unrecoverable", "evidence": "/retained/absence.json"}]}
        self.current.write_text(json.dumps(old))
        with self.assertRaisesRegex(ValueError, "conflicts with existing resolution"):
            self.prepare()

    def test_concurrent_change_never_produces_readback(self):
        def mutate(*args, **kwargs):
            self.current.write_text(json.dumps({**self.old, "note": "other agent"}))
            return [self.metric]
        with patch.object(bundle, "panel_from_snapshot", return_value=self.panel), \
                patch.object(bundle, "records", side_effect=mutate):
            with self.assertRaisesRegex(ValueError, "changed during preparation"):
                bundle.prepare({}, {"image_versions": [VERSION]}, **self.kwargs)
        self.assertFalse((self.kwargs["out"] / "readback.json").exists())
        self.assertEqual(json.loads(self.current.read_bytes())["note"], "other agent")


if __name__ == "__main__":
    unittest.main()
