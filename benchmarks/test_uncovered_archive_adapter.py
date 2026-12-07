"""Exercise the actual physical input reader with the offline rescore adapter."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from benchmarks.assembler_bench.current_inputs import PANEL, real_arm
from benchmarks.assembler_bench.current_exact import key
from benchmarks.assembler_bench.uncovered_archive import Readback
from benchmarks.uncovered_consensus import COVERED_PHYSICAL_ORIGIN


class UncoveredArchiveAdapterTests(unittest.TestCase):
    def test_physical_checkpoint_passes_weight_pins_without_changing_score_binding(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            case, tool, image = "fixture", "iva", "a" * 64
            reads = ["b" * 64, "c" * 64]
            pair = [{"sha256": digest} for digest in reads]
            artifact = root / "artifacts" / "fixture" / "arm"
            artifact.mkdir(parents=True)
            final = artifact / "conseq.csv"
            final.write_text("fixture consensus\n")
            digest = hashlib.sha256(final.read_bytes()).hexdigest()
            uncovered = "d" * 64
            raw = {"input_sha256": hashlib.sha256("".join(reads).encode()).hexdigest(),
                   "sample": case, "tool": tool, "image_id": image, "status": "finished",
                   "reference_panel_sha256": PANEL, "failed": False,
                   "measurement": {"score": 123, "seconds": 5},
                   "arm": {"image_id": image, "artifact_dir": str(artifact),
                           "exit_code": 0, "seconds": 5, "metrics": {"outputs": {
                               "conseq.csv": {"sha256": digest},
                               "conseq_all.csv": {"sha256": uncovered},
                               "nuc.csv": {"sha256": "e" * 64},
                               "remap_counts.csv": {"sha256": "f" * 64}}}}}
            checkpoint = root / tool / "checkpoints" / (
                hashlib.sha256(case.encode()).hexdigest() + ".json")
            checkpoint.parent.mkdir(parents=True)
            checkpoint.write_text(json.dumps(raw))
            readback = Readback.__new__(Readback)
            readback.real, readback.retries, readback.data = root, None, root
            readback.panel, readback.jobs, readback.seen = [], [], set()
            readback.counts, readback.unavailable = Counter(), {}

            result = real_arm(root, tool, case, image, pair, coverage=readback)
            self.assertEqual(result["score"], 123)
            self.assertEqual(len(readback.jobs), 1)
            job = readback.jobs[0]
            self.assertEqual(job[0], key("real", case, tool))
            self.assertEqual(job[1], {"image_sha256": image, "read_sha256": reads,
                                      "conseq_sha256": digest})
            self.assertEqual(job[4], artifact)
            self.assertEqual(job[5], {"score": 123, "score_origin": COVERED_PHYSICAL_ORIGIN})
            self.assertEqual(job[6], uncovered)
            self.assertEqual(job[7]["kind"], "execution_pinned")
            self.assertEqual(job[7]["uncovered_sha256"], uncovered)
            final.write_text("changed")
            with self.assertRaisesRegex(ValueError, "digest mismatch"):
                real_arm(root, tool, case, image, pair, coverage=readback)
