import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from assembler_bench import uncovered_legacy_pilots as legacy


class CompactProofTests(unittest.TestCase):
    def test_exact_prior_only_when_both_trimmed_mates_absent(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/"scratch").mkdir()
            source = {"covered_sha256": "a"*64}
            entry = {"source": source, "rescore": {
                "legacy_covered_truth_correction": legacy.CORRECTION,
                "uncovered": {"output_sha256": "b"*64}}}
            digest = hashlib.sha256(json.dumps(entry, sort_keys=True,
                separators=(",", ":")).encode()).hexdigest()
            with patch.object(legacy, "H192_VERIFIED_ENTRY_SHA256", digest), \
                 patch.object(legacy, "read_final", side_effect=lambda _, uncovered=True:
                              {"sha256": "b"*64 if uncovered else "a"*64}):
                legacy.verify_trimmed_or_prior(root, [], source, entry)
                with self.assertRaises(ValueError):
                    legacy.verify_trimmed_or_prior(root, [], source, None)
                with self.assertRaises(ValueError):
                    legacy.verify_trimmed_or_prior(root, [], dict(source, changed=True), entry)
                with patch.object(legacy, "read_final", return_value={"sha256": "c"*64}):
                    with self.assertRaises(ValueError):
                        legacy.verify_trimmed_or_prior(root, [], source, entry)
                (root/"scratch/trimmed1.fastq").write_text("partial")
                with patch.object(legacy, "verify_trimmed_input", side_effect=ValueError("partial")):
                    with self.assertRaisesRegex(ValueError, "partial"):
                        legacy.verify_trimmed_or_prior(root, [], source, entry)
