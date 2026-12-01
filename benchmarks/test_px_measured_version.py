"""Explicit version transition: never erase or relabel a scientific observation."""
import copy
import json
import unittest
from unittest.mock import patch

from assembler_bench import px_cohort_scheduler as sched
from assembler_bench import px_measured_history as history
from assembler_bench import px_public_versions as public
from assembler_bench import px_version_archive as versions
from assembler_bench import px_history_validation as validation
from assembler_bench.public_view import PHYSICAL_SCORE
from assembler_bench.current_inputs import PANEL, PHYSICAL_MANIFEST
from test_px_version_archive import ArchiveTests, TOOL, OLD, NEW, SOURCE, ADAPTER, write


class MeasuredArchiveTests(unittest.TestCase):
    setUp = ArchiveTests.setUp
    replace = ArchiveTests.replace

    def setup_measured(self):
        pilot = self.root / "pilot.json"
        write(pilot, {"physical": {"status": "success"},
                      "synthetic": {"status": "success"}})
        for path in (self.active, self.replacement):
            registry = json.loads(path.read_bytes())
            registry["candidates"][0]["pilot_evidence"]["sha256"] = sched.sha256_file(pilot)
            write(path, registry)
        self.receipt = dict(self.receipt, outcome="success", output_sha256="8"*64)
        self.receipt.pop("failure_reason")
        write(self.old_path, self.receipt)
        self.old_bytes = self.old_path.read_bytes()
        self.old_index[sched.receipt_id(self.arm)] = sched.sha256_file(self.old_path)
        sched._write_index(self.root, self.old_index)
        self.case = {
            "canonical_alias": "R001", "cohort": "real", "score": 100,
            "outcome": "success", "image_sha256": OLD,
            "source_commit": SOURCE, "adapter_commit": ADAPTER,
            "input_sha256": self.arm["input_sha256"], "output_sha256": "8"*64,
            "canonical_manifest_sha256": PHYSICAL_MANIFEST,
            "reference_panel_sha256": PANEL, "score_origin": PHYSICAL_SCORE,
            "binding_receipts": 5, "launcher_seconds": None,
            "runtime_seconds": None, "diagnostics": {"kernel_peak_memory_mib": 10},
        }

    def measured_replace(self):
        with patch.object(history, "cases", return_value=[self.case]):
            return versions.replace(self.root, self.active, self.replacement,
                                    TOOL, OLD, self.owner, measured=True,
                                    real_data=self.root)

    def test_two_pilots_required(self):
        with self.assertRaisesRegex(ValueError, "both successful pilots"):
            versions.replace(self.root, self.active, self.replacement,
                             TOOL, OLD, self.owner, measured=True, real_data=self.root)
        self.assertEqual(sched._load_index(self.root), self.old_index)
        self.assertFalse(self.archive.exists())

    def test_preserved_measured_case_and_public_snapshot(self):
        self.setup_measured()
        marker = self.measured_replace()
        self.assertEqual(marker["schema"], versions.MEASURED_SCHEMA)
        self.assertEqual(sched.receipt_path(self.archive, self.arm).read_bytes(),
                         self.old_bytes)
        self.assertEqual(sched._load_index(self.root), {self.other: self.old_index[self.other]})
        item = {"id": TOOL, "image_sha256": OLD, "source_commit": SOURCE,
                "adapter_commit": ADAPTER, "cases": [copy.deepcopy(self.case)], "status": "measured"}
        row = {"alias": "R001", "score": {TOOL: 100, "skesa": 10},
               "seconds": {TOOL: None}, "failures": [], "outcome": "success",
               "measurement_evidence": {TOOL: {"image_sha256": OLD}},
               "diagnostics": {TOOL: self.case["diagnostics"]}}
        report = {"runs": [{"cohort": "real", "samples": [row]}]}
        wrong = copy.deepcopy(report)
        wrong["runs"][0]["samples"][0]["score"][TOOL] = 101
        with self.assertRaisesRegex(ValueError, "historical report cell"):
            public.archive_failed_cases(self.root, wrong, item, NEW)
        self.assertEqual(item["cases"], [self.case])
        public.archive_failed_cases(self.root, report, item, NEW)
        self.assertEqual(item["cases"], [])
        self.assertEqual(item["previous_versions"][0]["cases"], [self.case])
        validation.check_version(item["previous_versions"][0])
        self.assertIsNone(row["score"][TOOL])
        self.assertEqual(row["score"]["skesa"], 10)
        self.assertNotIn(TOOL, row["measurement_evidence"])
        self.assertNotIn(TOOL, row["diagnostics"])
        self.assertEqual(self.measured_replace(), marker)
        with self.assertRaisesRegex(ValueError, "transition plan identity"):
            self.replace()

    def test_interrupted_measured_transition(self):
        self.setup_measured()
        move = versions._move
        def interrupted(root, archive, names):
            move(root, archive, names[:1])
            raise RuntimeError("interruption")

        with patch.object(versions, "_move", side_effect=interrupted):
            with self.assertRaisesRegex(RuntimeError, "interruption"):
                self.measured_replace()
        self.assertEqual(sched._load_index(self.root), self.old_index)
        marker = self.measured_replace()
        self.assertEqual(marker["schema"], versions.MEASURED_SCHEMA)
        self.assertEqual(sched.receipt_path(self.archive, self.arm).read_bytes(),
                         self.old_bytes)

    def test_tampered_pilot_snapshot_rejected(self):
        self.setup_measured()
        self.measured_replace()
        (self.archive / "pilot-before.json").write_text("{}")
        with self.assertRaisesRegex(ValueError, "old pilot snapshot changed"):
            self.measured_replace()

    def test_tampered_archive_rejected(self):
        self.setup_measured()
        marker = self.measured_replace()
        path = self.archive / "measured-cases.json"
        path.write_text("[]")
        with self.assertRaisesRegex(ValueError, "snapshot changed"):
            history.check_snapshot(self.archive, marker)


# Do not duplicate the legacy suite through importing its base class.
del ArchiveTests


if __name__ == "__main__":
    unittest.main()
