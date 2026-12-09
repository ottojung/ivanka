"""Reuse of measured image identity is distinct from a build claim."""
import argparse
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks.expanded import p1_bounded_pilot_runner as runner
from benchmarks.expanded import retained_integrated_image as reuse


class ReuseTests(unittest.TestCase):
    def test_measured_identity(self):
        source, image = "a"*40, "b"*64
        version = {"tool": "ivanka", "kind": "image", "source_commit": source,
                   "identity": image, "container_image_id": image,
                   "cases": [{"outcome": "success"}, {"outcome": "failure"},
                             {"outcome": "success", "input_variant": "c"}]}
        with patch.object(reuse.branch_data, "read_local_commit", return_value=b"data"), \
                patch.object(reuse.branch_data, "unpack", return_value={
                    "assembler-evidence.json": json.dumps({"image_versions": [version]}).encode()}):
            self.assertEqual(reuse.measured_version("/repo", "c"*40, source, image), 1)
            with self.assertRaisesRegex(ValueError, "not in signed"):
                reuse.measured_version("/repo", "c"*40, "d"*40, image)
            with self.assertRaisesRegex(ValueError, "not in signed"):
                reuse.measured_version("/repo", "c"*40, source, "e"*64)
            version["cases"] = [{"outcome": "failure"}]
        with patch.object(reuse.branch_data, "read_local_commit", return_value=b"data"), \
                patch.object(reuse.branch_data, "unpack", return_value={
                    "assembler-evidence.json": json.dumps({"image_versions": [version]}).encode()}):
            with self.assertRaisesRegex(ValueError, "no successful original"):
                reuse.measured_version("/repo", "c"*40, source, image)

    def test_record_exact_identity_and_no_build_claim(self):
        source, image = "a"*40, "b"*64
        doc = {"schema": reuse.SCHEMA, "snapshot_repository": "/repo",
               "snapshot": "d"*40, "source_commit": source, "image": image,
               "previous_successful_original_observations": 12,
               "binary_sha256": "c"*64, "role": "test",
               "added_layer_digest": "sha256:"+"e"*64,
               "build_executed": False, "qualification_claim": False}
        with tempfile.TemporaryDirectory() as d, patch.object(reuse, "measured_version", return_value=12):
            path = Path(d)/"record.json"
            def save(x):
                path.write_text(json.dumps(x))
                return hashlib.sha256(path.read_bytes()).hexdigest()
            pin = save(doc)
            actual, row = reuse.load(path, pin, source, image)
            self.assertEqual(actual, doc)
            self.assertEqual(row["portable_binary_sha256"], "c"*64)
            with self.assertRaisesRegex(ValueError, "digest differs"):
                reuse.load(path, "f"*64, source, image)
            with self.assertRaisesRegex(ValueError, "identity differs"):
                reuse.load(path, pin, "f"*40, image)
            for field, bad in (("build_executed", True), ("qualification_claim", True),
                               ("schema", "legacy-receipt")):
                pin = save({**doc, field: bad})
                with self.assertRaisesRegex(ValueError, "identity differs"):
                    reuse.load(path, pin, source, image)
            pin = save({**doc, "previous_successful_original_observations": 13})
            with self.assertRaisesRegex(ValueError, "count differs"):
                reuse.load(path, pin, source, image)

    def test_retained_image_uses_canonical_roster_not_legacy_subset(self):
        args = argparse.Namespace(commit="a"*40, retained_image_evidence=Path("/record"))
        with patch.object(runner, "release_case_manifest", return_value=("canonical", "pin")) as canonical:
            self.assertEqual(runner.request_case_manifest(args), ("canonical", "pin"))
            canonical.assert_called_once_with(args)
        self.assertEqual(runner.physical_spec_pin(args), runner.RELEASE_PHYSICAL_SPEC_SHA256)
        args.retained_image_evidence = None
        with patch.object(runner, "load_case_manifest", return_value=("legacy", "pin")) as legacy:
            self.assertEqual(runner.request_case_manifest(args), ("legacy", "pin"))
            legacy.assert_called_once()
        self.assertEqual(runner.physical_spec_pin(args), runner.PINS_V2["physical_spec"])


if __name__ == "__main__":
    unittest.main()
