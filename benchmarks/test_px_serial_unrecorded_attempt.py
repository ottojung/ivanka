"""Serial retry preservation quarantines a later unreceipted attempt's output (intent 025)."""
import json
import os
import tempfile
import time
import unittest
from pathlib import Path

from benchmarks.assembler_bench import px_cohort_scheduler as sched
from benchmarks.assembler_bench.px_supervisor import BackgroundSupervisor

ARM = {"tool_id": "minia", "alias": "PX-R159", "cohort": "real"}


class SerialUnrecordedAttemptTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        self.sup = object.__new__(BackgroundSupervisor)
        self.sup.root = self.root
        self.output = self.root/"outputs"/"minia-PX-R159"
        self.archive = self.root/"outputs"/"attempts"/"minia-PX-R159.attempt-001"
        self.archive.mkdir(parents=True)
        (self.archive/"old.fasta").write_text("first")
        past = time.time() - 3600
        for path in (self.archive/"old.fasta", self.archive):
            os.utime(path, (past, past))

    def later_output(self):
        (self.output/"sub").mkdir(parents=True)
        (self.output/"sub"/"new.fasta").write_text("later")

    def test_younger_output_is_quarantined_with_a_manifest(self):
        self.later_output()
        self.sup._preserve_attempt(ARM, 1)
        self.assertFalse(self.output.exists())
        base = self.root/"state"/"serial-unrecorded-attempts"
        manifests = list(base.glob("*.json"))
        self.assertEqual(len(manifests), 1)
        record = json.loads(manifests[0].read_text())
        self.assertEqual(record["intent"], "025")
        self.assertEqual(record["unrecorded_attempt"], 2)
        self.assertIn(["sub/new.fasta", "file", 5, sched.sha256_file(
            base/manifests[0].stem/"sub"/"new.fasta")], record["entries"])
        self.assertEqual((self.archive/"old.fasta").read_text(), "first")

    def test_older_entry_stays_an_ambiguous_conflict(self):
        self.later_output()
        past = time.time() - 7200
        os.utime(self.output/"sub"/"new.fasta", (past, past))
        with self.assertRaisesRegex(ValueError, "already preserved"):
            self.sup._preserve_attempt(ARM, 1)
        self.assertTrue((self.output/"sub"/"new.fasta").exists())

    def test_symlink_or_receipted_later_attempt_refuses(self):
        self.later_output()
        (self.output/"link").symlink_to(self.output/"sub")
        with self.assertRaisesRegex(ValueError, "already preserved"):
            self.sup._preserve_attempt(ARM, 1)
        (self.output/"link").unlink()
        receipt = sched.attempt_path(self.root, ARM, 2)
        receipt.parent.mkdir(parents=True, exist_ok=True)
        receipt.write_text("{}")
        with self.assertRaisesRegex(ValueError, "already preserved"):
            self.sup._preserve_attempt(ARM, 1)
        self.assertTrue(self.output.exists())

    def test_empty_canonical_is_still_reused(self):
        self.output.mkdir(parents=True)
        self.sup._preserve_attempt(ARM, 1)
        self.assertTrue(self.output.is_dir())
        self.assertFalse((self.root/"state").exists())


if __name__ == "__main__":
    unittest.main()
