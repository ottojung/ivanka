"""Regression for the frozen remap image during public regeneration."""
import copy
import json
import unittest
from pathlib import Path

from assembler_bench.public_view import merge_evidence
from assembler_bench.remap_runner import IMAGE_ID, TOOL_ID


class RemapPublisherImagePinTests(unittest.TestCase):
    def test_regeneration_preserves_remap_image_in_all_cohorts(self):
        data = Path(__file__).resolve().parents[1] / "site/bench/data"
        prior = json.loads((data / "runs.json").read_bytes())
        evidence = json.loads((data / "assembler-evidence.json").read_bytes())
        # Model a fresh original-seven report lacking the separate remap pin.
        report = copy.deepcopy(prior)
        for run in report["runs"]:
            run["images"].pop(TOOL_ID, None)
        generated, _ = merge_evidence(report, evidence)
        for run in generated["runs"]:
            self.assertEqual(run["images"][TOOL_ID], IMAGE_ID)
        broken = copy.deepcopy(evidence)
        next(x for x in broken["assemblers"] if x["id"] == TOOL_ID)[
            "image_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "remap image/source identity"):
            merge_evidence(report, broken)


if __name__ == "__main__":
    unittest.main()
