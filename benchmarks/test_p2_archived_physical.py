"""Small source-binding fixtures; never load physical inputs in CI."""
import json
from pathlib import Path
import tempfile
import unittest

from p2_archived_physical import bound_archive, candidate_observation, exact_tracks
from p2_physical_pareto import read_fingerprint, sha, TRACKS
import hashlib


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.witness = [{"sha256": "1"*64}, {"sha256": "2"*64}]
        hashes = [r["sha256"] for r in self.witness]
        self.original = {"sample": "fixture", "input_sha256": read_fingerprint(self.witness)}
        self.key = hashlib.sha256(b"fixture").hexdigest()
        self.checkpoint = self.root / "checkpoint.json"
        self.put(self.checkpoint, self.original)
        self.entry = {"sample_sha256": self.key, "input_witness_sha256": hashes,
                      "original_checkpoint_sha256": sha(self.checkpoint)}
        self.plan = {"candidate_rust_commit": "source", "candidate_image_id": "image",
                     "frozen_manifest_sha256": "manifest"}
        self.final = self.root / "conseq.csv"
        self.final.write_text("region,consensus-percent-cutoff,sequence\ns,MAX,AC\n")
        self.e = {"schema": "ivanka.p0.frozen-rust-only-container-prospective.v1",
                  "sample_sha256": self.key, "candidate_rust_commit": "source",
                  "candidate_image_id": "image", "source_frozen_manifest_sha256": "manifest",
                  "source_only_rebenchmark": True, "original_rival_arm_recomputed": False,
                  "status": "success", "exit_code": 0, "input_sha256": hashes,
                  "original_checkpoint_sha256": sha(self.checkpoint),
                  "final_conseq_sha256": sha(self.final)}
        self.h = {"schema": "ivanka.p0.source-frozen-rust-only-posthoc.v1", "case_sha256": self.key,
                  "candidate_image_sha256": "image", "scientific_output_used_only_after_assembly": True,
                  "original_rivals": {"ivanka": {"checkpoint_sha256": sha(self.checkpoint)}},
                  "candidate_conseq_sha256": sha(self.final), "candidate_score": 2}
        self.seal()

    def put(self, path, value):
        path.write_text(json.dumps(value))

    def seal(self):
        self.put(self.root / "prospective-execution.json", self.e)
        self.h["candidate_execution_receipt_sha256"] = sha(self.root / "prospective-execution.json")
        self.put(self.root / "posthoc_score.json", self.h)

    def args(self):
        return self.root, self.entry, self.original, self.witness, self.plan, self.checkpoint

    def test_bound_source_and_final(self):
        self.assertEqual(bound_archive(*self.args())["score"], 2)
        self.e["input_sha256"] = list(reversed(self.e["input_sha256"]))
        self.seal()
        with self.assertRaisesRegex(ValueError, "read binding"):
            bound_archive(*self.args())

    def test_verified_reuse_and_no_max(self):
        previous = {"status": "verified", "conseq_sha256": sha(self.final),
                    "tracks": {"fixture": 1}, "sidecar_sha256": "sidecar"}
        def never(*args, **kwargs):
            raise AssertionError("must not recompute")
        got = candidate_observation(*self.args(), {}, previous, never)
        self.assertEqual(got["tracks"], previous["tracks"])
        self.assertEqual(got["method"], "identical-verified-final-and-inputs")
        self.final.write_text("region,consensus-percent-cutoff,sequence\n")
        self.e["final_conseq_sha256"] = self.h["candidate_conseq_sha256"] = sha(self.final)
        self.seal()
        got = candidate_observation(*self.args(), {}, previous, never)
        self.assertIsNone(got["tracks"])
        self.assertEqual(got["status"], "no_final_MAX")

    def test_calculation_validates_length_and_interior(self):
        def calculate(*args, **kwargs):
            self.assertEqual(kwargs["overlap_size"], 70)
            return {"longest_MAX": [3, 0]}, {"longest_MAX": [1, 0]}, {"longest_MAX": "AC"}
        result = exact_tracks(self.final, [None, None], calculate)
        self.assertEqual(result[TRACKS[0]]["supported_bases"], 1)
        self.assertEqual(result[TRACKS[1]]["zero_count"], 1)
        with self.assertRaisesRegex(ValueError, "invalid exact coverage"):
            exact_tracks(self.final, [None, None], lambda *a, **kw: (
                {"longest_MAX": [1, 0]}, {"longest_MAX": [2, 0]}, {"longest_MAX": "AC"}))
