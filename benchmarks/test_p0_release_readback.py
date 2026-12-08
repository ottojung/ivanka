"""Strict physical replay cannot promote an unsealed or mixed attempt."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from benchmarks.expanded import p0_release_readback as replay
from benchmarks.expanded.p1_bounded_pilot_runner import build_command
from benchmarks.expanded.p1_full464_controller import sha256
from benchmarks.retained_artifacts import seal_terminal_evidence


class SealedPhysical(unittest.TestCase):
    def test_terminal_seal_required_and_bound(self):
        with TemporaryDirectory() as tmp:
            batch = Path(tmp).resolve()
            cid = "physical-canary-R001"
            folder = batch / cid
            folder.mkdir()
            timer = batch / "timer.py"
            timer.write_text("# fixture")
            image = "a"*64
            hashes = {"reads/R1.fastq.gz": "b"*64, "reads/R2.fastq.gz": "c"*64}
            argv = build_command(batch / "physical-inputs" / cid, folder,
                                 image, timer, "fixture", batch / "cid")
            (folder / "argv.json").write_text(json.dumps(argv))
            (folder / "podman.log").write_text("fixture")
            source = {"image_id": image, **hashes,
                      **{n: sha256(folder/n) for n in ("argv.json", "podman.log")}}
            result = {"status": "success", "argv": argv, "container_name": "fixture",
                      "source_hashes": source, "output_sha256": {"conseq.csv": "d"*64}}
            row = {"case_id": cid, "case_hashes": hashes, "result": result, "guard": {}}
            with patch.object(replay, "DEFAULT_TIMER", timer), patch.dict(
                    replay.PINS, {"inside_container_timing.py": sha256(timer)}):
                with self.assertRaisesRegex(ValueError, "not sealed"):
                    replay.verify_seal(batch, row, hashes, image)
                seal_terminal_evidence(folder, {"candidate": result, "guard": {},
                    "metrics": {"outputs": {"conseq.csv": {"sha256": "d"*64}}}}, source)
                self.assertEqual(len(replay.verify_seal(batch, row, hashes, image)), 64)
                with self.assertRaisesRegex(ValueError, "source identity"):
                    replay.verify_seal(batch, row, hashes, "e"*64)
                result["output_sha256"]["conseq.csv"] = "e"*64
                with self.assertRaisesRegex(ValueError, "receipt differs"):
                    replay.verify_seal(batch, row, hashes, image)

    def test_no_batches_not_a_pass(self):
        with patch.object(replay, "canonical_inputs", return_value=({}, {}, None)):
            report = replay.evaluate([], "a"*64, "b"*40)
        self.assertFalse(report["p0_numerical_pass"])
        self.assertFalse(report["tag_authorized"])
        self.assertFalse(report["qualification_claim"])
