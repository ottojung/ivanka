"""A new image starts fresh only after preserving its all-failed predecessor."""
import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from assembler_bench import px_version_archive as versions
from assembler_bench import px_public_versions as public
from assembler_bench import px_cohort_scheduler as sched
from fail_closed_guard import lease


TOOL = "savage-denovo"
OLD, NEW = "1" * 64, "2" * 64
SOURCE, ADAPTER = "a" * 40, "b" * 40


def write(path, obj):
    sched._atomic_json(path, obj)


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.active = self.root / "active.json"
        self.replacement = self.root / "replacement.json"
        self.archive = versions.archive_path(self.root, TOOL, OLD)
        self.owner = "test-coordinator"
        (self.root / "STOP").write_text(self.owner)
        pilot = self.root / "pilot.json"
        write(pilot, {"physical": {"status": "success"},
                      "synthetic": {"status": "failure"}})
        candidate = {"id": TOOL, "name": "SAVAGE", "source_repo": "https://github.com/example/source",
                     "source_commit": SOURCE, "qualifying": False, "status": "pilot",
                     "image_sha256": OLD, "image_evidence": {"sha256": "3" * 64},
                     "pilot_evidence": {"sha256": "4" * 64, "path": str(pilot)}}
        old = {"candidates": [candidate, {"id": "skesa", "name": "SKESA", "status": "pilot"}],
               "adapter_branch_commits": {TOOL: ADAPTER, "skesa": "c" * 40}}
        new = copy.deepcopy(old)
        new["candidates"][0]["image_sha256"] = NEW
        new["candidates"][0]["image_evidence"]["sha256"] = "5" * 64
        write(self.active, old)
        write(self.replacement, new)
        write(self.root / "handoff" / (TOOL + ".json"), {"image_sha256": OLD})
        self.arm = {"tool_id": TOOL, "cohort": "physical", "alias": "PX-R001",
                    "source_commit": SOURCE, "adapter_commit": ADAPTER,
                    "image_sha256": OLD,
                    "input_sha256": {"R1": "6" * 64, "R2": "7" * 64}}
        self.receipt = dict(self.arm, schema=sched.RECEIPT_SCHEMA, qualifying=False,
                            terminal=True, outcome="failure", failure_reason="error",
                            attempt=1)
        self.old_path = sched.receipt_path(self.root, self.arm)
        write(self.old_path, self.receipt)
        self.old_bytes = self.old_path.read_bytes()
        self.other = "skesa-physical-PX-R001"
        other_path = self.root / "receipts" / (self.other + ".json")
        write(other_path, {"unchanged": True})
        self.old_index = {sched.receipt_id(self.arm): sched.sha256_file(self.old_path),
                          self.other: sched.sha256_file(other_path)}
        sched._write_index(self.root, self.old_index)
        self.output = self.root / "outputs" / (TOOL + "-PX-R001") / "assembler.log"
        self.output.parent.mkdir(parents=True)
        self.output.write_bytes(b"retained old failure")
        self.peer = self.root / "outputs" / "skesa-PX-R001" / "assembler.log"
        self.peer.parent.mkdir(parents=True)
        self.peer.write_bytes(b"unrelated peer")
        for p in (patch.object(versions.policy, "checked",
                               side_effect=lambda path: json.loads(Path(path).read_bytes())),
                  patch.object(versions.policy, "verified_receipt", return_value=True),
                  patch.object(lease, "require_clear", return_value=None)):
            p.start()
            self.addCleanup(p.stop)

    def replace(self):
        return versions.replace(self.root, self.active, self.replacement,
                                TOOL, OLD, self.owner)

    def test_interrupted_archive_recovers_and_preserves_public_history(self):
        move = versions._move

        def interrupted(root, archive, names):
            move(root, archive, names[:1])
            raise RuntimeError("simulated interruption")

        with patch.object(versions, "_move", side_effect=interrupted):
            with self.assertRaisesRegex(RuntimeError, "interruption"):
                self.replace()
        self.assertEqual(sched._load_index(self.root), self.old_index)
        marker = self.replace()
        self.assertEqual(marker["next_image_sha256"], NEW)
        archived = sched.receipt_path(self.archive, self.arm)
        self.assertEqual(archived.read_bytes(), self.old_bytes)
        self.assertFalse(self.old_path.exists())
        self.assertEqual(sched._load_index(self.root), {self.other: self.old_index[self.other]})
        self.assertEqual((self.archive / self.output.relative_to(self.root)).read_bytes(),
                         b"retained old failure")
        self.assertEqual(self.peer.read_bytes(), b"unrelated peer")
        self.assertEqual(json.loads(self.active.read_bytes())["candidates"][0]["image_sha256"], NEW)
        self.assertEqual(self.replace(), marker)
        case = {"canonical_alias": "R001", "cohort": "real", "score": None,
                "outcome": "failure", "failure_reason": "error", "image_sha256": OLD,
                "source_commit": SOURCE, "adapter_commit": ADAPTER,
                "input_sha256": self.arm["input_sha256"]}
        item = {"id": TOOL, "image_sha256": OLD, "cases": [case], "status": "failed"}
        row = {"score": {TOOL: None, "skesa": 10}, "seconds": {TOOL: None},
               "failures": [TOOL], "diagnostics": {TOOL: {"x": 1}},
               "measurement_evidence": {TOOL: {"image_sha256": OLD}}, "outcome": "failure"}
        report = {"runs": [{"samples": [row]}]}
        public.archive_failed_cases(self.root, report, item, NEW)
        self.assertEqual(item["cases"], [])
        self.assertEqual(item["previous_versions"][0]["cases"], [case])
        self.assertEqual(row["failures"], [])
        self.assertEqual(row["outcome"], "success")
        self.assertEqual(row["score"]["skesa"], 10)
        self.assertNotIn(TOOL, row["measurement_evidence"])

    def test_prior_attempt_output_moves_with_its_image(self):
        old_attempt = self.root / "outputs/attempts" / (TOOL + "-PX-R001.attempt-001")
        other_attempt = self.root / "outputs/attempts/skesa-PX-R001.attempt-001"
        old_attempt.mkdir(parents=True)
        other_attempt.mkdir()
        (old_attempt / "assembler.log").write_bytes(b"old version attempt")
        (other_attempt / "assembler.log").write_bytes(b"peer")
        marker = self.replace()
        archived = self.archive / old_attempt.relative_to(self.root)
        self.assertEqual((archived / "assembler.log").read_bytes(), b"old version attempt")
        self.assertFalse(old_attempt.exists())
        self.assertEqual((other_attempt / "assembler.log").read_bytes(), b"peer")
        # A retry of the new image must be able to use the same logical name.
        old_attempt.mkdir()
        (old_attempt / "assembler.log").write_bytes(b"new version attempt")
        self.assertEqual(self.replace(), marker)
        self.assertEqual((old_attempt / "assembler.log").read_bytes(), b"new version attempt")
        self.assertEqual((archived / "assembler.log").read_bytes(), b"old version attempt")
        write(self.archive / "transition.json", dict(marker, archive_index_sha256="0"*64))
        with self.assertRaisesRegex(ValueError, "completed version transition evidence changed"):
            self.replace()

    def test_successful_old_receipt_blocks_reset_before_mutation(self):
        receipt = dict(self.receipt, outcome="success", output_sha256="8" * 64)
        receipt.pop("failure_reason")
        write(self.old_path, receipt)
        old = dict(self.old_index, **{sched.receipt_id(self.arm): sched.sha256_file(self.old_path)})
        sched._write_index(self.root, old)
        with self.assertRaisesRegex(ValueError, "successful cohort case"):
            self.replace()
        self.assertEqual(sched._load_index(self.root), old)
        self.assertTrue(self.output.is_file())
        self.assertFalse((self.archive / "plan.json").exists())
