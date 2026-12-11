"""Regenerating base cohorts must fold immutable remap before monotonicity."""
import copy
import json
import tempfile
import unittest
import weakref
from pathlib import Path
from unittest.mock import patch

from assembler_bench import current_publish as pub, run_storage
from assembler_bench.current_mapping import catalog
from assembler_bench import remap_cohort_publication as remap


class CurrentPublicationTests(unittest.TestCase):
    def test_canonical_fold_precedes_monotone_on_regeneration(self):
        for compressed in (False, True):
            with self.subTest(compressed=compressed):
                self.check_canonical_fold(compressed)

    def check_canonical_fold(self, compressed):
        tool = pub.TOOL_ID
        run = {"cohort": "real", "id": "real", "images": {tool: pub.IMAGE_ID},
               "progress_schema": pub.PROGRESS_SCHEMA, "expected_sample_count": 1,
               "tools": [tool], "roster": [{"id": tool, "status": "pending"}],
               "samples": [{"alias": "R002", "score": {tool: None},
                            "seconds": {tool: None}}],
               "tool_progress": {tool: {"finished": 0}}}
        generated = {"runs": [run]}
        previous = copy.deepcopy(generated)
        measured = previous["runs"][0]
        measured["roster"][0]["status"] = "measured"
        measured["samples"][0]["score"][tool] = 900
        measured["samples"][0]["seconds"][tool] = 12
        measured["tool_progress"][tool]["finished"] = 1
        with self.assertRaisesRegex(ValueError, "reverted a measured remap"):
            pub.monotone(previous, generated)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = root / "data"
            data.mkdir()
            (data / "runs.json").write_text(json.dumps(previous))
            if compressed:
                run_storage.migrate(root)
            snapshot = run_storage.path(root)
            original = snapshot.read_bytes()
            (data / "assembler-evidence.json").write_text('{"assemblers": []}')
            (data / "mapping-diagnostics.json").write_text(
                json.dumps({"metric_catalog": catalog()}))
            (root / "run_manifest.json").write_text('{}')
            attestation = root / "attestation.json"
            attestation.write_text('{}')
            with (patch.object(pub, "current", return_value=generated),
                  patch("assembler_bench.current_validation_v2.check_current"),
                  patch.object(pub, "merge_evidence", return_value=(generated, [])),
                  patch.object(remap, "prepare_remap_report",
                               return_value=(previous, {"case_count": 1})) as fold):
                changed = pub.update(root, root, root, root, root, attestation,
                                     {}, root, root, remap_root=root,
                                     remap_registry=attestation)
            self.assertFalse(changed)
            fold.assert_called_once_with(report=generated, root=root,
                                         registry=attestation, public_evidence={"assemblers": []})
            self.assertEqual(run_storage.read(root), previous)
            self.assertEqual(snapshot.read_bytes(), original)
            self.assertEqual(run_storage.path(root), snapshot)

    def test_bounded_json_comparison_matches_canonical_encoding(self):
        values = [None, True, 1, 1.0, 0.0, -0.0, float("nan"),
                  "é", "\u00e9", [1, 2], (1, 2), {"x":1,"y":[0]},
                  {"y":[0],"x":1}, {1:"one"}, {"1":"one"}]
        for left in values:
            for right in values:
                def wrap(value):
                    return {"runs": [{"samples": [{"metric": value}]}]}
                a, b = wrap(left), wrap(right)
                expected = json.dumps(a,sort_keys=True,separators=(",",":")) == json.dumps(
                    b,sort_keys=True,separators=(",",":"))
                self.assertEqual(pub._same_json(a,b), expected)
                self.assertEqual(pub._same_json(left,right),
                    json.dumps(left,sort_keys=True,separators=(",",":")) ==
                    json.dumps(right,sort_keys=True,separators=(",",":")))
        report = {"runs": [{"samples": [{"score": n} for n in range(50)]}]}
        original = json.dumps
        def bounded(value, **kwargs):
            self.assertNotIn("runs", value if isinstance(value, dict) else {})
            return original(value, **kwargs)
        with patch.object(pub.json, "dumps", new=bounded):
            self.assertTrue(pub._same_json(report, copy.deepcopy(report)))
            changed = copy.deepcopy(report)
            changed["runs"][0]["samples"][-1]["score"] = -1
            self.assertFalse(pub._same_json(report, changed))

    def test_predecessor_comparison_releases_report_and_preserves_json_identity(self):
        class TrackedReport(dict):
            pass

        generated = {"runs": [{"cohort": "real", "progress_schema": pub.PROGRESS_SCHEMA}],
                     "metric": 1.0}
        refs = []

        def predecessor(site):
            old = TrackedReport(copy.deepcopy(generated), published_at="old")
            old["metric"] = 1
            refs.append(weakref.ref(old))
            return old

        with (patch.object(run_storage, "read", new=predecessor),
              patch.object(pub, "monotone") as check):
            self.assertFalse(pub._check_predecessor(None, generated, migrate=False))
            self.assertEqual(check.call_count, 1)
            # A Mock records its arguments, so release that test-only reference.
            check.reset_mock()
            self.assertIsNone(refs[-1]())
            generated["metric"] = 1
            self.assertTrue(pub._check_predecessor(None, generated, migrate=False))
            check.reset_mock()
            self.assertIsNone(refs[-1]())

    def test_changed_report_releases_objects_and_validates_before_replacing(self):
        for reject in (True, False):
            with self.subTest(reject=reject):
                self.check_changed_report(reject)

    def check_changed_report(self, reject):
        class Tracked(dict):
            pass

        run = {"id": "real", "cohort": "real", "progress_schema": pub.PROGRESS_SCHEMA,
               "sample_count": 1, "expected_sample_count": 1, "tools": [],
               "images": {}, "roster": [], "samples": [{"alias": "R002"}],
               "tool_progress": {}}
        previous = {"runs": [run], "title": "before"}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = root / "data"
            data.mkdir()
            (data / "runs.json").write_text(json.dumps(previous))
            (data / "assembler-evidence.json").write_text(
                json.dumps({"assemblers": [{"id": pub.TOOL_ID, "cases": [{"canonical_alias": "R002"}]}]}))
            (data / "mapping-diagnostics.json").write_text('{}')
            (root / "run_manifest.json").write_text('{}')
            attestation = root / "attestation.json"
            attestation.write_text('{}')
            original = {p.name:p.read_bytes() for p in data.iterdir()}
            refs = []

            def tracked_report(title):
                row = Tracked(alias="R002")
                tracked_run = Tracked(copy.deepcopy(run), samples=[row])
                result = Tracked(runs=[tracked_run], title=title)
                refs.extend(weakref.ref(obj) for obj in (result, tracked_run, row))
                return result

            def make_report(*args, **kwargs):
                return tracked_report("after")

            def merge(report, evidence):
                # Use an independent tree, as the real scrub/merge does.
                for item in evidence["assemblers"]:
                    refs.append(weakref.ref(item))
                    refs.extend(weakref.ref(case) for case in item["cases"])
                return tracked_report(report["title"]), []

            loads = json.loads

            def tracked_loads(data, **kwargs):
                return loads(data, object_hook=Tracked, **kwargs)

            def stage_writer(site, public, neutral):
                run_storage.write_bytes(site, json.dumps(public).encode())
                (site / "data/live-fork-attestation.json").write_text('{}')

            def validate(stage):
                self.assertTrue(refs)
                self.assertTrue(all(ref() is None for ref in refs))
                self.assertEqual(run_storage.read(stage)["title"], "after")
                self.assertEqual({p.name:p.read_bytes() for p in data.iterdir()}, original)
                if reject:
                    raise ValueError("staged validation rejected")

            with (patch.object(pub, "current", new=make_report),
                  patch("assembler_bench.current_validation_v2.check_current", new=lambda report: None),
                  patch.object(pub.json, "loads", new=tracked_loads),
                  patch.object(pub, "merge_evidence", new=merge),
                  patch.object(pub, "write", new=stage_writer),
                  patch.object(pub, "validate_public_site", new=validate)):
                if reject:
                    with self.assertRaisesRegex(ValueError, "staged validation rejected"):
                        pub.update(root, root, root, root, root, attestation, {}, root, root)
                else:
                    self.assertTrue(pub.update(root, root, root, root, root, attestation, {}, root, root))
            if reject:
                self.assertEqual({p.name:p.read_bytes() for p in data.iterdir()}, original)
            else:
                self.assertEqual(run_storage.read(root)["title"], "after")
                self.assertTrue((data / "live-fork-attestation.json").is_file())
