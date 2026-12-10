"""Raw publication reuses the indexed retry readback, never stale raw pins."""
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from benchmarks.assembler_bench import px_cohort_scheduler as sched
from benchmarks.assembler_bench.uncovered_extended import seal_digest, source_binding
from benchmarks.raw_multitruth_alignment import terminal_pins


class PriorFailureSealTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.folder = self.root / "outputs/minia-PX-R001"
        self.folder.mkdir(parents=True)
        arm = {"tool_id": "minia", "cohort": "physical", "alias": "PX-R001",
               "input_sha256": {"R1": "a"*64, "R2": "b"*64},
               "source_commit": "c"*40, "adapter_commit": "d"*40,
               "image_sha256": "e"*64}
        self.old = sched.record_outcome(self.root, arm, None, "failure",
                 failure_reason="identity_lost", runner_receipt_sha256="f"*64)
        self.covered = self.folder / sched.MAX_ARTIFACT
        self.covered.write_bytes(b"current covered")
        self.current = sched.record_outcome(self.root, arm, self.covered, "success",
                   seconds=1, runner_receipt_sha256="1"*64)
        self.prior = sched.attempt_path(self.root, arm, 1)
        self.receipt = sched.receipt_path(self.root, arm)
        self.source = source_binding("real", "R001", "minia", arm["image_sha256"],
                    arm["input_sha256"], self.current["output_sha256"],
                    sched.sha256_file(self.receipt))
        self.seal = {"schema": "ivanka.retention.terminal.v1", "sealed": True,
                     "source_hashes": {"receipt": sched.sha256_file(self.prior)},
                     "failure": self.old, "native_outputs": {"old.fasta": "2"*64}}
        self.write_seal()

    def write_seal(self):
        raw = json.dumps(self.seal).encode()
        (self.folder / "terminal_evidence.json").write_bytes(raw)
        (self.folder / "terminal_evidence.json.sha256").write_text(
            hashlib.sha256(raw).hexdigest())

    def pins(self, **kwargs):
        return terminal_pins(self.folder, covered=self.source["covered_sha256"],
                             receipt_sha256=self.source["receipt_file_sha256"], **kwargs)

    def test_verified_retry_does_not_inherit_old_raw_pins(self):
        self.assertEqual(self.pins(indexed_source=self.source), {})
        self.assertIsNone(seal_digest(self.folder, self.source))
        with self.assertRaisesRegex(ValueError, "raw terminal source differs"):
            self.pins()

    def test_changed_history_is_rejected(self):
        self.prior.write_bytes(self.prior.read_bytes()+b"\n")
        with self.assertRaisesRegex(ValueError, "previous failure seal receipt drift"):
            self.pins(indexed_source=self.source)

    def test_success_source_must_match_exact_reads_image_and_output(self):
        for key, value in [("reads", {"R1": "9"*64, "R2": "b"*64}),
                           ("image_sha256", "9"*64)]:
            with self.subTest(key=key):
                with self.assertRaisesRegex(ValueError, "unverified retry receipt"):
                    self.pins(indexed_source={**self.source, key: value})
        with self.assertRaisesRegex(ValueError, "raw terminal source differs"):
            self.pins(indexed_source={**self.source, "covered_sha256": "9"*64})

    def test_only_earlier_failure_seal_may_be_ignored(self):
        self.seal["failure"] = {**self.old, "attempt": 2}
        self.write_seal()
        with self.assertRaisesRegex(ValueError, "not a previous attempt"):
            self.pins(indexed_source=self.source)
        self.seal.pop("failure")
        self.write_seal()
        with self.assertRaisesRegex(ValueError, "terminal seal receipt binding differs"):
            self.pins(indexed_source=self.source)

    def test_current_success_keeps_native_pins(self):
        self.seal.pop("failure")
        self.seal["source_hashes"]["receipt"] = self.source["receipt_file_sha256"]
        self.seal["metrics"] = {"outputs": {"conseq.csv": {
                                     "sha256": self.source["covered_sha256"]}}}
        self.write_seal()
        self.assertEqual(self.pins(indexed_source=self.source), {"old.fasta": "2"*64})
