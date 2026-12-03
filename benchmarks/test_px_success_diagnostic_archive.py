"""Success archival must preserve sealed metrics and exact launcher ownership."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks import compressed_tables as codec
from benchmarks.retained_artifacts import seal_terminal_evidence
from assembler_bench import px_failure_diagnostic_archive as archive
from assembler_bench import px_retention as retention


class SuccessArchiveTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.ident = "penguin-synthetic-PX-H001"
        self.receipt = self.root / "receipts" / (self.ident + ".json")
        self.receipt.parent.mkdir()
        self.output = self.root / "outputs/penguin-PX-H001"
        self.output.mkdir(parents=True)
        (self.root / "state/parallel-arm-locks").mkdir(parents=True)
        (self.root / "state/parallel-claims").mkdir()
        self.table = self.output / "unstitched_genome_coverage.csv"
        self.table.write_bytes(b"position,depth\n" + b"1,12345\n"*200000)
        self.consensus = self.output / archive.sched.MAX_ARTIFACT
        self.consensus.write_bytes(b"consensus")
        self.record = dict(tool_id="penguin", cohort="synthetic", alias="PX-H001",
                           source_commit="a"*40, adapter_commit="b"*40,
                           image_sha256="c"*64, input_sha256={"R1":"d"*64,"R2":"e"*64},
                           outcome="success", failure_reason=None,
                           output_sha256=archive.digest(self.consensus),
                           runner_receipt_sha256="f"*64)
        self.receipt.write_text(json.dumps(self.record))
        self.cid = "1"*64
        source = dict(receipt=archive.digest(self.receipt), launcher_log="f"*64,
                      launcher_container_id=self.cid)
        self.diagnostic = self.root / "diagnostics" / (self.ident + ".json")
        for path, value in (
            (self.root / "results" / (self.ident + "-results.json"), {}),
            (self.diagnostic, {"schema": retention.DIAGNOSTICS_SCHEMA,
                "output_sha256": self.record["output_sha256"],
                "metrics": {name: {"status":"unavailable", "unavailable_reason":"test"}
                            for name in retention.METRICS}})):
            path.parent.mkdir()
            path.write_text(json.dumps(value))
            Path(str(path)+".sha256").write_text(archive.digest(path))
            source[path.name] = archive.digest(path)
        self.metrics = {"outputs": {archive.sched.MAX_ARTIFACT:
                                    {"sha256":self.record["output_sha256"]}}}
        seal_terminal_evidence(self.output, {"metrics":self.metrics,
                               "launcher_container_id":self.cid}, source)
        for p in (patch.object(archive.sched, "verify_receipt", return_value=self.record),
                  patch.object(archive.proof, "_bound_report", return_value=(
                      self.cid, {"launcher_report":"2"*64, "released_lease":"3"*64})),
                  patch.object(archive.proof, "_reports", return_value={}),
                  patch.object(archive.proof, "_leases", return_value={})):
            p.start()
            self.addCleanup(p.stop)

    def apply(self, **kwargs):
        rows = []
        archive.run(self.root, [self.receipt.name], success=True, apply=True,
                    dead=kwargs.get("dead", lambda *_: True),
                    emit=lambda line: rows.append(json.loads(line)))
        return rows

    def test_archive_and_readback(self):
        original = codec.logical_digest(self.table)
        seal = self.output/"terminal_evidence.json"
        before = [p.read_bytes() for p in (self.receipt, seal, self.consensus)]
        rows = self.apply()
        self.assertEqual(rows[-1]["state"], "archived")
        self.assertEqual(codec.logical_digest(self.table), original)
        self.assertFalse(self.table.exists())
        self.assertEqual(before, [p.read_bytes() for p in (self.receipt, seal, self.consensus)])

    def test_changed_scored_output_refuses(self):
        self.consensus.write_bytes(b"changed")
        with self.assertRaisesRegex(RuntimeError, "retained output changed"):
            self.apply()
        self.assertTrue(self.table.exists())

    def test_live_and_changed_diagnostic_refuse(self):
        with self.assertRaisesRegex(ValueError, "dead-container"):
            self.apply(dead=lambda *_: False)
        self.diagnostic.write_text("{}")
        with self.assertRaisesRegex(ValueError, "attested record hash mismatch"):
            self.apply()
        self.assertTrue(self.table.exists())
