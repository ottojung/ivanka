import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from benchmarks.expanded import calibration_execution as e
from benchmarks.expanded import calibration_recovery as r
from benchmarks.expanded.reconstructable_calibration import VERSION, fingerprint


class CalibrationRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name).resolve()
        self.parent = root / "parent"
        self.candidates = root / "candidates"
        self.name = "clonal-s001"
        self.case = self.name + "-bg180"
        self.base = self.parent / self.name
        self.dest = self.candidates / self.case
        self.copy = root / "fresh" / self.case
        for folder in (self.base, self.dest):
            (folder / "reads").mkdir(parents=True)
            (folder / "hidden-truth").mkdir()
            (folder / e.TRUTH).write_bytes(b"truth")
            for i, mate in enumerate(e.MATES):
                (folder / mate).write_bytes(f"mate {i}".encode() + (b" new" if folder == self.dest else b""))
        def hashes(folder):
            return {name: fingerprint(folder / name) for name in (e.TRUTH, *e.MATES)}
        old, new = hashes(self.base), hashes(self.dest)
        common = dict(family="clonal", seed=1, nominal_fractions=[1.0], hidden_truth_file=e.TRUTH,
                      haplotype_count=1, truth_model_revision=2, score_model_revision=2,
                      truth_is_evaluation_only=True)
        (self.base / "manifest.json").write_text(json.dumps(dict(common, sha256=old, pairs=10,
                                                              sampled_haplotype_pairs=[10])))
        (self.dest / "manifest.json").write_text(json.dumps(dict(common, sha256=new, pairs=15,
              sampled_haplotype_pairs=[15], calibration=dict(schema=VERSION, status="unwitnessed_candidate",
              parent_id=self.name, parent_sha256=old, background_target_x=180, background_pairs_per_truth=[5]))))
        shutil.copytree(self.dest, self.copy)
        self.entry = dict(parent_id=self.name, case_id=self.case, background_target_x=180,
                          parent_sha256=old, candidate_sha256=new,
                          parent_manifest_sha256=fingerprint(self.base / "manifest.json"),
                          candidate_manifest_sha256=fingerprint(self.dest / "manifest.json"))
        self.row = dict(id=self.name, status="calibrate", parent_sha256=old)
        self.parents = {self.name: old}

    def generate(self, parent, target, row, depth):
        self.assertEqual((parent, row, depth), (self.parent, self.row, 180))
        dest = target / self.case
        shutil.copytree(self.copy, dest)
        return dest

    def restore(self):
        with patch.object(r.calibration, "generate", side_effect=self.generate) as generator:
            result = r.restore_case(self.parent, self.candidates, self.entry, self.row, self.parents)
        return result, generator.call_count

    def test_missing_mates_recovered_idempotently_without_manifest_change(self):
        (self.dest / e.MATES[0]).unlink()
        result, n = self.restore()
        self.assertEqual(result, {"case": self.case, "restored": 1, "verified": True})
        self.assertEqual(n, 1)
        self.assertEqual(fingerprint(self.dest / "manifest.json"), self.entry["candidate_manifest_sha256"])
        self.assertEqual(self.restore(), ({"case": self.case, "restored": 0, "verified": True}, 0))

    def test_mismatched_regeneration_cannot_publish_any_mate(self):
        for mate in e.MATES:
            (self.dest / mate).unlink()
        (self.copy / e.MATES[1]).write_bytes(b"not the pinned mate")
        with self.assertRaisesRegex(ValueError, "changed pinned file"):
            self.restore()
        self.assertFalse(any((self.dest / mate).exists() for mate in e.MATES))

    def test_drift_or_symlink_never_replaced(self):
        target = self.dest / e.MATES[0]
        target.write_bytes(b"corrupt")
        with self.assertRaisesRegex(ValueError, "changed pinned file"):
            self.restore()
        self.assertEqual(target.read_bytes(), b"corrupt")
        target.unlink()
        target.symlink_to(self.copy / e.MATES[0])
        with self.assertRaisesRegex(ValueError, "unsafe"):
            self.restore()
        self.assertTrue(target.is_symlink())

    def test_truth_must_exist(self):
        (self.dest / e.TRUTH).unlink()
        with self.assertRaisesRegex(ValueError, "changed pinned file"):
            self.restore()
        self.assertFalse((self.dest / e.TRUTH).exists())
