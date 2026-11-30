import hashlib
from pathlib import Path
import tempfile
import unittest

from benchmarks.expanded.p0_physical_retention import retain_completed
from benchmarks.retained_artifacts import RetentionGateError


class PhysicalRetentionTests(unittest.TestCase):
    def fixture(self, folder):
        scratch = folder / "scratch"
        scratch.mkdir()
        (scratch / "discard.sam").write_text("temporary")
        final = folder / "conseq.csv"
        final.write_text("fixture")
        (scratch / "assembly_test").mkdir()
        (scratch / "assembly_test" / "contigs.fasta").write_text("fixture")
        digest = hashlib.sha256(final.read_bytes()).hexdigest()
        return {"guard": {"status": "completed", "teardown": {
            "cid": "a"*64, "fresh_absence_check": True, "container_removed": True}},
            "result": {"status": "success", "container_dead": True,
                       "source_hashes": {"image_id": "b"*64},
                       "output_sha256": {"conseq.csv": digest}}}

    def test_exact_absence_and_scored_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            row = self.fixture(folder)
            self.assertTrue(retain_completed(folder, row, {},
                            inspect=lambda env, cid: False)["retired"])
            self.assertTrue((folder / "terminal_evidence.json.sha256").is_file())
            self.assertTrue((folder / "assembly_test" / "contigs.fasta").is_file())
            self.assertEqual((folder / "conseq.csv").read_text(), "fixture")
            self.assertFalse((folder / "scratch").exists())

    def test_missing_proof_or_live_cid_preserves_scratch(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            row = self.fixture(folder)
            with self.assertRaises(RetentionGateError):
                retain_completed(folder, row, {}, inspect=lambda env, cid: True)
            row["guard"]["teardown"]["fresh_absence_check"] = False
            with self.assertRaises(RetentionGateError):
                retain_completed(folder, row, {}, inspect=lambda env, cid: False)
            self.assertTrue((folder / "scratch" / "discard.sam").is_file())
