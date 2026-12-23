"""A later PX attempt under the same receipt name does not change a pinned entry."""
import json
from pathlib import Path
import tempfile
import unittest

from benchmarks.assembler_bench import uncovered_extended_registry as reg
from benchmarks.assembler_bench.current_exact import sha
from benchmarks.assembler_bench.uncovered_extended import token
from benchmarks.uncovered_consensus import METHOD, LOW_COVERAGE_METHOD

IMAGE, READS, COVERED = "a" * 64, {"R1": "b" * 64, "R2": "c" * 64}, "d" * 64


def _setup(tmp, receipt):
    root = tmp / "px"
    (root / "receipts").mkdir(parents=True)
    (root / "receipts" / "idba-ud-synthetic-PX-H285.json").write_text(json.dumps(receipt))
    source = {"cohort": "synthetic", "alias": "H285", "tool": "idba-ud",
              "image_sha256": IMAGE, "reads": READS, "covered_sha256": COVERED,
              "receipt_file_sha256": "e" * 64}
    rescore = {"covered": {"score": 1.0}, "uncovered": {"output_sha256": "f" * 64}}
    path = tmp / "registry.json"
    path.write_text(json.dumps({"schema": reg.SCHEMA, "method": METHOD,
                                "low_coverage_method": LOW_COVERAGE_METHOD,
                                "entries": {token("synthetic", "H285", "idba-ud"):
                                            {"source": source, "rescore": rescore}}}))
    row = {"measurement_evidence": {"idba-ud": {"image_sha256": IMAGE,
                                                "input_sha256": READS,
                                                "output_sha256": COVERED}}}
    return reg.ExtendedRegistry(path, sha(path), root), row, rescore


class LaterPxAttemptTest(unittest.TestCase):
    def test_later_attempt_keeps_pinned_entry(self):
        for receipt in ({"image_sha256": "9" * 64, "outcome": "success"},
                        {"image_sha256": IMAGE, "outcome": "failure"}):
            with self.subTest(receipt=receipt), tempfile.TemporaryDirectory() as d:
                registry, row, rescore = _setup(Path(d), receipt)
                self.assertEqual(registry.lookup("synthetic", "H285", "idba-ud", row), rescore)
                self.assertTrue(registry.carried)

    def test_changed_successful_receipt_on_same_image_fails(self):
        with tempfile.TemporaryDirectory() as d:
            registry, row, _ = _setup(Path(d), {"image_sha256": IMAGE, "outcome": "success"})
            with self.assertRaisesRegex(ValueError, "PX receipt changed after rescore"):
                registry.lookup("synthetic", "H285", "idba-ud", row)


if __name__ == "__main__":
    unittest.main()
