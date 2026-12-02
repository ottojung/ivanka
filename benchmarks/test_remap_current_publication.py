"""Regenerating base cohorts must fold immutable remap before monotonicity."""
import copy
import json
import tempfile
import unittest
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
