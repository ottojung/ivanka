"""Raw multitruth scores of counted later attempts are published too."""
import json
from pathlib import Path
import tempfile
import unittest

from benchmarks.assembler_bench import raw_publication


class AttemptEntriesTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.registry = Path(folder.name)
        (self.registry/"raw-multitruth").mkdir()

    def case(self, alias, evidence):
        return {"canonical_alias": alias, "input_sha256": "f"*64, "evidence_sha256": evidence}

    def write(self, case, **change):
        record = {"identity": "a"*64, "tool": "spades", "alias": case["canonical_alias"],
                  "input_sha256": case["input_sha256"], "evidence_sha256": case["evidence_sha256"],
                  "score": 9123, "raw_sources": {}}
        record.update(change)
        (self.registry/"raw-multitruth"/(case["evidence_sha256"]+".json")).write_text(json.dumps(record))

    def evidence(self, primary, attempt):
        return {"image_versions": [{"identity": "a"*64, "tool": "spades", "container_image_id": "c"*64,
                                    "cases": [primary], "other_attempts": [attempt]}]}

    def test_later_attempt_gets_its_own_entry(self):
        primary = self.case("H170-f", "1"*64)
        attempt = self.case("H170-f", "2"*64)
        self.write(primary, score=8000)
        self.write(attempt)
        entries = raw_publication.version_entries(self.evidence(primary, attempt), self.registry)
        self.assertEqual(set(entries), {"1"*64, "2"*64})
        self.assertEqual(entries["2"*64]["score"], 9123)

    def test_attempt_without_a_score_is_skipped(self):
        primary = self.case("H170-f", "1"*64)
        attempt = self.case("H170-f", "2"*64)
        self.write(primary)
        entries = raw_publication.version_entries(self.evidence(primary, attempt), self.registry)
        self.assertEqual(set(entries), {"1"*64})

    def test_attempt_binding_must_match(self):
        primary = self.case("H170-f", "1"*64)
        attempt = self.case("H170-f", "2"*64)
        self.write(attempt, alias="H171-f")
        with self.assertRaisesRegex(ValueError, "raw version binding differs"):
            raw_publication.version_entries(self.evidence(primary, attempt), self.registry)


if __name__ == "__main__":
    unittest.main()
